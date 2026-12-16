"""HTTP client for querying the SLMC Doctors Directory."""

from collections.abc import Iterator
import hashlib
import hmac
import http.cookiejar
import urllib.error
import urllib.parse
import urllib.request

from .models import DirectoryMetadata, Doctor, SearchResult
from .parser import extract_token, extract_total, parse_doctors, parse_metadata

DEFAULT_BASE_URL = "https://doctorsdirectory.stlukesmedicalcenter.com.ph/index.html"
DEFAULT_USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
)


class SLMCError(RuntimeError):
    """Raised when a request to the SLMC Doctors Directory fails."""


class SLMCClient:
    """Client for the St. Luke's Medical Center Doctors Directory."""

    def __init__(
        self,
        base_url: str = DEFAULT_BASE_URL,
        timeout: float = 15.0,
        user_agent: str = DEFAULT_USER_AGENT,
    ) -> None:
        self.base_url = base_url
        self.timeout = timeout
        self._cookie_jar = http.cookiejar.CookieJar()
        self._opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(self._cookie_jar)
        )
        self._opener.addheaders = [("User-Agent", user_agent)]
        self._initialized = False
        self._token: str | None = None

    def _get_cookie(self, name: str) -> str | None:
        for cookie in self._cookie_jar:
            if cookie.name == name:
                return cookie.value
        return None

    def _update_mc_cookie(self, html: str) -> None:
        """Compute Citrix NetScaler MC cookie when citrix_ns_seed is present."""
        token = extract_token(html) or self._token
        if token:
            self._token = token
        seed = self._get_cookie("citrix_ns_seed")
        if seed and token:
            mc_hash = hmac.new(
                seed.encode("utf-8"), token.encode("utf-8"), hashlib.sha256
            ).hexdigest()
            self._cookie_jar.set_cookie(
                http.cookiejar.Cookie(
                    version=0,
                    name="MC",
                    value=mc_hash,
                    port=None,
                    port_specified=False,
                    domain=".stlukesmedicalcenter.com.ph",
                    domain_specified=True,
                    domain_initial_dot=True,
                    path="/",
                    path_specified=True,
                    secure=True,
                    expires=None,
                    discard=True,
                    comment=None,
                    comment_url=None,
                    rest={},
                )
            )

    def _request(self, data: dict[str, str] | None = None) -> str:
        encoded = urllib.parse.urlencode(data).encode("utf-8") if data is not None else None
        req = urllib.request.Request(
            self.base_url,
            data=encoded,
            method="POST" if encoded is not None else "GET",
        )
        if encoded is not None:
            req.add_header("Content-Type", "application/x-www-form-urlencoded")
            req.add_header("Referer", self.base_url)

        try:
            with self._opener.open(req, timeout=self.timeout) as resp:
                html = resp.read().decode("utf-8", errors="replace")
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            raise SLMCError(f"Failed to query SLMC directory: {exc}") from exc

        self._update_mc_cookie(html)
        return html

    def ensure_session(self) -> str:
        """Initialize session cookies via GET if not yet initialized."""
        html = self._request()
        self._initialized = True
        return html

    def get_metadata(self) -> DirectoryMetadata:
        """Fetch available specialties, sub-specialties, HMOs, and hospitals."""
        html = self.ensure_session()
        return parse_metadata(html)

    def search_doctors(
        self,
        *,
        last_name: str = "",
        first_name: str = "",
        specialty: str = "",
        sub_specialty: str = "",
        hmo: str = "",
        hospital: str = "BOTH",
        leave: str = "0",
        page: int = 0,
        size: int = 20,
    ) -> SearchResult:
        """Search the SLMC Doctors Directory and return a paginated SearchResult."""
        if not self._initialized:
            self.ensure_session()

        payload = {
            "searchBy": "",
            "page": str(max(0, page)),
            "lastNameDocCode": last_name.strip(),
            "firstName": first_name.strip(),
            "specialtySearch": specialty.strip(),
            "subSpecialtySearch": sub_specialty.strip(),
            "hmoSearch": hmo.strip(),
            "leaveSearch": leave.strip() or "0",
            "hospitalSearch": hospital.strip() or "BOTH",
            "size": str(max(1, size)),
        }
        html = self._request(payload)
        doctors = parse_doctors(html)
        total = extract_total(html)
        if total == 0 and doctors:
            total = len(doctors)

        return SearchResult(
            total=total,
            page=max(0, page),
            size=max(1, size),
            doctors=doctors,
        )

    def iter_doctors(
        self,
        *,
        last_name: str = "",
        first_name: str = "",
        specialty: str = "",
        sub_specialty: str = "",
        hmo: str = "",
        hospital: str = "BOTH",
        leave: str = "0",
        page_size: int = 50,
        max_results: int | None = None,
    ) -> Iterator[Doctor]:
        """Iterate over all matching doctors across pages."""
        page = 0
        yielded = 0
        while True:
            result = self.search_doctors(
                last_name=last_name,
                first_name=first_name,
                specialty=specialty,
                sub_specialty=sub_specialty,
                hmo=hmo,
                hospital=hospital,
                leave=leave,
                page=page,
                size=page_size,
            )
            if not result.doctors:
                break
            for doc in result.doctors:
                yield doc
                yielded += 1
                if max_results is not None and yielded >= max_results:
                    return
            if (page + 1) * page_size >= result.total:
                break
            page += 1
