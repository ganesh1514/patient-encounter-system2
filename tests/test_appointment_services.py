import pytest
from datetime import timedelta
from src.services.appointment_service import (
    create_appointment,
    get_appointments_by_date,
    AppointmentConflictError,
    AppointmentValidationError,
    _check_overlap,
)
from src.schemas.appointment import AppointmentCreate


class TestAppointmentCreation:
    """Tests for appointment creation functionality."""

    def test_create_appointment_success(
        self, db_session, sample_patient, sample_doctor, future_datetime
    ):
        """Test successful appointment creation with valid start_time and duration."""
        start_time = future_datetime
        duration = 30

        payload = AppointmentCreate(
            patient_id=sample_patient.id,
            doctor_id=sample_doctor.id,
            start_datetime=start_time,
            duration_minutes=duration,
        )
        appointment = create_appointment(db_session, payload)

        assert appointment.id is not None
        assert appointment.patient_id == sample_patient.id
        assert appointment.doctor_id == sample_doctor.id
        assert appointment.duration_minutes == duration

    def test_create_appointment_past_start_time(
        self, db_session, sample_patient, sample_doctor, past_datetime
    ):
        """Test appointment with past start_time is rejected."""
        start_time = past_datetime
        duration = 30

        payload = AppointmentCreate(
            patient_id=sample_patient.id,
            doctor_id=sample_doctor.id,
            start_datetime=start_time,
            duration_minutes=duration,
        )

        with pytest.raises(
            AppointmentValidationError,
            match="start_time must be scheduled in the future",
        ):
            create_appointment(db_session, payload)

    def test_create_appointment_inactive_doctor(
        self, db_session, sample_patient, inactive_doctor, future_datetime
    ):
        """Test appointment with inactive doctor is rejected."""
        start_time = future_datetime
        duration = 30

        payload = AppointmentCreate(
            patient_id=sample_patient.id,
            doctor_id=inactive_doctor.id,
            start_datetime=start_time,
            duration_minutes=duration,
        )

        with pytest.raises(AppointmentValidationError, match="inactive"):
            create_appointment(db_session, payload)

    def test_create_appointment_patient_not_found(
        self, db_session, sample_doctor, future_datetime
    ):
        """Test appointment with non-existent patient."""
        start_time = future_datetime
        duration = 30

        payload = AppointmentCreate(
            patient_id=999,
            doctor_id=sample_doctor.id,
            start_datetime=start_time,
            duration_minutes=duration,
        )

        with pytest.raises(AppointmentValidationError, match="Patient not found"):
            create_appointment(db_session, payload)

    def test_create_appointment_doctor_not_found(
        self, db_session, sample_patient, future_datetime
    ):
        """Test appointment with non-existent doctor."""
        start_time = future_datetime
        duration = 30

        payload = AppointmentCreate(
            patient_id=sample_patient.id,
            doctor_id=999,
            start_datetime=start_time,
            duration_minutes=duration,
        )

        with pytest.raises(AppointmentValidationError, match="Doctor not found"):
            create_appointment(db_session, payload)

    def test_appointment_created_timestamp(
        self, db_session, sample_patient, sample_doctor, future_datetime
    ):
        """Test appointment has created_at timestamp."""
        start_time = future_datetime
        duration = 30

        payload = AppointmentCreate(
            patient_id=sample_patient.id,
            doctor_id=sample_doctor.id,
            start_datetime=start_time,
            duration_minutes=duration,
        )
        appointment = create_appointment(db_session, payload)

        assert appointment.created_at is not None


class TestOverlapDetection:
    """Tests for appointment overlap detection logic."""

    def test_exact_overlap_same_start_time(
        self, db_session, sample_patient, sample_doctor, future_datetime
    ):
        """Test exact overlap when appointments have same start_time."""
        start_time = future_datetime
        duration_first = 60
        duration_second = 30

        # Create first appointment
        payload1 = AppointmentCreate(
            patient_id=sample_patient.id,
            doctor_id=sample_doctor.id,
            start_datetime=start_time,
            duration_minutes=duration_first,
        )
        create_appointment(db_session, payload1)

        # Try to create overlapping appointment with same start_time
        payload2 = AppointmentCreate(
            patient_id=sample_patient.id,
            doctor_id=sample_doctor.id,
            start_datetime=start_time,
            duration_minutes=duration_second,
        )

        with pytest.raises(AppointmentConflictError, match="overlap"):
            create_appointment(db_session, payload2)

    def test_partial_overlap_new_starts_during_existing(
        self, db_session, sample_patient, sample_doctor, future_datetime
    ):
        """Test overlap when new appointment start_time is during existing appointment."""
        existing_start_time = future_datetime
        existing_duration = 60

        # New appointment starts 30 minutes into existing appointment
        new_start_time = future_datetime + timedelta(minutes=30)
        new_duration = 60

        # Create first appointment
        payload1 = AppointmentCreate(
            patient_id=sample_patient.id,
            doctor_id=sample_doctor.id,
            start_datetime=existing_start_time,
            duration_minutes=existing_duration,
        )
        create_appointment(db_session, payload1)

        # Try to create overlapping appointment
        payload2 = AppointmentCreate(
            patient_id=sample_patient.id,
            doctor_id=sample_doctor.id,
            start_datetime=new_start_time,
            duration_minutes=new_duration,
        )

        with pytest.raises(AppointmentConflictError, match="overlap"):
            create_appointment(db_session, payload2)

    def test_partial_overlap_new_ends_during_existing(
        self, db_session, sample_patient, sample_doctor, future_datetime
    ):
        """Test overlap when new appointment ends during existing appointment."""
        # First appointment starts at future_datetime + 1 hour
        existing_start_time = future_datetime + timedelta(hours=1)
        existing_duration = 60

        # New appointment starts before and overlaps into existing
        new_start_time = future_datetime + timedelta(minutes=30)
        new_duration = 60  # Ends 30 minutes into existing appointment

        # Create first appointment
        payload1 = AppointmentCreate(
            patient_id=sample_patient.id,
            doctor_id=sample_doctor.id,
            start_datetime=existing_start_time,
            duration_minutes=existing_duration,
        )
        create_appointment(db_session, payload1)

        # Try to create overlapping appointment
        payload2 = AppointmentCreate(
            patient_id=sample_patient.id,
            doctor_id=sample_doctor.id,
            start_datetime=new_start_time,
            duration_minutes=new_duration,
        )

        with pytest.raises(AppointmentConflictError, match="overlap"):
            create_appointment(db_session, payload2)

    def test_no_overlap_appointments_back_to_back(
        self, db_session, sample_patient, sample_doctor, future_datetime
    ):
        """Test no overlap when appointments are back-to-back (no gap, no overlap)."""
        first_start_time = future_datetime
        first_duration = 60

        # Second appointment starts exactly when first ends
        second_start_time = future_datetime + timedelta(minutes=60)
        second_duration = 30

        # Create first appointment
        payload1 = AppointmentCreate(
            patient_id=sample_patient.id,
            doctor_id=sample_doctor.id,
            start_datetime=first_start_time,
            duration_minutes=first_duration,
        )
        create_appointment(db_session, payload1)

        # Create second appointment - should succeed (no overlap)
        payload2 = AppointmentCreate(
            patient_id=sample_patient.id,
            doctor_id=sample_doctor.id,
            start_datetime=second_start_time,
            duration_minutes=second_duration,
        )
        appointment2 = create_appointment(db_session, payload2)

        assert appointment2.id is not None

    def test_no_overlap_appointments_with_gap(
        self, db_session, sample_patient, sample_doctor, future_datetime
    ):
        """Test no overlap when appointments have gap between them."""
        first_start_time = future_datetime
        first_duration = 60

        # Second appointment starts 2 hours after first starts (1 hour gap)
        second_start_time = future_datetime + timedelta(hours=2)
        second_duration = 30

        # Create first appointment
        payload1 = AppointmentCreate(
            patient_id=sample_patient.id,
            doctor_id=sample_doctor.id,
            start_datetime=first_start_time,
            duration_minutes=first_duration,
        )
        create_appointment(db_session, payload1)

        # Create second appointment - should succeed (no overlap)
        payload2 = AppointmentCreate(
            patient_id=sample_patient.id,
            doctor_id=sample_doctor.id,
            start_datetime=second_start_time,
            duration_minutes=second_duration,
        )
        appointment2 = create_appointment(db_session, payload2)

        assert appointment2.id is not None

    def test_overlap_new_completely_contains_existing(
        self, db_session, sample_patient, sample_doctor, future_datetime
    ):
        """Test overlap when new appointment completely contains existing."""
        # Existing appointment
        existing_start_time = future_datetime + timedelta(minutes=30)
        existing_duration = 30

        # New appointment starts before and ends after existing
        new_start_time = future_datetime
        new_duration = 120

        # Create first appointment
        payload1 = AppointmentCreate(
            patient_id=sample_patient.id,
            doctor_id=sample_doctor.id,
            start_datetime=existing_start_time,
            duration_minutes=existing_duration,
        )
        create_appointment(db_session, payload1)

        # Try to create appointment that contains existing
        payload2 = AppointmentCreate(
            patient_id=sample_patient.id,
            doctor_id=sample_doctor.id,
            start_datetime=new_start_time,
            duration_minutes=new_duration,
        )

        with pytest.raises(AppointmentConflictError, match="overlap"):
            create_appointment(db_session, payload2)

    def test_overlap_existing_completely_contains_new(
        self, db_session, sample_patient, sample_doctor, future_datetime
    ):
        """Test overlap when existing appointment completely contains new."""
        # Existing appointment - long duration
        existing_start_time = future_datetime
        existing_duration = 120

        # New appointment is completely within existing
        new_start_time = future_datetime + timedelta(minutes=30)
        new_duration = 30

        # Create first appointment
        payload1 = AppointmentCreate(
            patient_id=sample_patient.id,
            doctor_id=sample_doctor.id,
            start_datetime=existing_start_time,
            duration_minutes=existing_duration,
        )
        create_appointment(db_session, payload1)

        # Try to create appointment within existing
        payload2 = AppointmentCreate(
            patient_id=sample_patient.id,
            doctor_id=sample_doctor.id,
            start_datetime=new_start_time,
            duration_minutes=new_duration,
        )

        with pytest.raises(AppointmentConflictError, match="overlap"):
            create_appointment(db_session, payload2)


class TestCheckOverlapFunction:
    """Unit tests for the _check_overlap helper function."""

    def test_check_overlap_returns_true_for_exact_overlap(self, future_datetime):
        """Test _check_overlap returns True for same start_time."""
        start_time = future_datetime
        duration = 60

        result = _check_overlap(
            existing_start_time=start_time,
            existing_duration=duration,
            new_start_time=start_time,
            new_duration=30,
        )

        assert result is True

    def test_check_overlap_returns_true_for_partial_overlap(self, future_datetime):
        """Test _check_overlap returns True for partial overlap."""
        existing_start_time = future_datetime
        existing_duration = 60

        new_start_time = future_datetime + timedelta(minutes=30)
        new_duration = 60

        result = _check_overlap(
            existing_start_time=existing_start_time,
            existing_duration=existing_duration,
            new_start_time=new_start_time,
            new_duration=new_duration,
        )

        assert result is True

    def test_check_overlap_returns_false_for_no_overlap(self, future_datetime):
        """Test _check_overlap returns False when no overlap."""
        existing_start_time = future_datetime
        existing_duration = 60

        # New appointment starts after existing ends
        new_start_time = future_datetime + timedelta(hours=2)
        new_duration = 30

        result = _check_overlap(
            existing_start_time=existing_start_time,
            existing_duration=existing_duration,
            new_start_time=new_start_time,
            new_duration=new_duration,
        )

        assert result is False

    def test_check_overlap_returns_false_for_back_to_back(self, future_datetime):
        """Test _check_overlap returns False for back-to-back appointments."""
        existing_start_time = future_datetime
        existing_duration = 60

        # New appointment starts exactly when existing ends
        new_start_time = future_datetime + timedelta(minutes=60)
        new_duration = 30

        result = _check_overlap(
            existing_start_time=existing_start_time,
            existing_duration=existing_duration,
            new_start_time=new_start_time,
            new_duration=new_duration,
        )

        assert result is False


class TestGetAppointmentsByDate:
    """Tests for retrieving appointments by date."""

    def test_get_appointments_by_date_empty(self, db_session):
        """Test getting appointments when none exist."""
        from datetime import date

        result = get_appointments_by_date(db_session, date.today())
        assert result == []

    def test_get_appointments_by_date_with_doctor_filter(
        self, db_session, sample_patient, sample_doctor, future_datetime
    ):
        """Test getting appointments filtered by doctor."""
        start_time = future_datetime
        duration = 30

        payload = AppointmentCreate(
            patient_id=sample_patient.id,
            doctor_id=sample_doctor.id,
            start_datetime=start_time,
            duration_minutes=duration,
        )
        create_appointment(db_session, payload)

        result = get_appointments_by_date(
            db_session, start_time.date(), doctor_id=sample_doctor.id
        )
        assert len(result) == 1
        assert result[0].doctor_id == sample_doctor.id

    def test_get_appointments_by_date_returns_all_for_date(
        self, db_session, sample_patient, sample_doctor, future_datetime
    ):
        """Test getting all appointments for a specific date."""
        start_time_1 = future_datetime
        start_time_2 = future_datetime + timedelta(hours=3)
        duration = 30

        # Create two appointments on same date
        payload1 = AppointmentCreate(
            patient_id=sample_patient.id,
            doctor_id=sample_doctor.id,
            start_datetime=start_time_1,
            duration_minutes=duration,
        )
        create_appointment(db_session, payload1)

        payload2 = AppointmentCreate(
            patient_id=sample_patient.id,
            doctor_id=sample_doctor.id,
            start_datetime=start_time_2,
            duration_minutes=duration,
        )
        create_appointment(db_session, payload2)

        result = get_appointments_by_date(db_session, start_time_1.date())
        assert len(result) == 2
