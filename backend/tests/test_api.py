"""Integration tests for FastAPI endpoints and PostgreSQL persistence."""

from pathlib import Path
import uuid

from fastapi.testclient import TestClient


def test_health_endpoint(client: TestClient) -> None:
    response = client.get("/api/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["database"] == "connected"


def test_upload_json_and_yaml_and_list_get_delete(
    client: TestClient, sample_specs_dir: Path
) -> None:
    json_bytes = (sample_specs_dir / "original_api.json").read_bytes()
    yaml_bytes = (sample_specs_dir / "original_api.yaml").read_bytes()

    resp_json = client.post(
        "/api/specifications/upload",
        files={"file": ("original_api.json", json_bytes, "application/json")},
    )
    assert resp_json.status_code == 201
    json_data = resp_json.json()
    assert json_data["format"] == "json"
    assert json_data["api_title"] == "User & Order Service API"
    assert json_data["parsed_summary"]["endpoint_count"] == 3

    resp_yaml = client.post(
        "/api/specifications/upload",
        files={"file": ("original_api.yaml", yaml_bytes, "application/yaml")},
        data={"name": "Baseline YAML"},
    )
    assert resp_yaml.status_code == 201
    yaml_data = resp_yaml.json()
    assert yaml_data["format"] == "yaml"
    assert yaml_data["name"] == "Baseline YAML"

    list_resp = client.get("/api/specifications")
    assert list_resp.status_code == 200
    assert len(list_resp.json()) == 2

    spec_id = json_data["id"]
    detail_resp = client.get(f"/api/specifications/{spec_id}")
    assert detail_resp.status_code == 200
    assert detail_resp.json()["specification_content"]["openapi"] == "3.0.3"

    delete_resp = client.delete(f"/api/specifications/{spec_id}")
    assert delete_resp.status_code == 204

    missing_resp = client.get(f"/api/specifications/{spec_id}")
    assert missing_resp.status_code == 404


def test_reject_invalid_upload_and_unsupported_extension(
    client: TestClient, sample_specs_dir: Path
) -> None:
    invalid_bytes = (sample_specs_dir / "invalid_api.json").read_bytes()
    resp = client.post(
        "/api/specifications/upload",
        files={"file": ("invalid_api.json", invalid_bytes, "application/json")},
    )
    assert resp.status_code == 422
    assert resp.json()["error"]["code"] == "INVALID_SPECIFICATION"

    bad_ext = client.post(
        "/api/specifications/upload",
        files={"file": ("readme.txt", b"not openapi", "text/plain")},
    )
    assert bad_ext.status_code == 400
    assert bad_ext.json()["error"]["code"] == "UNSUPPORTED_FILE_FORMAT"


def test_compare_and_persist_compatible_and_breaking_reports(
    client: TestClient, sample_specs_dir: Path
) -> None:
    orig_id = client.post(
        "/api/specifications/upload",
        files={
            "file": (
                "original_api.json",
                (sample_specs_dir / "original_api.json").read_bytes(),
                "application/json",
            )
        },
    ).json()["id"]

    compat_id = client.post(
        "/api/specifications/upload",
        files={
            "file": (
                "compatible_api.json",
                (sample_specs_dir / "compatible_api.json").read_bytes(),
                "application/json",
            )
        },
    ).json()["id"]

    breaking_id = client.post(
        "/api/specifications/upload",
        files={
            "file": (
                "breaking_api.json",
                (sample_specs_dir / "breaking_api.json").read_bytes(),
                "application/json",
            )
        },
    ).json()["id"]

    # 1. Compatible comparison
    compat_resp = client.post(
        "/api/analyses/compare",
        json={"old_spec_id": orig_id, "new_spec_id": compat_id},
    )
    assert compat_resp.status_code == 201
    compat_report = compat_resp.json()
    assert compat_report["breaking_changes"] == 0
    assert compat_report["non_breaking_changes"] > 0
    assert compat_report["risk_level"] == "LOW"
    assert compat_report["risk_score"] < 30

    # 2. Breaking comparison
    breaking_resp = client.post(
        "/api/analyses/compare",
        json={"old_spec_id": orig_id, "new_spec_id": breaking_id},
    )
    assert breaking_resp.status_code == 201
    breaking_report = breaking_resp.json()
    assert breaking_report["breaking_changes"] >= 6
    assert breaking_report["risk_level"] == "CRITICAL"
    assert breaking_report["risk_score"] >= 85
    assert len(breaking_report["changes"]) == breaking_report["total_changes"]
    assert all("severity" in ch for ch in breaking_report["changes"])

    # 3. Verify persistence via GET /api/analyses, GET /api/analyses/{id}, and sub-endpoints
    list_resp = client.get("/api/analyses")
    assert list_resp.status_code == 200
    analyses = list_resp.json()
    assert len(analyses) == 2

    analysis_id = breaking_report["id"]
    retrieved = client.get(f"/api/analyses/{analysis_id}")
    assert retrieved.status_code == 200
    retrieved_body = retrieved.json()
    assert retrieved_body["id"] == analysis_id
    assert retrieved_body["breaking_changes"] == breaking_report["breaking_changes"]
    assert len(retrieved_body["changes"]) == breaking_report["total_changes"]

    changes_resp = client.get(f"/api/analyses/{analysis_id}/changes?compatibility_status=BREAKING")
    assert changes_resp.status_code == 200
    assert len(changes_resp.json()) == breaking_report["breaking_changes"]

    compat_sub_resp = client.get(f"/api/analyses/{analysis_id}/compatibility")
    assert compat_sub_resp.status_code == 200
    assert compat_sub_resp.json()["is_backward_compatible"] is False

    risk_sub_resp = client.get(f"/api/analyses/{analysis_id}/risk")
    assert risk_sub_resp.status_code == 200
    assert risk_sub_resp.json()["risk_level"] == "CRITICAL"


def test_compare_rejects_invalid_and_missing_uuids(client: TestClient) -> None:
    bad_uuid = client.post(
        "/api/analyses/compare",
        json={"old_spec_id": "not-a-uuid", "new_spec_id": str(uuid.uuid4())},
    )
    assert bad_uuid.status_code == 422

    missing = client.post(
        "/api/analyses/compare",
        json={"old_spec_id": str(uuid.uuid4()), "new_spec_id": str(uuid.uuid4())},
    )
    assert missing.status_code == 404
    assert missing.json()["error"]["code"] == "RESOURCE_NOT_FOUND"

    missing_analysis = client.get(f"/api/analyses/{uuid.uuid4()}")
    assert missing_analysis.status_code == 404
