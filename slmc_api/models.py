"""Data models for the SLMC Doctors Directory API wrapper."""

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class ClinicSchedule:
    """A clinic or teleconsult schedule entry for a doctor."""

    location: str
    room: str | None = None
    schedule: list[str] = field(default_factory=list)
    office_number: str | None = None
    secretary_contact: str | None = None
    appointment_contact: str | None = None
    extra: dict[str, str] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class Doctor:
    """A doctor record from the SLMC Doctors Directory."""

    doctor_code: str | None
    first_name: str
    last_name: str
    full_name: str
    specializations: list[str] = field(default_factory=list)
    hmos: list[str] = field(default_factory=list)
    schedules: list[ClinicSchedule] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class SearchResult:
    """Paginated search result from the directory."""

    total: int
    page: int
    size: int
    doctors: list[Doctor] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "total": self.total,
            "page": self.page,
            "size": self.size,
            "count": len(self.doctors),
            "doctors": [d.to_dict() for d in self.doctors],
        }


@dataclass
class DirectoryMetadata:
    """Available filter options parsed from the directory page."""

    specialties: dict[str, str] = field(default_factory=dict)
    sub_specialties: dict[str, list[str]] = field(default_factory=dict)
    hmos: dict[str, list[dict[str, str]]] = field(default_factory=dict)
    hospitals: dict[str, str] = field(default_factory=dict)
    leave_statuses: dict[str, str] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
