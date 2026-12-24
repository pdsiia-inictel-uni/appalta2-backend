"""Controles de seguridad de la API (OWASP), sin BD, sin modelo y sin RustFS."""

import hashlib
import hmac
import time
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.database.connection import get_db
from app.database.station_measurement import UnknownSensorError
from app.main import app
from app.routes import maps, measurements
from app.schemas.station_measurement import StationMeasurementRequest
from app.services import auth
from app.services.signature_hmac import build_message
from scripts.setup_db import SQL_DIR, is_destructive

SECRET = "clave-de-prueba"
URL = "/api/v1/stations/EST001-PALTAS/measurements"


@pytest.fixture
def client():
    app.dependency_overrides[get_db] = lambda: SimpleNamespace(rollback=lambda: None)
    # Sin "with": no se ejecuta el arranque (precarga del modelo)
    yield TestClient(app, raise_server_exceptions=False)
    app.dependency_overrides.clear()


@pytest.fixture
def station(monkeypatch):
    station = SimpleNamespace(id=1, station_code="EST001-PALTAS", secret_key=SECRET, last_timestamp=0)
    station.saved, station.events = [], []

    def save(db, st, data):
        if any(m.sensor_code == "desconocido" for m in data.measurements):
            raise UnknownSensorError("Sensores no registrados: desconocido")
        st.last_timestamp = data.timestamp
        st.saved.append(data)
        return SimpleNamespace(id=77)

    monkeypatch.setattr(measurements, "get_station_by_station_code", lambda db, code: station)
    monkeypatch.setattr(measurements, "save_measurement", save)
    monkeypatch.setattr(measurements, "save_events", lambda db, m, st, data: station.events.append(m.id))
    return station


def send(client, sensor="ambient_temperature", offset=0, secret=SECRET):
    body = {"timestamp": int(time.time()) + offset, "measurements": [{"sensor_code": sensor, "value": 20.5}]}
    message = build_message("EST001-PALTAS", StationMeasurementRequest(**body))
    signature = hmac.new(secret.encode(), message.encode(), hashlib.sha256).hexdigest()
    return client.post(URL, json=body, headers={"Signature": signature})


def test_signed_measurement_is_stored_with_its_events(client, station):
    assert send(client).status_code == 200
    assert len(station.saved) == 1 and station.events == [77]


def test_replayed_or_older_measurement_is_rejected(client, station):
    assert send(client).status_code == 200
    assert send(client, offset=-5).json()["detail"] == "Timestamp repetido"
    station.last_timestamp = int(time.time()) + 100
    assert send(client).status_code == 401
    assert len(station.saved) == 1


def test_bad_signature_old_clock_and_unknown_sensor(client, station):
    assert send(client, secret="otra").status_code == 401
    assert send(client, offset=-4000).status_code == 401
    assert send(client, sensor="desconocido").status_code == 400
    assert station.saved == []


MAPPING = {
    "uuid_local": str(uuid4()), "storage_id": "vuelo-1", "field_mapping_name": "x", "flight_date": "2026-11-06",
    "field_id": 1, "estimated_area": 1, "num_images": 1, "num_detected_trees": 1, "flight_altitude": 1, "average_gsd": 1,
}  # fmt: skip


@pytest.mark.parametrize("path, body", [
    ("/api/v1/agroclimatic-reports/generate", {}),
    ("/api/v1/agroclimatic-reports/generate/stream", {}),
    ("/api/v1/knowledge/ask", {"question": "¿qué es la queresa?"}),
    ("/api/v1/field-mappings/create", MAPPING),
    ("/api/v1/field-mappings/vuelo-1/upload-urls", {"files": [{"name": "trees_ndvi.geojson"}]}),
    ("/api/v1/crop-fields/create", {}),
    ("/api/v1/chatbot/stream", {"question": "hola"}),
    ("/api/v1/diagnoses/sync/metadata", {}),
])  # fmt: skip
def test_writes_and_model_calls_require_a_session(client, path, body):
    assert client.post(path, json=body).status_code == 401


@pytest.mark.parametrize("storage_id", ["../otro", "a/b", "..", ".oculto", ""])
def test_storage_id_cannot_leave_its_folder(client, storage_id):
    headers = {"Authorization": f"Bearer {auth.create_access_token({'sub': 'a@b.pe'})}"}
    resp = client.post("/api/v1/field-mappings/create", json=MAPPING | {"storage_id": storage_id}, headers=headers)
    assert resp.status_code == 422


def test_internal_errors_are_not_shown_to_the_client(client, monkeypatch):
    def fail(key):
        raise RuntimeError("http://rustfs:9000 clave-interna")

    monkeypatch.setattr(maps, "object_exists", lambda key: True)
    monkeypatch.setattr(maps, "get_file_content", fail)
    for path in ("trees/ndvi", "trees/ndvi/summary"):
        resp = client.get(f"/api/v1/maps/vuelo-1/{path}")
        assert resp.status_code == 500 and "clave-interna" not in resp.text


def test_security_headers(client):
    headers = client.get("/no-existe").headers
    assert headers["x-content-type-options"] == "nosniff"
    assert headers["x-frame-options"] == "DENY"
    assert headers["referrer-policy"] == "no-referrer"


def test_password_change_revokes_access_tokens():
    user = SimpleNamespace(password_changed_at=None)
    db = SimpleNamespace(query=lambda m: SimpleNamespace(filter=lambda c: SimpleNamespace(first=lambda: user)))
    token = auth.create_access_token({"sub": "a@b.pe"})
    assert auth.get_current_user(token, db) is user
    user.password_changed_at = datetime.now(timezone.utc) + timedelta(seconds=5)
    with pytest.raises(auth.HTTPException):
        auth.get_current_user(token, db)


def test_destructive_migrations_are_detected():
    assert is_destructive((SQL_DIR / "011_create_agronomic_knowledge.sql").read_text(encoding="utf-8"))
    assert not is_destructive("-- DROP TABLE users;\n/* DROP SCHEMA x */ ALTER TABLE users ADD COLUMN a INT;")
