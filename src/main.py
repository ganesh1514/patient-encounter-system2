# from contextlib import asynccontextmanager
# from datetime import date
# from fastapi import FastAPI, Depends, HTTPException, status
# from fastapi.exceptions import RequestValidationError
# from fastapi.responses import JSONResponse
# from sqlalchemy.orm import Session

# from src.database import get_db, engine, Base
# from src.schemas.patient import PatientCreate, PatientRead
# from src.schemas.doctor import DoctorCreate, DoctorRead
# from src.schemas.appointment import AppointmentCreate, AppointmentRead
# from src.services.patient_service import (
#     create_patient,
#     get_patient_by_id,
#     delete_patient,
#     PatientDeletionError,
# )
# from src.services.doctor_service import (
#     create_doctor,
#     get_doctor_by_id,
#     deactivate_doctor,
#     activate_doctor,
#     delete_doctor,
#     DoctorDeletionError,
# )
# from src.services.appointment_service import (
#     create_appointment,
#     get_appointments_by_date,
#     AppointmentConflictError,
#     AppointmentValidationError,
# )


# @asynccontextmanager
# async def lifespan(app: FastAPI):
#     """Lifespan event handler for startup and shutdown."""
#     # Startup: Create database tables
#     Base.metadata.create_all(bind=engine)
#     yield
#     # Shutdown: Add cleanup code here if needed


# app = FastAPI(
#     title="Patient Encounter System",
#     description="Medical Encounter Management System API",
#     version="1.0.0",
#     lifespan=lifespan,
# )


# @app.exception_handler(RequestValidationError)
# async def validation_exception_handler(request, exc):
#     """Handle Pydantic validation errors with 400 status."""
#     return JSONResponse(status_code=400, content={"detail": exc.errors()})


# # Patient Endpoints
# @app.post("/patients", response_model=PatientRead, status_code=status.HTTP_201_CREATED)
# def create_patient_endpoint(payload: PatientCreate, db: Session = Depends(get_db)):
#     """Create a new patient record."""
#     return create_patient(db, payload)


# @app.get("/patients/{patient_id}", response_model=PatientRead)
# def get_patient_endpoint(patient_id: int, db: Session = Depends(get_db)):
#     """Retrieve a patient by ID."""
#     patient = get_patient_by_id(db, patient_id)
#     if not patient:
#         raise HTTPException(status_code=404, detail="Patient not found")
#     return patient


# @app.delete("/patients/{patient_id}", status_code=status.HTTP_204_NO_CONTENT)
# def delete_patient_endpoint(patient_id: int, db: Session = Depends(get_db)):
#     """Delete a patient if they have no appointments."""
#     try:
#         result = delete_patient(db, patient_id)
#         if not result:
#             raise HTTPException(status_code=404, detail="Patient not found")
#     except PatientDeletionError as exc:
#         raise HTTPException(status_code=400, detail=str(exc))

from contextlib import asynccontextmanager
from datetime import date
from fastapi import FastAPI, Depends, HTTPException, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from src.database import get_db, engine, Base
from src.schemas.patient import PatientCreate, PatientRead
from src.schemas.doctor import DoctorCreate, DoctorRead
from src.schemas.appointment import AppointmentCreate, AppointmentRead
from src.services.patient_service import (
    create_patient,
    get_patient_by_id,
    delete_patient,
    PatientDeletionError,
    DuplicateEmailError,  # Add this import
)
from src.services.doctor_service import (
    create_doctor,
    get_doctor_by_id,
    deactivate_doctor,
    activate_doctor,
    delete_doctor,
    DoctorDeletionError,
)
from src.services.appointment_service import (
    create_appointment,
    get_appointments_by_date,
    AppointmentConflictError,
    AppointmentValidationError,
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifespan event handler for startup and shutdown."""
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title="Patient Encounter System",
    description="Medical Encounter Management System API",
    version="1.0.0",
    lifespan=lifespan,
)


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request, exc):
    """Handle Pydantic validation errors with 400 status."""
    return JSONResponse(status_code=400, content={"detail": exc.errors()})


# Patient Endpoints
@app.post("/patients", response_model=PatientRead, status_code=status.HTTP_201_CREATED)
def create_patient_endpoint(payload: PatientCreate, db: Session = Depends(get_db)):
    """Create a new patient record."""
    try:
        return create_patient(db, payload)
    except DuplicateEmailError as exc:
        raise HTTPException(status_code=409, detail=str(exc))


@app.get("/patients/{patient_id}", response_model=PatientRead)
def get_patient_endpoint(patient_id: int, db: Session = Depends(get_db)):
    """Retrieve a patient by ID."""
    patient = get_patient_by_id(db, patient_id)
    if not patient:
        raise HTTPException(status_code=404, detail="Patient not found")
    return patient


@app.delete("/patients/{patient_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_patient_endpoint(patient_id: int, db: Session = Depends(get_db)):
    """Delete a patient if they have no appointments."""
    try:
        result = delete_patient(db, patient_id)
        if not result:
            raise HTTPException(status_code=404, detail="Patient not found")
    except PatientDeletionError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


# Doctor Endpoints
@app.post("/doctors", response_model=DoctorRead, status_code=status.HTTP_201_CREATED)
def create_doctor_endpoint(payload: DoctorCreate, db: Session = Depends(get_db)):
    """Create a new doctor record."""
    return create_doctor(db, payload)


@app.get("/doctors/{doctor_id}", response_model=DoctorRead)
def get_doctor_endpoint(doctor_id: int, db: Session = Depends(get_db)):
    """Retrieve a doctor by ID."""
    doctor = get_doctor_by_id(db, doctor_id)
    if not doctor:
        raise HTTPException(status_code=404, detail="Doctor not found")
    return doctor


@app.patch("/doctors/{doctor_id}/deactivate", response_model=DoctorRead)
def deactivate_doctor_endpoint(doctor_id: int, db: Session = Depends(get_db)):
    """Deactivate a doctor (preferred over deletion)."""
    doctor = deactivate_doctor(db, doctor_id)
    if not doctor:
        raise HTTPException(status_code=404, detail="Doctor not found")
    return doctor


@app.patch("/doctors/{doctor_id}/activate", response_model=DoctorRead)
def activate_doctor_endpoint(doctor_id: int, db: Session = Depends(get_db)):
    """Activate a doctor."""
    doctor = activate_doctor(db, doctor_id)
    if not doctor:
        raise HTTPException(status_code=404, detail="Doctor not found")
    return doctor


@app.delete("/doctors/{doctor_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_doctor_endpoint(doctor_id: int, db: Session = Depends(get_db)):
    """Delete a doctor if they have no appointments."""
    try:
        result = delete_doctor(db, doctor_id)
        if not result:
            raise HTTPException(status_code=404, detail="Doctor not found")
    except DoctorDeletionError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


# Appointment Endpoints
@app.post(
    "/appointments", response_model=AppointmentRead, status_code=status.HTTP_201_CREATED
)
def create_appointment_endpoint(
    payload: AppointmentCreate, db: Session = Depends(get_db)
):
    """Schedule a new appointment."""
    try:
        return create_appointment(db, payload)
    except AppointmentConflictError as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    except AppointmentValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.get("/appointments", response_model=list[AppointmentRead])
def list_appointments_endpoint(
    date: date,
    doctor_id: int | None = None,
    db: Session = Depends(get_db),
):
    """List appointments for a specific date."""
    return get_appointments_by_date(db, date, doctor_id)
