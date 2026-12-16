"""FastAPI REST API server wrapping the SLMC Doctors Directory."""

import threading
from typing import Literal

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
import uvicorn

from .client import SLMCClient, SLMCError

_thread_local = threading.local()


def _get_client() -> SLMCClient:
    client = getattr(_thread_local, "client", None)
    if client is None:
        client = SLMCClient()
        _thread_local.client = client
    return client


class ClinicScheduleSchema(BaseModel):
    location: str = Field(..., examples=["Quezon City"])
    room: str | None = Field(default=None, examples=["MAB 523"])
    schedule: list[str] = Field(default_factory=list, examples=[["Mon 03:00 PM - 05:00 PM"]])
    office_number: str | None = Field(default=None, examples=["8-7230101 L6523"])
    secretary_contact: str | None = Field(default=None, examples=["+639178588264"])
    appointment_contact: str | None = None
    extra: dict[str, str] = Field(default_factory=dict)


class DoctorSchema(BaseModel):
    doctor_code: str | None = Field(default=None, examples=["1008"])
    first_name: str = Field(..., examples=["LORNA RAMOS"])
    last_name: str = Field(..., examples=["ABAD"])
    full_name: str = Field(..., examples=["LORNA RAMOS ABAD"])
    specializations: list[str] = Field(
        default_factory=list, examples=[["PEDIATRICS-PEDIATRIC ENDOCRINOLOGY"]]
    )
    hmos: list[str] = Field(default_factory=list)
    schedules: list[ClinicScheduleSchema] = Field(default_factory=list)


class SearchResponseSchema(BaseModel):
    total: int = Field(..., examples=[1])
    page: int | None = Field(default=None, examples=[0])
    size: int | None = Field(default=None, examples=[20])
    count: int = Field(..., examples=[1])
    doctors: list[DoctorSchema] = Field(default_factory=list)


class HMOEntrySchema(BaseModel):
    code: str
    name: str


class DirectoryMetadataSchema(BaseModel):
    specialties: dict[str, str]
    sub_specialties: dict[str, list[str]]
    hmos: dict[str, list[HMOEntrySchema]]
    hospitals: dict[str, str]
    leave_statuses: dict[str, str]


class HealthResponseSchema(BaseModel):
    status: str = Field(..., examples=["ok"])
    endpoints: list[str]


app = FastAPI(
    title="SLMC Doctors Directory API",
    version="1.0.0",
    description=(
        "FastAPI wrapper for the St. Luke's Medical Center Doctors Directory "
        "(https://doctorsdirectory.stlukesmedicalcenter.com.ph/index.html)."
    ),
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["GET", "OPTIONS"],
    allow_headers=["*"],
)


@app.get("/health", response_model=HealthResponseSchema, tags=["System"])
def get_health() -> HealthResponseSchema:
    """Health check endpoint."""
    return HealthResponseSchema(
        status="ok",
        endpoints=["/health", "/metadata", "/doctors", "/docs", "/redoc", "/openapi.json"],
    )


@app.get("/metadata", response_model=DirectoryMetadataSchema, tags=["Directory"])
def get_metadata() -> dict:
    """Fetch available specialties, sub-specialties, HMOs, hospitals, and leave statuses."""
    try:
        return _get_client().get_metadata().to_dict()
    except SLMCError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@app.get("/doctors", response_model=SearchResponseSchema, tags=["Doctors"])
def search_doctors(
    last_name: str = Query(default="", description="Doctor's surname or numeric code"),
    first_name: str = Query(default="", description="Doctor's first name"),
    specialty: str = Query(default="", description="Specialty code (see /metadata)"),
    sub_specialty: str = Query(default="", description="Sub-specialty name (see /metadata)"),
    hmo: str = Query(default="", description="HMO code (see /metadata)"),
    hospital: Literal["BOTH", "QC", "GC", "TEL", "COVID"] = Query(
        default="BOTH", description="Hospital location filter"
    ),
    leave: Literal["0", "1", "2"] = Query(
        default="0", description="0=All, 1=On Leave, 2=On Board"
    ),
    page: int = Query(default=0, ge=0, description="0-based page index"),
    size: int = Query(default=20, ge=1, description="Results per page"),
    all: bool = Query(default=False, description="Auto-paginate all results up to max_results"),
    max_results: int = Query(default=200, ge=1, description="Maximum results when all=true"),
) -> dict:
    """Search the SLMC Doctors Directory."""
    client = _get_client()
    common_kwargs = {
        "last_name": last_name,
        "first_name": first_name,
        "specialty": specialty,
        "sub_specialty": sub_specialty,
        "hmo": hmo,
        "hospital": hospital,
        "leave": leave,
    }
    try:
        if all:
            doctors = list(
                client.iter_doctors(
                    **common_kwargs,
                    page_size=min(max(size, 20), 100),
                    max_results=max_results,
                )
            )
            return {
                "total": len(doctors),
                "page": None,
                "size": None,
                "count": len(doctors),
                "doctors": [d.to_dict() for d in doctors],
            }
        return client.search_doctors(**common_kwargs, page=page, size=size).to_dict()
    except SLMCError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


def run_server(host: str = "127.0.0.1", port: int = 8000) -> None:
    """Start the Uvicorn ASGI server for the FastAPI app."""
    uvicorn.run(app, host=host, port=port)
