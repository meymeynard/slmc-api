"""HTML parser for SLMC Doctors Directory responses."""

from html.parser import HTMLParser
import re

from .models import ClinicSchedule, DirectoryMetadata, Doctor

_TOKEN_RE = re.compile(r'var\s+token\s*=\s*"([^"]+)"')
_TOTAL_RE = re.compile(r'id=["\']navInfoTotal["\']\s+value=["\'](\d+)["\']')
_DOC_CODE_RE = re.compile(r'<img\s+id=["\'](\d+)["\']')


def _clean_text(text: str) -> str:
    """Collapse whitespace and normalize non-breaking spaces."""
    return " ".join(text.replace("\xa0", " ").split()).strip()


def extract_token(html: str) -> str | None:
    """Extract the Citrix NetScaler HMAC token from the HTML page."""
    match = _TOKEN_RE.search(html)
    return match.group(1) if match else None


def extract_total(html: str) -> int:
    """Extract the total number of matching doctors from navInfoTotal."""
    match = _TOTAL_RE.search(html)
    return int(match.group(1)) if match else 0


class _ArticleParser(HTMLParser):
    """Parses <div class="article"> blocks into Doctor objects."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.doctors: list[Doctor] = []

        self._in_article = False
        self._article_depth = 0
        self._in_nsd = False
        self._in_spec = False
        self._in_hmo = False
        self._in_schedule = False

        self._capture_tag: str | None = None
        self._capture_buf: list[str] = []
        self._pending_sched_label: str | None = None
        self._current_sched_place = False

        self._doctor_code: str | None = None
        self._first_name = ""
        self._last_name = ""
        self._specializations: list[str] = []
        self._hmos: list[str] = []
        self._schedules: list[ClinicSchedule] = []
        self._current_schedule: ClinicSchedule | None = None

    def handle_comment(self, data: str) -> None:
        if self._in_article and self._doctor_code is None:
            m = _DOC_CODE_RE.search(data)
            if m:
                self._doctor_code = m.group(1)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr_map = dict(attrs)
        classes = (attr_map.get("class") or "").split()

        if tag == "div":
            if not self._in_article and "article" in classes:
                self._in_article = True
                self._article_depth = 1
                self._reset_doctor()
                return
            if self._in_article:
                self._article_depth += 1
                if "nsd" in classes:
                    self._in_nsd = True
                elif "specialization" in classes:
                    self._in_spec = True
                elif "view-schedule" in classes:
                    self._in_schedule = True
                return

        if not self._in_article:
            return

        if tag == "br" and self._capture_tag == "p" and self._in_schedule:
            self._capture_buf.append("\n")
            return

        if self._in_nsd and tag in ("h1", "h2"):
            self._start_capture(tag)
        elif self._in_spec and tag == "h4":
            self._start_capture("h4")
        elif tag == "h4" and not self._in_schedule and not self._in_spec:
            self._start_capture("hmo_header")
        elif self._in_hmo and tag == "li":
            self._start_capture("hmo_li")
        elif self._in_schedule and tag == "h4":
            self._current_sched_place = "sched-place" in classes
            self._start_capture("sched_h4")
        elif self._in_schedule and tag == "p":
            self._start_capture("p")

    def handle_endtag(self, tag: str) -> None:
        if not self._in_article:
            return

        if tag == "div":
            self._article_depth -= 1
            if self._article_depth == 0:
                self._finalize_doctor()
                self._in_article = False
                return

        if self._capture_tag is None:
            if tag == "ul" and self._in_hmo:
                self._in_hmo = False
            if tag == "div" and self._in_nsd:
                self._in_nsd = False
            if tag == "div" and self._in_spec:
                self._in_spec = False
            if tag == "div" and self._in_schedule:
                self._in_schedule = False
            return

        raw = "".join(self._capture_buf)
        mode = self._capture_tag

        if mode == "h2" and tag == "h2":
            self._first_name = _clean_text(raw)
            self._stop_capture()
        elif mode == "h1" and tag == "h1":
            self._last_name = _clean_text(raw)
            self._stop_capture()
        elif mode == "h4" and tag == "h4" and self._in_spec:
            val = _clean_text(raw)
            if val:
                self._specializations.append(val)
            self._stop_capture()
        elif mode == "hmo_header" and tag == "h4":
            if "HMO Accreditation" in raw:
                self._in_hmo = True
            self._stop_capture()
        elif mode == "hmo_li" and tag == "li":
            val = _clean_text(raw)
            if val:
                self._hmos.append(val)
            self._stop_capture()
        elif mode == "sched_h4" and tag == "h4":
            label = _clean_text(raw)
            if self._current_sched_place:
                self._current_schedule = ClinicSchedule(location=label)
                self._schedules.append(self._current_schedule)
                self._pending_sched_label = None
            else:
                self._pending_sched_label = label
            self._current_sched_place = False
            self._stop_capture()
        elif mode == "p" and tag == "p":
            self._assign_schedule_field(raw)
            self._stop_capture()

    def handle_data(self, data: str) -> None:
        if self._capture_tag is not None:
            self._capture_buf.append(data)

    def _start_capture(self, mode: str) -> None:
        self._capture_tag = mode
        self._capture_buf = []

    def _stop_capture(self) -> None:
        self._capture_tag = None
        self._capture_buf = []

    def _assign_schedule_field(self, raw: str) -> None:
        if self._current_schedule is None or not self._pending_sched_label:
            return
        label = self._pending_sched_label.lower()
        if "time day" in label:
            lines = [_clean_text(line) for line in raw.splitlines()]
            self._current_schedule.schedule = [line for line in lines if line]
        else:
            val = _clean_text(raw)
            if not val:
                return
            if "bldg/room" in label:
                self._current_schedule.room = val
            elif "office number" in label:
                self._current_schedule.office_number = val
            elif "secretary" in label:
                self._current_schedule.secretary_contact = val
            elif "appointment" in label:
                self._current_schedule.appointment_contact = val
            else:
                self._current_schedule.extra[self._pending_sched_label] = val
        self._pending_sched_label = None

    def _reset_doctor(self) -> None:
        self._in_nsd = False
        self._in_spec = False
        self._in_hmo = False
        self._in_schedule = False
        self._capture_tag = None
        self._capture_buf = []
        self._pending_sched_label = None
        self._current_sched_place = False
        self._doctor_code = None
        self._first_name = ""
        self._last_name = ""
        self._specializations = []
        self._hmos = []
        self._schedules = []
        self._current_schedule = None

    def _finalize_doctor(self) -> None:
        full_name = f"{self._first_name} {self._last_name}".strip()
        if not full_name:
            return
        self.doctors.append(
            Doctor(
                doctor_code=self._doctor_code,
                first_name=self._first_name,
                last_name=self._last_name,
                full_name=full_name,
                specializations=self._specializations,
                hmos=self._hmos,
                schedules=self._schedules,
            )
        )


class _MetadataParser(HTMLParser):
    """Parses <select> dropdown options for specialties, subspecialties, HMOs, etc."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.metadata = DirectoryMetadata()
        self._current_select: str | None = None
        self._in_option = False
        self._opt_value = ""
        self._opt_id = ""
        self._opt_text: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr_map = dict(attrs)
        if tag == "select":
            sel_id = attr_map.get("id")
            if sel_id in (
                "doctorSpecialty",
                "doctorSubSpecialty",
                "doctorHmo",
                "doctorHospital",
                "doctorLeave",
            ):
                self._current_select = sel_id
        elif tag == "option" and self._current_select is not None:
            self._in_option = True
            self._opt_value = (attr_map.get("value") or "").strip()
            self._opt_id = (attr_map.get("id") or "").strip()
            self._opt_text = []

    def handle_endtag(self, tag: str) -> None:
        if tag == "select":
            self._current_select = None
        elif tag == "option" and self._in_option:
            label = _clean_text("".join(self._opt_text))
            val = self._opt_value
            if val:
                if self._current_select == "doctorSpecialty":
                    self.metadata.specialties[val] = label
                elif self._current_select == "doctorSubSpecialty":
                    self.metadata.sub_specialties.setdefault(self._opt_id, []).append(val)
                elif self._current_select == "doctorHmo":
                    hospital_key = self._opt_id.removeprefix("HMO_") or "ALL"
                    self.metadata.hmos.setdefault(hospital_key, []).append(
                        {"code": val, "name": label}
                    )
                elif self._current_select == "doctorHospital":
                    self.metadata.hospitals[val] = label
                elif self._current_select == "doctorLeave":
                    self.metadata.leave_statuses[val] = label
            self._in_option = False

    def handle_data(self, data: str) -> None:
        if self._in_option:
            self._opt_text.append(data)


def parse_doctors(html: str) -> list[Doctor]:
    """Parse all doctor records from an SLMC directory HTML page."""
    parser = _ArticleParser()
    parser.feed(html)
    parser.close()
    return parser.doctors


def parse_metadata(html: str) -> DirectoryMetadata:
    """Parse filter dropdown metadata from the SLMC directory HTML page."""
    parser = _MetadataParser()
    parser.feed(html)
    parser.close()
    return parser.metadata
