"""
The demo clinic behind "Explore the demo".

Each visitor gets a fresh clinic, built here to read like a real small
clinic in Kenya, a month into using ClinicFlow:

- 24 patients. Adults' first names match their recorded gender and no
  full name repeats. Two children share a parent's surname and phone
  number (a child has no phone of their own) and have no email.
  About 60% of adults have an email, always at example.com, and a quarter
  of phone numbers are stored as reception would type them locally
  ("0712 345 678") rather than as +254, which patient search handles.
- Open Monday to Saturday (Saturday mornings only), closed Sundays, over
  the two weeks either side of today. Today is always open, so the
  dashboard is never empty, whatever day the demo is opened.
- One practitioner: one appointment per time slot, and a patient comes
  at most once a day. Every patient has at least one past visit.
- Statuses follow the clock: anything before now has an outcome
  (completed, no-show or cancelled), anything after is scheduled or
  confirmed (or cancelled in advance).
- Two recent no-shows. One already has a call-back follow-up, the other
  doesn't, so a visitor can try "Add call-back follow-up" and "Rebook".
- Notes are reception notes ("Reminder SMS sent", "Paid by M-Pesa"),
  never clinical: ClinicFlow stores only what scheduling needs.

The dashboard's headline numbers are fixed (see DEMO_METRICS); the
landing page preview shows the same ones. Who comes when, and with what,
is random.
"""

import random
import secrets
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta, timezone

from flask import current_app
from sqlalchemy import delete, select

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

# --- Names ----------------------------------------------------------------

FEMALE_FIRST_NAMES = [
    "Grace", "Faith", "Mercy", "Esther", "Naomi", "Lydia", "Amina",
    "Ruth", "Caroline", "Joyce", "Sharon", "Beatrice", "Purity", "Winnie",
]
MALE_FIRST_NAMES = [
    "Daniel", "Peter", "Joseph", "Samuel", "Brian", "Kevin", "Isaac",
    "David", "Moses", "Paul", "James", "Dennis", "Collins", "Victor",
]
SURNAMES = [
    "Otieno", "Kamau", "Mwangi", "Odhiambo", "Njoroge", "Kiprop", "Omondi",
    "Kariuki", "Mutua", "Wekesa", "Ochieng", "Kimani", "Ndungu", "Barasa",
    "Cheruiyot", "Wafula", "Maina", "Onyango",
]
FIRST_NAME_GENDER = {
    **{name: Gender.FEMALE for name in FEMALE_FIRST_NAMES},
    **{name: Gender.MALE for name in MALE_FIRST_NAMES},
}

# --- Shape of the clinic ----------------------------------------------------

ADULT_COUNT = 22
CHILD_COUNT = 2
PATIENT_COUNT = ADULT_COUNT + CHILD_COUNT
EMAIL_SHARE = 0.6
LOCAL_PHONE_FORMAT_SHARE = 0.25

DAYS_BACK = 14
DAYS_AHEAD = 14
TODAY_VISITS = 4
WEEKDAY_VISITS = 3
SATURDAY_VISITS = 2
# Slot start times, 30 minutes apart.
WEEKDAY_HOURS = (time(8, 0), time(16, 30))
SATURDAY_HOURS = (time(8, 0), time(11, 30))

PAST_CANCELLATIONS = 2
FUTURE_CANCELLATIONS = 2

# Patients with open follow-ups and nothing booked: the people staff need
# to phone. They get no future appointments, so their follow-ups show as
# overdue, due today or upcoming rather than "booked".
PATIENTS_TO_CALL = 6
# Days from today. Overdue: -9, -5, -2; due today: 0 (plus the call-back
# below); upcoming: 3, 8, 15, 21.
TO_CALL_FOLLOW_UP_OFFSETS = [-9, -5, -2, 0, 3, 8, 15, 21]
COMPLETED_FOLLOW_UPS = 3

# What the dashboard shows for every demo clinic. Fixed by construction:
# the next 14 days always hold 10 weekdays, 2 Saturdays and 2 Sundays.
DEMO_METRICS = {
    "total_patients": PATIENT_COUNT,  # 24
    "appointments_today": TODAY_VISITS,  # 4
    "upcoming_appointments": 10 * WEEKDAY_VISITS
    + 2 * SATURDAY_VISITS
    - FUTURE_CANCELLATIONS,  # 32
    "follow_ups_overdue": 3,
    "follow_ups_due_today": 2,
    "follow_ups_needing_attention": 5,
}

# --- Text ------------------------------------------------------------------

FOLLOW_UP_REASONS = [
    "Review blood pressure readings",
    "Check on medication side effects",
    "Follow up on lab results",
    "Post-treatment review",
    "Repeat prescription review",
    "Check wound healing",
]
NOTES = {
    AppointmentStatus.COMPLETED: [
        "Paid by M-Pesa",
        "Brought previous lab results",
        "Next visit booked at reception",
        "Came with a referral letter",
        "Insurance card verified",
    ],
    AppointmentStatus.NO_SHOW: [
        "Did not answer the reminder call",
        "Reminder SMS sent the day before; no reply",
    ],
    AppointmentStatus.CANCELLED: [
        "Cancelled by patient: travelling",
        "Cancelled by patient: feeling better",
        "Patient asked to move to next month",
    ],
    AppointmentStatus.SCHEDULED: [
        "Reminder SMS to go out the day before",
        "Prefers a morning appointment",
        "Will bring a referral letter",
    ],
    AppointmentStatus.CONFIRMED: [
        "Confirmed by phone",
        "Reminder SMS sent",
        "Confirmed; will come with a family member",
    ],
}
NOTE_SHARE = 0.4


@dataclass
class _Slot:
    starts_at: datetime
    patient: Patient | None = None
    status: AppointmentStatus | None = None
    appointment_type: AppointmentType | None = None
    note: str | None = None
    appointment: Appointment | None = field(default=None, repr=False)

    @property
    def day(self) -> date:
        return self.starts_at.date()


# --- Entry point ------------------------------------------------------------


def create_demo_clinic(
    timezone_offset_minutes: int = 0, now: datetime | None = None
) -> tuple[Clinic, User, str]:
    """
    Create and commit a demo clinic. `now` is for tests; it defaults to
    the current time in the visitor's time zone.
    """
    tz = timezone(timedelta(minutes=timezone_offset_minutes))
    now = (now or datetime.now(timezone.utc)).astimezone(tz)
    today = now.date()

    clinic = Clinic(name="Meridian Family Clinic", is_demo=True)
    db.session.add(clinic)
    db.session.flush()  # assigns clinic.id without committing

    password = secrets.token_urlsafe(16)
    user = User(
        clinic_id=clinic.id,
        full_name="Ada Mwangi",
        email=f"demo-{secrets.token_hex(4)}@{DEMO_EMAIL_DOMAIN}",
        role=UserRole.ADMIN,
    )
    user.set_password(password)
    db.session.add(user)

    adults, children = _seed_patients(clinic.id, today)
    db.session.flush()

    to_call = random.sample(adults, PATIENTS_TO_CALL)
    slots, no_shows = _plan_appointments(adults, children, to_call, today, now, tz)
    for slot in slots:
        slot.appointment = Appointment(
            clinic_id=clinic.id,
            patient_id=slot.patient.id,
            scheduled_at=slot.starts_at,
            appointment_type=slot.appointment_type,
            status=slot.status,
            notes=slot.note,
        )
        db.session.add(slot.appointment)
    db.session.flush()

    _seed_follow_ups(
        clinic.id, adults + children, to_call, slots, no_shows, today, now, user.id
    )

    db.session.commit()
    return clinic, user, password


# --- Clean-up ---------------------------------------------------------------
#
# A demo clinic can be opened only with the sign-in token handed out when
# it was created: its password is random and never shown, and tokens
# aren't refreshed. Once that token has expired, nobody can ever open the
# clinic again, so it is deleted, with everything in it (every table
# cascades from clinics). An hour's margin on top of the token lifetime
# covers clock differences between servers.

DEMO_CLEANUP_MARGIN = timedelta(hours=1)
# How many expired clinics each new demo deletes on its way. Keeps the
# demo request quick even with a backlog; `flask demo-cleanup` clears a
# backlog in one go.
CLEANUP_BATCH_ON_CREATE = 50


def demo_retention() -> timedelta:
    """How long a demo clinic is kept: its sign-in lifetime plus a margin."""
    return current_app.config["JWT_ACCESS_TOKEN_EXPIRES"] + DEMO_CLEANUP_MARGIN


def expired_demo_clinic_ids(now: datetime | None = None, limit: int | None = None) -> list[int]:
    cutoff = (now or datetime.now(timezone.utc)) - demo_retention()
    stmt = (
        select(Clinic.id)
        .where(Clinic.is_demo.is_(True), Clinic.created_at < cutoff)
        .order_by(Clinic.created_at)
    )
    if limit is not None:
        stmt = stmt.limit(limit)
    return list(db.session.scalars(stmt))


def delete_expired_demo_clinics(
    now: datetime | None = None, limit: int | None = None
) -> int:
    """
    Delete demo clinics nobody can open any more, oldest first, and
    commit. Returns how many were deleted. Only clinics marked is_demo
    are ever considered.
    """
    ids = expired_demo_clinic_ids(now, limit)
    if not ids:
        return 0
    # The is_demo condition is repeated in the DELETE itself, so this can
    # never remove a real clinic, whatever the id list holds.
    result = db.session.execute(
        delete(Clinic).where(Clinic.id.in_(ids), Clinic.is_demo.is_(True))
    )
    db.session.commit()
    return result.rowcount


# --- Patients ---------------------------------------------------------------


def _phone(local: bool) -> str:
    # Mostly 07… numbers; some in the newer 011… range.
    if random.random() < 0.8:
        digits = f"7{random.randint(10_000_000, 99_999_999)}"
    else:
        digits = f"11{random.randint(0, 5)}{random.randint(100_000, 999_999)}"
    if local:
        return f"0{digits[:3]} {digits[3:6]} {digits[6:]}"
    return f"+254{digits}"


def _birth_date(today: date, min_age: int, max_age: int) -> date:
    age_days = random.randint(min_age * 365 + 30, max_age * 365)
    return today - timedelta(days=age_days)


def _seed_patients(clinic_id: int, today: date) -> tuple[list[Patient], list[Patient]]:
    female = random.sample(FEMALE_FIRST_NAMES, len(FEMALE_FIRST_NAMES))
    male = random.sample(MALE_FIRST_NAMES, len(MALE_FIRST_NAMES))
    surnames = random.sample(SURNAMES, len(SURNAMES))
    used_names: set[str] = set()

    def take_name(pool: list[str], surname: str) -> str:
        while True:
            name = f"{pool.pop()} {surname}"
            if name not in used_names:
                used_names.add(name)
                return name

    adults = []
    for index in range(ADULT_COUNT):
        pool = female if index % 2 == 0 else male
        surname = surnames[index % len(surnames)]
        full_name = take_name(pool, surname)
        first, last = full_name.split(" ", 1)
        adults.append(
            Patient(
                clinic_id=clinic_id,
                full_name=full_name,
                gender=FIRST_NAME_GENDER[first],
                date_of_birth=_birth_date(today, 19, 78),
                phone=_phone(local=random.random() < LOCAL_PHONE_FORMAT_SHARE),
                email=(
                    f"{first}.{last}@example.com".lower()
                    if random.random() < EMAIL_SHARE
                    else None
                ),
            )
        )

    # Children take a parent's surname and phone. Parents are 28–44, so
    # the ages make sense together; adults' ages are otherwise random, so
    # the two chosen are given an age in that range.
    parents = random.sample(adults, CHILD_COUNT)
    for parent in parents:
        if not 28 <= _age(parent.date_of_birth, today) <= 44:
            parent.date_of_birth = _birth_date(today, 28, 43)
    children = []
    for parent in parents:
        surname = parent.full_name.split(" ", 1)[1]
        pool = random.choice([female, male])
        full_name = take_name(pool, surname)
        children.append(
            Patient(
                clinic_id=clinic_id,
                full_name=full_name,
                gender=FIRST_NAME_GENDER[full_name.split(" ", 1)[0]],
                date_of_birth=_birth_date(today, 3, 12),
                phone=parent.phone,
                email=None,
            )
        )

    db.session.add_all(adults + children)
    return adults, children


def _age(born: date, today: date) -> int:
    return today.year - born.year - ((today.month, today.day) < (born.month, born.day))


# --- Appointments -----------------------------------------------------------


def _slot_times(day: date, count: int, saturday: bool, tz: timezone) -> list[datetime]:
    start, end = SATURDAY_HOURS if saturday else WEEKDAY_HOURS
    options = []
    cursor = datetime.combine(day, start, tzinfo=tz)
    last = datetime.combine(day, end, tzinfo=tz)
    while cursor <= last:
        options.append(cursor)
        cursor += timedelta(minutes=30)
    return sorted(random.sample(options, count))


def _empty_slots(today: date, tz: timezone) -> list[_Slot]:
    slots = []
    for offset in range(-DAYS_BACK, DAYS_AHEAD + 1):
        day = today + timedelta(days=offset)
        if offset == 0:
            count, saturday = TODAY_VISITS, False  # always open
        elif day.weekday() == 6:
            continue  # closed on Sundays
        elif day.weekday() == 5:
            count, saturday = SATURDAY_VISITS, True
        else:
            count, saturday = WEEKDAY_VISITS, False
        slots += [_Slot(at) for at in _slot_times(day, count, saturday, tz)]
    return slots


def _plan_appointments(
    adults: list[Patient],
    children: list[Patient],
    to_call: list[Patient],
    today: date,
    now: datetime,
    tz: timezone,
) -> tuple[list[_Slot], list[_Slot]]:
    """
    Decide who comes when, and how it went. Returns all slots and the two
    no-show slots (most recent first).
    """
    slots = _empty_slots(today, tz)
    past = [s for s in slots if s.day < today]
    todays = [s for s in slots if s.day == today]
    future = [s for s in slots if s.day > today]
    bookable = [p for p in adults if p not in to_call]
    visits_by_day: dict[date, set[int]] = {}
    # A no-show patient isn't seen again before their call-back.
    no_visits_after: dict[int, date] = {}

    def free(slot: _Slot, patient: Patient) -> bool:
        if id(patient) in visits_by_day.get(slot.day, set()):
            return False
        cutoff = no_visits_after.get(id(patient))
        return cutoff is None or slot.day < cutoff

    def assign(slot: _Slot, patient: Patient, status: AppointmentStatus) -> None:
        slot.patient = patient
        slot.status = status
        visits_by_day.setdefault(slot.day, set()).add(id(patient))

    def pick(candidates: list[_Slot], patient: Patient) -> _Slot:
        open_slots = [s for s in candidates if s.patient is None and free(s, patient)]
        return random.choice(open_slots)

    # Everyone waiting for a call had a visit 10–14 days ago, which their
    # follow-ups come out of.
    early = [s for s in past if (today - s.day).days >= 10]
    for patient in to_call:
        assign(pick(early, patient), patient, AppointmentStatus.COMPLETED)

    # Two no-shows by patients waiting for a call: one in the last three
    # days (it gets a call-back follow-up), one 4–6 days ago (left for
    # the visitor to act on).
    recent_no_show = pick([s for s in past if (today - s.day).days <= 3], to_call[0])
    assign(recent_no_show, to_call[0], AppointmentStatus.NO_SHOW)
    no_visits_after[id(to_call[0])] = recent_no_show.day
    older_no_show = pick([s for s in past if 4 <= (today - s.day).days <= 6], to_call[1])
    assign(older_no_show, to_call[1], AppointmentStatus.NO_SHOW)
    no_visits_after[id(to_call[1])] = older_no_show.day

    # Every other patient has been in at least once.
    for patient in bookable + children:
        assign(pick(past, patient), patient, AppointmentStatus.COMPLETED)

    # The rest of the past: anyone (children only for check-ups once).
    for slot in past:
        if slot.patient is None:
            patient = random.choice([p for p in adults if free(slot, p)])
            assign(slot, patient, AppointmentStatus.COMPLETED)

    # Today and the future: patients not waiting for a call. A child comes
    # at most once more.
    child_bookings: set[int] = set()
    for slot in todays + future:
        candidates = [p for p in bookable if free(slot, p)] + [
            c for c in children if free(slot, c) and id(c) not in child_bookings
        ]
        patient = random.choice(candidates)
        if patient in children:
            child_bookings.add(id(patient))
        assign(slot, patient, _status_for(slot, now))

    # Some visits were cancelled: in the past, and ahead (never today, so
    # the dashboard's "Today" count stays put). A past cancellation never
    # takes away a patient's only completed visit: everyone has been seen.
    for _ in range(PAST_CANCELLATIONS):
        completed_count: dict[int, int] = {}
        for s in past:
            if s.status == AppointmentStatus.COMPLETED:
                completed_count[id(s.patient)] = completed_count.get(id(s.patient), 0) + 1
        cancellable = [
            s
            for s in past
            if s.status == AppointmentStatus.COMPLETED
            and s.patient not in to_call
            and completed_count[id(s.patient)] > 1
        ]
        random.choice(cancellable).status = AppointmentStatus.CANCELLED
    for slot in random.sample(future, FUTURE_CANCELLATIONS):
        slot.status = AppointmentStatus.CANCELLED

    _set_types_and_notes(slots, children)
    return slots, [recent_no_show, older_no_show]


def _status_for(slot: _Slot, now: datetime) -> AppointmentStatus:
    """Earlier today: seen. Later: booked, more often confirmed when close."""
    if slot.starts_at <= now:
        return AppointmentStatus.COMPLETED
    days_away = (slot.day - now.date()).days
    confirmed_chance = 0.7 if days_away <= 2 else 0.25
    return (
        AppointmentStatus.CONFIRMED
        if random.random() < confirmed_chance
        else AppointmentStatus.SCHEDULED
    )


def _set_types_and_notes(slots: list[_Slot], children: list[Patient]) -> None:
    seen: set[int] = set()
    for slot in sorted(slots, key=lambda s: s.starts_at):
        key = id(slot.patient)
        if slot.patient in children:
            slot.appointment_type = AppointmentType.CHECK_UP
        elif key not in seen:
            slot.appointment_type = random.choices(
                [AppointmentType.CONSULTATION, AppointmentType.CHECK_UP],
                weights=[3, 1],
            )[0]
        else:
            # Returning patients mostly come back for a follow-up visit.
            slot.appointment_type = random.choices(
                [
                    AppointmentType.FOLLOW_UP,
                    AppointmentType.CHECK_UP,
                    AppointmentType.CONSULTATION,
                    AppointmentType.OTHER,
                ],
                weights=[5, 2, 2, 1],
            )[0]
        seen.add(key)

        always = slot.status in (AppointmentStatus.NO_SHOW, AppointmentStatus.CANCELLED)
        if always or random.random() < NOTE_SHARE:
            slot.note = random.choice(NOTES[slot.status])


# --- Follow-ups -------------------------------------------------------------


def _seed_follow_ups(
    clinic_id: int,
    patients: list[Patient],
    to_call: list[Patient],
    slots: list[_Slot],
    no_shows: list[_Slot],
    today: date,
    now: datetime,
    user_id: int,
) -> None:
    def visits_before(patient: Patient, due: date) -> list[_Slot]:
        return [
            s
            for s in slots
            if s.patient is patient
            and s.status == AppointmentStatus.COMPLETED
            and s.day < due
        ]

    def add(patient, due, reason, source=None, **extra):
        db.session.add(
            FollowUp(
                clinic_id=clinic_id,
                patient_id=patient.id,
                appointment_id=source.appointment.id if source else None,
                follow_up_date=due,
                reason=reason,
                **extra,
            )
        )

    # People to call: spread over the six patients, one follow-up per
    # patient per date, each linked to the visit it came out of.
    taken: set[tuple[int, date]] = set()
    rotation = to_call[2:] + to_call  # the no-show patients come last
    for index, offset in enumerate(TO_CALL_FOLLOW_UP_OFFSETS):
        due = today + timedelta(days=offset)
        patient = rotation[index % len(rotation)]
        while (id(patient), due) in taken:
            index += 1
            patient = rotation[index % len(rotation)]
        taken.add((id(patient), due))
        earlier = visits_before(patient, due)
        add(
            patient,
            due,
            random.choice(FOLLOW_UP_REASONS),
            source=max(earlier, key=lambda s: s.starts_at) if earlier else None,
            status=FollowUpStatus.UPCOMING,
        )

    # The recent no-show already has a call-back, due today. The older
    # one is left for the visitor ("Add call-back follow-up", "Rebook").
    missed = no_shows[0]
    when = missed.starts_at
    add(
        missed.patient,
        today,
        f"Missed the {when:%b} {when.day} {when.hour % 12 or 12}:{when:%M %p} "
        "visit: call to rebook",
        source=missed,
        status=FollowUpStatus.UPCOMING,
    )

    # One follow-up whose patient already has a visit booked: due two
    # days ago, but in hand, so it shows as "booked".
    booked = [
        s.patient
        for s in slots
        if s.day > today
        and s.status in (AppointmentStatus.SCHEDULED, AppointmentStatus.CONFIRMED)
        and s.patient not in to_call
    ]
    patient = random.choice(booked)
    due = today - timedelta(days=2)
    earlier = visits_before(patient, due)
    add(
        patient,
        due,
        random.choice(FOLLOW_UP_REASONS),
        source=max(earlier, key=lambda s: s.starts_at) if earlier else None,
        status=FollowUpStatus.UPCOMING,
    )

    # Recently completed: done on the due date or a day or two after,
    # during opening hours, by the demo user.
    candidates = [
        s
        for s in slots
        if s.status == AppointmentStatus.COMPLETED and (today - s.day).days >= 10
    ]
    for source in random.sample(candidates, COMPLETED_FOLLOW_UPS):
        due = source.day + timedelta(days=random.randint(3, 6))
        completed_at = datetime.combine(
            due + timedelta(days=random.randint(0, 2)),
            time(random.randint(9, 16), random.choice((0, 15, 30, 45))),
            tzinfo=now.tzinfo,
        )
        add(
            source.patient,
            due,
            random.choice(FOLLOW_UP_REASONS),
            source=source,
            status=FollowUpStatus.COMPLETED,
            completed_at=min(completed_at, now),
            completed_by_user_id=user_id,
        )
