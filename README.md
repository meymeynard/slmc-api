# SLMC Doctors Directory API Wrapper

FastAPI REST API, Python client, and CLI wrapper for the [St. Luke's Medical Center Doctors Directory](https://doctorsdirectory.stlukesmedicalcenter.com.ph/index.html).

## Features

- Zero-dependency core client & HTML parser (`slmc_api.client`, `slmc_api.parser`)
- Automatic session cookie handling (`JSESSIONID`, `citrix_ns_id`, and `citrix_ns_seed` HMAC-SHA256 `MC` cookie)
- Structured parsing of doctor codes, names, specializations, HMO accreditations, and clinic/teleconsult schedules
- **FastAPI** REST server with Pydantic validation, built-in Swagger UI (`/docs`), ReDoc (`/redoc`), and OpenAPI schema (`/openapi.json`)
- CLI for terminal queries

## Python Usage

```python
from slmc_api import SLMCClient

client = SLMCClient()
result = client.search_doctors(first_name="Juan Dela Cruz", hospital="BOTH", size=20)
print(f"Total matches: {result.total}")
for doc in result.doctors:
    print(doc.full_name, doc.specializations)
```

## CLI Usage

```bash
# Search by name
python3 -m slmc_api search --first-name Juan --last-name "Dela Cruz" --size 20

# Search by surname
python3 -m slmc_api search --last-name Dee

# Fetch all available specialties, HMOs, and hospitals
python3 -m slmc_api metadata

# Start the FastAPI server (via CLI or uvicorn)
.venv/bin/python -m slmc_api serve --host 127.0.0.1 --port 8000
# or:
.venv/bin/uvicorn slmc_api.server:app --host 127.0.0.1 --port 8000
```

## REST API Endpoints

- `GET /docs` — Interactive Swagger UI
- `GET /redoc` — ReDoc documentation
- `GET /openapi.json` — OpenAPI schema (also exported at `openapi.json`)
- `GET /health` — Health check
- `GET /metadata` — Lists specialties, sub-specialties, HMOs, hospitals, and leave statuses
- `GET /doctors` — Query doctors using query parameters:
  - `last_name` (surname or doctor code)
  - `first_name`
  - `specialty` (e.g. `CARDIO`, `PEDIA`)
  - `sub_specialty`
  - `hmo`
  - `hospital` (`BOTH`, `QC`, `GC`, `TEL`, `COVID`)
  - `leave` (`0`=All, `1`=On Leave, `2`=On Board)
  - `page` (0-based, default `0`)
  - `size` (default `20`)
  - `all` (`true` to paginate up to `max_results`, default `200`)

Example:

```bash
curl "http://127.0.0.1:8000/doctors?first_name=Juan&last_name=Dela+Cruz&size=10"
```

## Running Tests

```bash
.venv/bin/python -m unittest discover -s tests -v
```

## Docker

```bash
# Build and run with Docker Compose
docker compose up --build

# Or build and run directly with Docker
docker build -t slmc-doctors-api .
docker run --rm -p 8000:8000 slmc-doctors-api
```

## Disclaimer

This project was created using Antigravity. It is an unofficial wrapper and is not affiliated with or endorsed by St. Luke's Medical Center.
