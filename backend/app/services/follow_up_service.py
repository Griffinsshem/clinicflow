from datetime import date, datetime, timezone

from flask import g

from sqlalchemy import ColumnElement, Select, and_, exists, func, not_, or_, select
from sqlalchemy.orm import selectinload

from app.extensions import db
from app.models.appointment import Appointment
from app.models.enums import AppointmentStatus, FollowUpStatus
from app.models.follow_up import FollowUp
from app.models.patient import Patient
from app.services import scheduling_rules as rules
from app.utils.errors import ApiError
from app.utils.pagination import paginate
from app.utils.scoping import current_clinic_id, get_scoped_or_404, scoped_query


# --- Booked follow-ups -------------------------------------------------------
#
# An open follow-up whose patient already has a visit booked is in hand:
# nobody needs to phone them. Such follow-ups are reported as "booked"
# (with the visit's time) instead of overdue or due today, and are left
# out of every "needs attention" count. The follow-up itself stays open
# until staff complete it; if the booked visit is cancelled or missed,
# the follow-up shows as overdue again on its own.
#
# A visit counts from the start of the clinic's today, so one later
# today, or one this morning that hasn't been marked yet, still counts.

ACTIVE_VISIT_STATUSES = (AppointmentStatus.SCHEDULED, AppointmentStatus.CONFIRMED)


def has_booked_visit(since: datetime) -> ColumnElement[bool]:
    """SQL condition: the follow-up's patient has a visit booked from `since`."""
    return exists().where(
        Appointment.clinic_id == FollowUp.clinic_id,
        Appointment.patient_id == FollowUp.patient_id,
        Appointment.status.in_(ACTIVE_VISIT_STATUSES),
        Appointment.scheduled_at >= since,
    )


def next_visits(patient_ids: list[int], since: datetime) -> dict[int, datetime]:
    """Each patient's earliest booked visit from `since`, in one query."""
    if not patient_ids:
        return {}
    rows = db.session.execute(
        select(Appointment.patient_id, func.min(Appointment.scheduled_at))
        .where(
            Appointment.clinic_id == current_clinic_id(),
            Appointment.patient_id.in_(set(patient_ids)),
            Appointment.status.in_(ACTIVE_VISIT_STATUSES),
            Appointment.scheduled_at >= since,
        )
        .group_by(Appointment.patient_id)
    ).all()
    return dict(rows)


def serialize(
    follow_ups: list[FollowUp], today: date, since: datetime, include_patient: bool = True
) -> list[dict]:
    """to_dict() for each follow-up, with booked_for filled in for open ones."""
    open_patient_ids = [f.patient_id for f in follow_ups if f.status == FollowUpStatus.UPCOMING]
    booked = next_visits(open_patient_ids, since)
    return [
        f.to_dict(today, include_patient=include_patient, booked_for=booked.get(f.patient_id))
        for f in follow_ups
    ]


def _base_query() -> Select:
    return scoped_query(FollowUp).options(
        selectinload(FollowUp.patient), selectinload(FollowUp.completed_by)
    )


def _apply_filters(stmt: Select, filters: dict, today: date, since: datetime) -> Select:
    if patient_id := filters.get("patient_id"):
        stmt = stmt.where(FollowUp.patient_id == patient_id)

    if status := filters.get("status"):
        stmt = stmt.where(FollowUp.status == status)

    if filters.get("overdue"):
        stmt = stmt.where(
            and_(
                FollowUp.status == FollowUpStatus.UPCOMING,
                FollowUp.follow_up_date < today,
                not_(has_booked_visit(since)),
            )
        )

    if date_from := filters.get("date_from"):
        stmt = stmt.where(FollowUp.follow_up_date >= date_from)

    if date_to := filters.get("date_to"):
        stmt = stmt.where(FollowUp.follow_up_date <= date_to)

    return stmt


def list_follow_ups(filters: dict, today: date, since: datetime, page: int, limit: int):
    stmt = _apply_filters(_base_query(), filters, today, since).order_by(
        FollowUp.follow_up_date
    )
    return paginate(stmt, page, limit)


def list_grouped(today: date, since: datetime) -> dict[str, list[dict]]:
    outstanding = db.session.scalars(
        _base_query()
        .where(FollowUp.status == FollowUpStatus.UPCOMING)
        .order_by(FollowUp.follow_up_date)
    ).all()

    completed = db.session.scalars(
        _base_query()
        .where(FollowUp.status == FollowUpStatus.COMPLETED)
        .order_by(FollowUp.completed_at.desc(), FollowUp.id.desc())
        .limit(20)
    ).all()

    groups: dict[str, list[dict]] = {
        "overdue": [],
        "due_today": [],
        "upcoming": [],
        "booked": [],
    }
    for item in serialize(list(outstanding), today, since):
        if item["booked_for"] is not None:
            groups["booked"].append(item)
        elif item["is_overdue"]:
            groups["overdue"].append(item)
        elif item["is_due_today"]:
            groups["due_today"].append(item)
        else:
            groups["upcoming"].append(item)

    groups["completed"] = serialize(list(completed), today, since)
    return groups


def get_follow_up(follow_up_id: int) -> FollowUp:
    return get_scoped_or_404(FollowUp, follow_up_id, "Follow-up")


def delete_follow_up(follow_up_id: int) -> None:
    """
    Remove a follow-up that was added by mistake.

    Only open follow-ups can be removed. A completed follow-up records
    that the patient was followed up, which is history, so it stays.
    """
    follow_up = get_scoped_or_404(FollowUp, follow_up_id, "Follow-up")
    if follow_up.status == FollowUpStatus.COMPLETED:
        message = "A completed follow-up is part of the patient's history and can't be removed."
        raise ApiError(message, 422, {"status": message})

    db.session.delete(follow_up)
    db.session.commit()


def create_follow_up(data: dict) -> FollowUp:
    get_scoped_or_404(Patient, data["patient_id"], "Patient")
    if data.get("appointment_id") is not None:
        appointment = get_scoped_or_404(Appointment, data["appointment_id"], "Appointment")
        if appointment.patient_id != data["patient_id"]:
            message = "That appointment belongs to a different patient."
            raise ApiError(message, 422, {"appointment_id": message})

    rules.check_follow_up_date(data["follow_up_date"])

    follow_up = FollowUp(clinic_id=current_clinic_id(), **data)
    db.session.add(follow_up)
    db.session.commit()
    return follow_up


def update_follow_up(follow_up_id: int, changes: dict) -> FollowUp:
    follow_up = get_scoped_or_404(FollowUp, follow_up_id, "Follow-up")

    # Status moves only through complete_follow_up(), which can also book
    # the next visit. A completed follow-up is history and is not reopened.
    new_status = changes.pop("status", None)
    if new_status is not None and new_status != follow_up.status:
        if follow_up.status == FollowUpStatus.COMPLETED:
            message = "A completed follow-up cannot be reopened. Create a new one instead."
        else:
            message = "Use Complete to finish a follow-up."
        raise ApiError(message, 422, {"status": message})

    new_date = changes.get("follow_up_date")
    if new_date is not None and new_date != follow_up.follow_up_date:
        if follow_up.status == FollowUpStatus.COMPLETED:
            message = "This follow-up is completed, so its date can no longer change."
            raise ApiError(message, 422, {"follow_up_date": message})
        rules.check_follow_up_date(new_date)

    for field, value in changes.items():
        setattr(follow_up, field, value)
    db.session.commit()
    return follow_up


def complete_follow_up(
    follow_up_id: int, next_appointment: dict | None
) -> tuple[FollowUp, Appointment | None]:
    follow_up = get_scoped_or_404(FollowUp, follow_up_id, "Follow-up")

    if follow_up.status == FollowUpStatus.COMPLETED:
        raise ApiError("This follow-up is already completed.", 409)

    booking_next = bool(next_appointment and next_appointment.get("scheduled_at"))

    # Validate the next visit before changing anything, so a rejected
    # booking leaves the follow-up exactly as it was.
    if booking_next:
        rules.check_booking_time(
            next_appointment["scheduled_at"], AppointmentStatus.SCHEDULED
        )
        rules.check_double_booking(
            follow_up.patient_id,
            next_appointment["scheduled_at"],
            AppointmentStatus.SCHEDULED,
        )

    follow_up.status = FollowUpStatus.COMPLETED
    follow_up.completed_at = datetime.now(timezone.utc)
    follow_up.completed_by_user_id = g.current_user.id

    appointment = None
    if booking_next:
        appointment = Appointment(
            clinic_id=current_clinic_id(),
            patient_id=follow_up.patient_id,
            scheduled_at=next_appointment["scheduled_at"],
            appointment_type=next_appointment["appointment_type"],
            notes=next_appointment.get("notes"),
        )
        db.session.add(appointment)

    db.session.commit()
    return follow_up, appointment


def list_for_patient(patient_id: int, today: date, since: datetime) -> list[dict]:
    get_scoped_or_404(Patient, patient_id, "Patient")
    stmt = (
        _base_query()
        .where(FollowUp.patient_id == patient_id)
        .order_by(FollowUp.follow_up_date.desc())
    )
    return serialize(list(db.session.scalars(stmt).all()), today, since, include_patient=False)
