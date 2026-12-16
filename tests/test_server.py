"""Unit tests for the FastAPI app, Swagger UI, and OpenAPI schema."""

import unittest

from fastapi.testclient import TestClient

from slmc_api.server import app


class FastAPIServerTestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.client = TestClient(app)

    def test_health_includes_docs(self) -> None:
        resp = self.client.get("/health")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["status"], "ok")
        self.assertIn("/docs", data["endpoints"])
        self.assertIn("/redoc", data["endpoints"])
        self.assertIn("/openapi.json", data["endpoints"])

    def test_openapi_json(self) -> None:
        resp = self.client.get("/openapi.json")
        self.assertEqual(resp.status_code, 200)
        spec = resp.json()
        self.assertTrue(spec["openapi"].startswith("3."))
        for expected_path in (
            "/",
            "/health",
            "/metadata",
            "/metadata/specialties",
            "/metadata/sub-specialties",
            "/metadata/hmos",
            "/metadata/hospitals",
            "/doctors",
            "/doctors/search",
            "/doctors/{doctor_code}",
        ):
            self.assertIn(expected_path, spec["paths"])

    def test_swagger_ui_docs(self) -> None:
        resp = self.client.get("/docs")
        self.assertEqual(resp.status_code, 200)
        self.assertIn("text/html", resp.headers.get("content-type", ""))
        self.assertIn("SwaggerUIBundle", resp.text)

    def test_invalid_hospital_validation(self) -> None:
        resp = self.client.get("/doctors?hospital=INVALID")
        self.assertEqual(resp.status_code, 422)


if __name__ == "__main__":
    unittest.main()
