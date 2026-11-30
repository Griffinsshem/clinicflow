import re
from datetime import datetime, timezone

from sqlalchemy import Select, and_, func, or_, select

from app.extensions import db
from app.models.appointment import Appointment
from app.models.enums import AppointmentStatus
from app.models.patient import Patient
from app.utils.pagination import escape_like, paginate
from app.utils.scoping import current_clinic_id, get_scoped_or_404, scoped_query


# Kenyan numbers are written both ways: 0712 345 678 and +254 712 345 678.
COUNTRY_CODE = "254"
# A search needs this many digits before it is also tried as a phone
# number, so typing a short number doesn't match half the clinic.
MIN_PHONE_SEARCH_DIGITS = 3


def phone_search_variants(term: str) -> list[str]:
    """
    Digit strings to look for in phone numbers, for a search term that
    looks like (part of) a phone number. Empty for anything else.

    Spaces, dashes, brackets and "+" are ignored, and a leading 0 and the
    254 country code are treated as the same: "0712" also finds "+254712…"
    and "254712" also finds "0712…".
    """
    if not re.fullmatch(r"[\d\s()+.-]+", term):
        return []
    digits = re.sub(r"\D", "", term)
    if len(digits) < MIN_PHONE_SEARCH_DIGITS:
        return []

    variants = [digits]
    if digits.startswith("0"):
        variants.append(COUNTRY_CODE + digits[1:])
    elif digits.startswith(COUNTRY_CODE):
        variants.append("0" + digits[len(COUNTRY_CODE):])
    return variants


def _apply_search(stmt: Select, search: str | None) -> Select:
    if not search or not search.strip():
        return stmt

    term = search.strip()
    pattern = f"%{escape_like(term)}%"
    conditions = [
        Patient.full_name.ilike(pattern, escape="\\"),
        Patient.phone.ilike(pattern, escape="\\"),
        Patient.email.ilike(pattern, escape="\\"),
    ]

    # Phone numbers are stored as typed, so compare digits only.
    phone_digits = func.regexp_replace(Patient.phone, r"\D", "", "g")
    conditions += [
        phone_digits.like(f"%{variant}%") for variant in phone_search_variants(term)
    ]
    return stmt.where(or_(*conditions))


def list_patients(search: str | None, page: int, limit: int) -> tuple[list[Patient], dict]:
    stmt = _apply_search(scoped_query(Patient), search).order_by(Patient.full_name)
    return paginate(stmt, page, limit)


def visit_summary(patient_ids: list[int]) -> dict[int, dict]:
    """
    Each patient's most recent completed visit and next booked one.

    One grouped query for the whole page of patients, not one per patient,
    so the list stays a fixed two queries however many rows it shows.
    """
    if not patient_ids:
        return {}

    now = datetime.now(timezone.utc)
    active = [AppointmentStatus.SCHEDULED, AppointmentStatus.CONFIRMED]

    rows = db.session.execute(
        select(
            Appointment.patient_id,
            func.max(Appointment.scheduled_at).filter(
                Appointment.status == AppointmentStatus.COMPLETED
            ),
            func.min(Appointment.scheduled_at).filter(
                and_(Appointment.status.in_(active), Appointment.scheduled_at >= now)
            ),
        )
        .where(
            Appointment.clinic_id == current_clinic_id(),
            Appointment.patient_id.in_(patient_ids),
        )
        .group_by(Appointment.patient_id)
    ).all()

    return {
        patient_id: {
            "last_visit_at": last.isoformat() if last else None,
            "next_visit_at": upcoming.isoformat() if upcoming else None,
        }
        for patient_id, last, upcoming in rows
    }


def get_patient(patient_id: int) -> Patient:
    return get_scoped_or_404(Patient, patient_id, "Patient")


def create_patient(data: dict) -> Patient:
    patient = Patient(clinic_id=current_clinic_id(), **data)
    db.session.add(patient)
    db.session.commit()
    return patient


def update_patient(patient_id: int, changes: dict) -> Patient:
    patient = get_scoped_or_404(Patient, patient_id, "Patient")
    for field, value in changes.items():
        setattr(patient, field, value)
    db.session.commit()
    return patient


def delete_patient(patient_id: int) -> None:
    patient = get_scoped_or_404(Patient, patient_id, "Patient")
    db.session.delete(patient)
    db.session.commit()
