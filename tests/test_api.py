import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from datetime import datetime, timezone, timedelta

from src.database import Base, get_db
from src.main import app


@pytest.fixture(scope="function")
def test_client():
    """Create test client with in-memory SQLite database."""
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    @event.listens_for(engine, "connect")
    def set_sqlite_pragma(dbapi_connection, connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(bind=engine)

    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    client = TestClient(app)

    yield client

    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=engine)


class TestPatientAPI:
    """Test Patient API endpoints."""

    def test_create_patient_returns_201(self, test_client):
        response = test_client.post(
            "/patients",
            json={
                "first_name": "John",
                "last_name": "Doe",
                "email": "john@example.com",
                "phone_number": "1234567890",
            },
        )
        assert response.status_code == 201
        data = response.json()
        assert data["first_name"] == "John"
        assert data["email"] == "john@example.com"
        assert "id" in data

    def test_create_patient_invalid_email_returns_400(self, test_client):
        response = test_client.post(
            "/patients",
            json={"first_name": "John", "email": "invalid-email"},
        )
        assert response.status_code == 400

    def test_create_patient_missing_required_field_returns_400(self, test_client):
        response = test_client.post(
            "/patients",
            json={"last_name": "Doe", "email": "john@example.com"},
        )
        assert response.status_code == 400

    def test_get_patient_returns_200(self, test_client):
        create_response = test_client.post(
            "/patients",
            json={"first_name": "Jane", "email": "jane@example.com"},
        )
        patient_id = create_response.json()["id"]

        response = test_client.get(f"/patients/{patient_id}")
        assert response.status_code == 200
        assert response.json()["first_name"] == "Jane"

    def test_get_patient_not_found_returns_404(self, test_client):
        response = test_client.get("/patients/999999")
        assert response.status_code == 404

    def test_delete_patient_returns_204(self, test_client):
        create_response = test_client.post(
            "/patients",
            json={"first_name": "ToDelete", "email": "delete@example.com"},
        )
        patient_id = create_response.json()["id"]

        response = test_client.delete(f"/patients/{patient_id}")
        assert response.status_code == 204

    def test_delete_patient_not_found_returns_404(self, test_client):
        response = test_client.delete("/patients/999999")
        assert response.status_code == 404

    def test_delete_patient_with_appointments_returns_400(self, test_client):
        patient_response = test_client.post(
            "/patients",
            json={"first_name": "HasAppt", "email": "hasappt@example.com"},
        )
        patient_id = patient_response.json()["id"]

        doctor_response = test_client.post(
            "/doctors",
            json={"full_name": "Dr. Test", "specialization": "General"},
        )
        doctor_id = doctor_response.json()["id"]

        start_time = (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()

        test_client.post(
            "/appointments",
            json={
                "patient_id": patient_id,
                "doctor_id": doctor_id,
                "start_datetime": start_time,
                "duration_minutes": 30,
            },
        )

        response = test_client.delete(f"/patients/{patient_id}")
        assert response.status_code == 400
        assert "appointment" in response.json()["detail"].lower()


class TestDoctorAPI:
    """Test Doctor API endpoints."""

    def test_create_doctor_returns_201(self, test_client):
        response = test_client.post(
            "/doctors",
            json={
                "full_name": "Dr. Smith",
                "specialization": "Cardiology",
                "is_active": True,
            },
        )
        assert response.status_code == 201
        data = response.json()
        assert data["full_name"] == "Dr. Smith"
        assert data["is_active"] is True

    def test_get_doctor_returns_200(self, test_client):
        create_response = test_client.post(
            "/doctors",
            json={"full_name": "Dr. Jones", "specialization": "General"},
        )
        doctor_id = create_response.json()["id"]

        response = test_client.get(f"/doctors/{doctor_id}")
        assert response.status_code == 200
        assert response.json()["full_name"] == "Dr. Jones"

    def test_get_doctor_not_found_returns_404(self, test_client):
        response = test_client.get("/doctors/999999")
        assert response.status_code == 404

    def test_deactivate_doctor_returns_200(self, test_client):
        create_response = test_client.post(
            "/doctors",
            json={
                "full_name": "Dr. Active",
                "specialization": "Surgery",
                "is_active": True,
            },
        )
        doctor_id = create_response.json()["id"]

        response = test_client.patch(f"/doctors/{doctor_id}/deactivate")
        assert response.status_code == 200
        assert response.json()["is_active"] is False

    def test_activate_doctor_returns_200(self, test_client):
        create_response = test_client.post(
            "/doctors",
            json={
                "full_name": "Dr. Inactive",
                "specialization": "Dermatology",
                "is_active": False,
            },
        )
        doctor_id = create_response.json()["id"]

        response = test_client.patch(f"/doctors/{doctor_id}/activate")
        assert response.status_code == 200
        assert response.json()["is_active"] is True

    def test_deactivate_doctor_not_found_returns_404(self, test_client):
        response = test_client.patch("/doctors/999999/deactivate")
        assert response.status_code == 404

    def test_activate_doctor_not_found_returns_404(self, test_client):
        response = test_client.patch("/doctors/999999/activate")
        assert response.status_code == 404

    def test_delete_doctor_returns_204(self, test_client):
        create_response = test_client.post(
            "/doctors",
            json={"full_name": "Dr. ToDelete", "specialization": "General"},
        )
        doctor_id = create_response.json()["id"]

        response = test_client.delete(f"/doctors/{doctor_id}")
        assert response.status_code == 204

    def test_delete_doctor_not_found_returns_404(self, test_client):
        response = test_client.delete("/doctors/999999")
        assert response.status_code == 404

    def test_delete_doctor_with_appointments_returns_400(self, test_client):
        patient_response = test_client.post(
            "/patients",
            json={"first_name": "Test", "email": "docappt@example.com"},
        )
        patient_id = patient_response.json()["id"]

        doctor_response = test_client.post(
            "/doctors",
            json={"full_name": "Dr. HasAppt", "specialization": "General"},
        )
        doctor_id = doctor_response.json()["id"]

        start_time = (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()

        test_client.post(
            "/appointments",
            json={
                "patient_id": patient_id,
                "doctor_id": doctor_id,
                "start_datetime": start_time,
                "duration_minutes": 30,
            },
        )

        response = test_client.delete(f"/doctors/{doctor_id}")
        assert response.status_code == 400
        assert "appointment" in response.json()["detail"].lower()


class TestAppointmentAPI:
    """Test Appointment API endpoints."""

    def _create_patient_and_doctor(self, test_client, email_suffix=""):
        patient_response = test_client.post(
            "/patients",
            json={"first_name": "Test", "email": f"test{email_suffix}@example.com"},
        )
        doctor_response = test_client.post(
            "/doctors",
            json={"full_name": "Dr. Test", "specialization": "General"},
        )
        return patient_response.json()["id"], doctor_response.json()["id"]

    def test_create_appointment_returns_201(self, test_client):
        patient_id, doctor_id = self._create_patient_and_doctor(test_client)
        start_time = (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()

        response = test_client.post(
            "/appointments",
            json={
                "patient_id": patient_id,
                "doctor_id": doctor_id,
                "start_datetime": start_time,
                "duration_minutes": 30,
            },
        )
        assert response.status_code == 201
        data = response.json()
        assert data["patient_id"] == patient_id
        assert data["doctor_id"] == doctor_id
        assert data["duration_minutes"] == 30
        assert "end_datetime" in data

    def test_create_appointment_overlap_returns_409(self, test_client):
        patient_id, doctor_id = self._create_patient_and_doctor(test_client, "_overlap")
        start_time = (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()

        test_client.post(
            "/appointments",
            json={
                "patient_id": patient_id,
                "doctor_id": doctor_id,
                "start_datetime": start_time,
                "duration_minutes": 60,
            },
        )

        response = test_client.post(
            "/appointments",
            json={
                "patient_id": patient_id,
                "doctor_id": doctor_id,
                "start_datetime": start_time,
                "duration_minutes": 30,
            },
        )
        assert response.status_code == 409
        assert "overlap" in response.json()["detail"].lower()

    def test_create_appointment_partial_overlap_returns_409(self, test_client):
        patient_id, doctor_id = self._create_patient_and_doctor(test_client, "_partial")
        first_start_time = (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()

        test_client.post(
            "/appointments",
            json={
                "patient_id": patient_id,
                "doctor_id": doctor_id,
                "start_datetime": first_start_time,
                "duration_minutes": 60,
            },
        )

        overlap_start_time = (
            datetime.now(timezone.utc) + timedelta(days=1, minutes=30)
        ).isoformat()

        response = test_client.post(
            "/appointments",
            json={
                "patient_id": patient_id,
                "doctor_id": doctor_id,
                "start_datetime": overlap_start_time,
                "duration_minutes": 60,
            },
        )
        assert response.status_code == 409
        assert "overlap" in response.json()["detail"].lower()

    def test_create_appointment_no_overlap_back_to_back(self, test_client):
        patient_id, doctor_id = self._create_patient_and_doctor(test_client, "_b2b")
        first_start_time = datetime.now(timezone.utc) + timedelta(days=1)

        test_client.post(
            "/appointments",
            json={
                "patient_id": patient_id,
                "doctor_id": doctor_id,
                "start_datetime": first_start_time.isoformat(),
                "duration_minutes": 60,
            },
        )

        second_start_time = first_start_time + timedelta(minutes=60)

        response = test_client.post(
            "/appointments",
            json={
                "patient_id": patient_id,
                "doctor_id": doctor_id,
                "start_datetime": second_start_time.isoformat(),
                "duration_minutes": 30,
            },
        )
        assert response.status_code == 201

    def test_create_appointment_past_start_time_returns_400(self, test_client):
        patient_id, doctor_id = self._create_patient_and_doctor(test_client, "_past")
        past_start_time = (datetime.now(timezone.utc) - timedelta(days=1)).isoformat()

        response = test_client.post(
            "/appointments",
            json={
                "patient_id": patient_id,
                "doctor_id": doctor_id,
                "start_datetime": past_start_time,
                "duration_minutes": 30,
            },
        )
        assert response.status_code == 400

    def test_create_appointment_inactive_doctor_returns_400(self, test_client):
        patient_response = test_client.post(
            "/patients",
            json={"first_name": "Test", "email": "inactive_doc@example.com"},
        )
        patient_id = patient_response.json()["id"]

        doctor_response = test_client.post(
            "/doctors",
            json={
                "full_name": "Dr. Inactive",
                "specialization": "General",
                "is_active": False,
            },
        )
        doctor_id = doctor_response.json()["id"]

        start_time = (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()

        response = test_client.post(
            "/appointments",
            json={
                "patient_id": patient_id,
                "doctor_id": doctor_id,
                "start_datetime": start_time,
                "duration_minutes": 30,
            },
        )
        assert response.status_code == 400
        assert "inactive" in response.json()["detail"].lower()

    def test_create_appointment_invalid_duration_too_short_returns_400(
        self, test_client
    ):
        patient_id, doctor_id = self._create_patient_and_doctor(test_client, "_short")
        start_time = (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()

        response = test_client.post(
            "/appointments",
            json={
                "patient_id": patient_id,
                "doctor_id": doctor_id,
                "start_datetime": start_time,
                "duration_minutes": 10,
            },
        )
        assert response.status_code == 400

    def test_create_appointment_invalid_duration_too_long_returns_400(
        self, test_client
    ):
        patient_id, doctor_id = self._create_patient_and_doctor(test_client, "_long")
        start_time = (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()

        response = test_client.post(
            "/appointments",
            json={
                "patient_id": patient_id,
                "doctor_id": doctor_id,
                "start_datetime": start_time,
                "duration_minutes": 200,
            },
        )
        assert response.status_code == 400

    def test_create_appointment_patient_not_found_returns_400(self, test_client):
        doctor_response = test_client.post(
            "/doctors",
            json={"full_name": "Dr. Test", "specialization": "General"},
        )
        doctor_id = doctor_response.json()["id"]
        start_time = (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()

        response = test_client.post(
            "/appointments",
            json={
                "patient_id": 999999,
                "doctor_id": doctor_id,
                "start_datetime": start_time,
                "duration_minutes": 30,
            },
        )
        assert response.status_code == 400
        assert "patient" in response.json()["detail"].lower()

    def test_create_appointment_doctor_not_found_returns_400(self, test_client):
        patient_response = test_client.post(
            "/patients",
            json={"first_name": "Test", "email": "nodoc@example.com"},
        )
        patient_id = patient_response.json()["id"]
        start_time = (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()

        response = test_client.post(
            "/appointments",
            json={
                "patient_id": patient_id,
                "doctor_id": 999999,
                "start_datetime": start_time,
                "duration_minutes": 30,
            },
        )
        assert response.status_code == 400
        assert "doctor" in response.json()["detail"].lower()

    def test_get_appointments_returns_200(self, test_client):
        patient_id, doctor_id = self._create_patient_and_doctor(test_client, "_get")
        future_date = (datetime.now(timezone.utc) + timedelta(days=1)).date()

        start_time = datetime.combine(
            future_date,
            datetime.min.time().replace(hour=10),
            tzinfo=timezone.utc,
        ).isoformat()

        test_client.post(
            "/appointments",
            json={
                "patient_id": patient_id,
                "doctor_id": doctor_id,
                "start_datetime": start_time,
                "duration_minutes": 30,
            },
        )

        response = test_client.get(f"/appointments?date={future_date.isoformat()}")
        assert response.status_code == 200
        assert len(response.json()) >= 1

    def test_get_appointments_with_doctor_filter(self, test_client):
        patient_id, doctor_id = self._create_patient_and_doctor(test_client, "_filter")
        future_date = (datetime.now(timezone.utc) + timedelta(days=2)).date()

        start_time = datetime.combine(
            future_date,
            datetime.min.time().replace(hour=10),
            tzinfo=timezone.utc,
        ).isoformat()

        test_client.post(
            "/appointments",
            json={
                "patient_id": patient_id,
                "doctor_id": doctor_id,
                "start_datetime": start_time,
                "duration_minutes": 30,
            },
        )

        response = test_client.get(
            f"/appointments?date={future_date.isoformat()}&doctor_id={doctor_id}"
        )
        assert response.status_code == 200
        assert len(response.json()) >= 1

        response = test_client.get(
            f"/appointments?date={future_date.isoformat()}&doctor_id=999999"
        )
        assert response.status_code == 200
        assert len(response.json()) == 0

    def test_get_appointments_empty_date(self, test_client):
        future_date = (datetime.now(timezone.utc) + timedelta(days=100)).date()

        response = test_client.get(f"/appointments?date={future_date.isoformat()}")
        assert response.status_code == 200
        assert response.json() == []


class TestAppointmentOverlapScenarios:
    """Dedicated test class for various overlap scenarios."""

    def _create_patient_and_doctor(self, test_client, email_suffix=""):
        patient_response = test_client.post(
            "/patients",
            json={
                "first_name": "Test",
                "email": f"overlap_test{email_suffix}@example.com",
            },
        )
        doctor_response = test_client.post(
            "/doctors",
            json={"full_name": "Dr. Overlap Test", "specialization": "General"},
        )
        return patient_response.json()["id"], doctor_response.json()["id"]

    def test_overlap_exact_same_start_time_and_duration(self, test_client):
        patient_id, doctor_id = self._create_patient_and_doctor(test_client, "_exact")
        start_time = (datetime.now(timezone.utc) + timedelta(days=3)).isoformat()

        response1 = test_client.post(
            "/appointments",
            json={
                "patient_id": patient_id,
                "doctor_id": doctor_id,
                "start_datetime": start_time,
                "duration_minutes": 45,
            },
        )
        assert response1.status_code == 201

        response2 = test_client.post(
            "/appointments",
            json={
                "patient_id": patient_id,
                "doctor_id": doctor_id,
                "start_datetime": start_time,
                "duration_minutes": 45,
            },
        )
        assert response2.status_code == 409
        assert "overlap" in response2.json()["detail"].lower()

    def test_overlap_new_appointment_contained_within_existing(self, test_client):
        patient_id, doctor_id = self._create_patient_and_doctor(test_client, "_contain")
        existing_start_time = datetime.now(timezone.utc) + timedelta(days=4)

        test_client.post(
            "/appointments",
            json={
                "patient_id": patient_id,
                "doctor_id": doctor_id,
                "start_datetime": existing_start_time.isoformat(),
                "duration_minutes": 120,
            },
        )

        new_start_time = existing_start_time + timedelta(minutes=30)

        response = test_client.post(
            "/appointments",
            json={
                "patient_id": patient_id,
                "doctor_id": doctor_id,
                "start_datetime": new_start_time.isoformat(),
                "duration_minutes": 30,
            },
        )
        assert response.status_code == 409
        assert "overlap" in response.json()["detail"].lower()

    def test_overlap_existing_contained_within_new(self, test_client):
        patient_id, doctor_id = self._create_patient_and_doctor(test_client, "_reverse")
        existing_start_time = datetime.now(timezone.utc) + timedelta(days=5, hours=1)

        test_client.post(
            "/appointments",
            json={
                "patient_id": patient_id,
                "doctor_id": doctor_id,
                "start_datetime": existing_start_time.isoformat(),
                "duration_minutes": 30,
            },
        )

        new_start_time = datetime.now(timezone.utc) + timedelta(days=5)

        response = test_client.post(
            "/appointments",
            json={
                "patient_id": patient_id,
                "doctor_id": doctor_id,
                "start_datetime": new_start_time.isoformat(),
                "duration_minutes": 180,
            },
        )
        assert response.status_code == 409
        assert "overlap" in response.json()["detail"].lower()

    def test_no_overlap_different_doctors(self, test_client):
        patient_response = test_client.post(
            "/patients",
            json={"first_name": "Multi", "email": "multi_doctor@example.com"},
        )
        patient_id = patient_response.json()["id"]

        doctor1_response = test_client.post(
            "/doctors",
            json={"full_name": "Dr. First", "specialization": "General"},
        )
        doctor1_id = doctor1_response.json()["id"]

        doctor2_response = test_client.post(
            "/doctors",
            json={"full_name": "Dr. Second", "specialization": "Surgery"},
        )
        doctor2_id = doctor2_response.json()["id"]

        start_time = (datetime.now(timezone.utc) + timedelta(days=6)).isoformat()

        response1 = test_client.post(
            "/appointments",
            json={
                "patient_id": patient_id,
                "doctor_id": doctor1_id,
                "start_datetime": start_time,
                "duration_minutes": 60,
            },
        )
        assert response1.status_code == 201

        response2 = test_client.post(
            "/appointments",
            json={
                "patient_id": patient_id,
                "doctor_id": doctor2_id,
                "start_datetime": start_time,
                "duration_minutes": 60,
            },
        )
        assert response2.status_code == 201
