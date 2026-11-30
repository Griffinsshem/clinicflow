import random
import secrets
from datetime import date, datetime, time, timedelta, timezone

from app.extensions import db
from app.models.appointment import Appointment
from app.models.clinic import Clinic
from app.models.enums import (
    AppointmentStatus,
    AppointmentType,
    FollowUpStatus,
    Gender,
    UserRole,
)
from app.models.follow_up import FollowUp
from app.models.patient import Patient
from app.models.user import DEMO_EMAIL_DOMAIN, User

_FIRST_NAMES = [
    "Grace", "Daniel", "Amina", "Peter", "Faith", "Joseph", "Mercy",
    "Samuel", "Esther", "Brian", "Naomi", "Kevin", "Lydia", "Isaac",
]
_LAST_NAMES = [
    "Wanjiru", "Otieno", "Kamau", "Achieng", "Mwangi", "Odhiambo",
    "Njoroge", "Akinyi", "Kiprop", "Wambui", "Omondi", "Chepkoech",
]
_REASONS = [
    "Review blood pressure readings",
    "Check on medication side effects",
    "Follow up on lab results",
    "Post-treatment review",
    "Repeat prescription review",
    "Check wound healing",
]

PATIENT_COUNT = 14
DAY_RANGE = range(-6, 9)
FOLLOW_UP_OFFSETS = [-9, -5, -2, 0, 0, 3, 8, 15, 21]

# Patients with open follow-ups and nothing booked: the people staff need
# to phone. They get no future appointments, so their follow-ups show as
# overdue, due today or upcoming rather than "booked".
PATIENTS_TO_CALL = 5


def _full_name() -> str:
    return f"{random.choice(_FIRST_NAMES)} {random.choice(_LAST_NAMES)}"


def create_demo_clinic(timezone_offset_minutes: int = 0) -> tuple[Clinic, User, str]:
    tz = timezone(timedelta(minutes=timezone_offset_minutes))
    today = datetime.now(tz).date()

    clinic = Clinic(name="Meridian Family Clinic")
    db.session.add(clinic)
    db.session.flush()  # assigns clinic.id without committing

    suffix = secrets.token_hex(4)
    password = secrets.token_urlsafe(16)

    user = User(
        clinic_id=clinic.id,
        full_name="Ada Mwangi",
        email=f"demo-{suffix}@{DEMO_EMAIL_DOMAIN}",
        role=UserRole.ADMIN,
    )
    user.set_password(password)
    db.session.add(user)

    patients = _seed_patients(clinic.id)
    db.session.flush()

    to_call = random.sample(patients, PATIENTS_TO_CALL)
    appointments = _seed_appointments(
        clinic.id, patients, today, tz, not_booked={p.id for p in to_call}
    )
    db.session.flush()

    _seed_follow_ups(clinic.id, patients, to_call, appointments, today, tz, user.id)

    db.session.commit()
    return clinic, user, password


def _seed_patients(clinic_id: int) -> list[Patient]:
    patients = []
    for _ in range(PATIENT_COUNT):
        patient = Patient(
            clinic_id=clinic_id,
            full_name=_full_name(),
            date_of_birth=date(
                random.randint(1955, 2015), random.randint(1, 12), random.randint(1, 28)
            ),
            gender=random.choice(list(Gender)),
            phone=f"+2547{random.randint(10_000_000, 99_999_999)}",
        )
        db.session.add(patient)
        patients.append(patient)
    return patients


def _seed_appointments(
    clinic_id: int,
    patients: list[Patient],
    today: date,
    tz: timezone,
    not_booked: set[int],
) -> list[Appointment]:
    appointments = []
    bookable = [p for p in patients if p.id not in not_booked]

    for offset in DAY_RANGE:
        day = today + timedelta(days=offset)
        for _ in range(random.randint(0, 3)):
            slot = datetime.combine(
                day,
                time(random.randint(8, 16), random.choice([0, 30])),
                tzinfo=tz,
            )
            if offset < 0:
                status = random.choices(
                    [
                        AppointmentStatus.COMPLETED,
                        AppointmentStatus.NO_SHOW,
                        AppointmentStatus.CANCELLED,
                    ],
                    weights=[8, 1, 1],
                )[0]
            else:
                status = random.choice(
                    [
                        AppointmentStatus.SCHEDULED,
                        AppointmentStatus.SCHEDULED,
                        AppointmentStatus.CONFIRMED,
                    ]
                )

            # Past visits can be anyone's; future ones skip the patients
            # who are waiting for a call.
            pool = patients if offset < 0 else bookable
            appointment = Appointment(
                clinic_id=clinic_id,
                patient_id=random.choice(pool).id,
                scheduled_at=slot,
                appointment_type=random.choice(list(AppointmentType)),
                status=status,
            )
            db.session.add(appointment)
            appointments.append(appointment)

    return appointments


def _seed_follow_ups(
    clinic_id: int,
    patients: list[Patient],
    to_call: list[Patient],
    appointments: list[Appointment],
    today: date,
    tz: timezone,
    user_id: int,
) -> None:
    completed_appointments = [
        a for a in appointments if a.status == AppointmentStatus.COMPLETED
    ]

    for offset in FOLLOW_UP_OFFSETS:
        due = today + timedelta(days=offset)
        patient = random.choice(to_call)
        # Link to one of this patient's completed visits from before the
        # due date, when there is one: a follow-up comes after its visit.
        earlier_visits = [
            a
            for a in completed_appointments
            if a.patient_id == patient.id and a.scheduled_at.date() < due
        ]
        source = (
            random.choice(earlier_visits)
            if earlier_visits and random.random() < 0.7
            else None
        )
        db.session.add(
            FollowUp(
                clinic_id=clinic_id,
                patient_id=patient.id,
                appointment_id=source.id if source else None,
                follow_up_date=due,
                reason=random.choice(_REASONS),
                status=FollowUpStatus.UPCOMING,
            )
        )

    # One follow-up whose patient already has a visit booked, so the demo
    # shows the "booked" state: due two days ago, but in hand.
    booked_patients = sorted(
        {
            a.patient_id
            for a in appointments
            if a.status in (AppointmentStatus.SCHEDULED, AppointmentStatus.CONFIRMED)
        }
    )
    if booked_patients:
        db.session.add(
            FollowUp(
                clinic_id=clinic_id,
                patient_id=random.choice(booked_patients),
                follow_up_date=today - timedelta(days=2),
                reason=random.choice(_REASONS),
                status=FollowUpStatus.UPCOMING,
            )
        )
    for _ in range(2):
        due = today - timedelta(days=random.randint(10, 20))
        # Completed on the due date or a day or two after, during
        # clinic hours, by the demo user.
        completed_at = datetime.combine(
            due + timedelta(days=random.randint(0, 2)),
            time(random.randint(9, 16), random.choice((0, 15, 30, 45))),
            tzinfo=tz,
        )
        db.session.add(
            FollowUp(
                clinic_id=clinic_id,
                patient_id=random.choice(patients).id,
                follow_up_date=due,
                reason=random.choice(_REASONS),
                status=FollowUpStatus.COMPLETED,
                completed_at=completed_at,
                completed_by_user_id=user_id,
            )
        )
