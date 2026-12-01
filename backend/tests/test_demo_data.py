"""
The demo clinic should read like a real one, whatever day or time it is
opened. Each rule is checked across a whole week, at three times of day,
in three time zones.
"""

from collections import Counter
from datetime import date, datetime, time, timedelta, timezone

import pytest

from app.extensions import db
from app.models.appointment import Appointment
from app.models.enums import AppointmentStatus, FollowUpStatus, Gender
from app.models.follow_up import FollowUp
from app.models.patient import Patient
from app.services import demo_service
from app.services.demo_service import (
    DEMO_METRICS,
    FIRST_NAME_GENDER,
    NOTES,
    create_demo_clinic,
)

ALL_NOTES = {note for notes in NOTES.values() for note in notes}
PAST_OUTCOMES = {
    AppointmentStatus.COMPLETED,
    AppointmentStatus.NO_SHOW,
    AppointmentStatus.CANCELLED,
}
BOOKED = {AppointmentStatus.SCHEDULED, AppointmentStatus.CONFIRMED}

# Monday 7 December 2026 through Sunday 13 December, at 07:00 (before
# opening), 12:15 (mid-morning visits done) and 20:00 (day over).
WEEK = [date(2026, 12, 7) + timedelta(days=n) for n in range(7)]
TIMES = [time(7, 0), time(12, 15), time(20, 0)]
OFFSETS = [180, 0, -300]  # Nairobi, UTC, New York (winter)


def _moments():
    for offset in OFFSETS:
        tz = timezone(timedelta(minutes=offset))
        for day in WEEK:
            for at in TIMES:
                yield pytest.param(
                    offset,
                    datetime.combine(day, at, tzinfo=tz),
                    id=f"{offset:+d}-{day:%a}-{at:%H%M}",
                )


def _local(dt: datetime, tz) -> datetime:
    return dt.astimezone(tz)


@pytest.fixture
def demo(app):
    """Build a demo for a given moment and return its rows, in local time."""

    def build(offset: int, now: datetime):
        tz = timezone(timedelta(minutes=offset))
        with app.app_context():
            clinic, _, _ = create_demo_clinic(offset, now=now)
            patients = Patient.query.filter_by(clinic_id=clinic.id).all()
            appointments = Appointment.query.filter_by(clinic_id=clinic.id).all()
            follow_ups = FollowUp.query.filter_by(clinic_id=clinic.id).all()
            db.session.expunge_all()
        for a in appointments:
            a.scheduled_at = _local(a.scheduled_at, tz)
        return patients, appointments, follow_ups, now.astimezone(tz)

    return build


@pytest.mark.parametrize("offset,now", list(_moments()))
def test_demo_reads_like_a_real_clinic(demo, offset, now):
    patients, appointments, follow_ups, now = demo(offset, now)
    today = now.date()
    by_id = {p.id: p for p in patients}

    # --- Patients ---
    assert len(patients) == demo_service.PATIENT_COUNT
    names = [p.full_name for p in patients]
    assert len(set(names)) == len(names), "full names repeat"

    def age(p):
        born = p.date_of_birth
        return today.year - born.year - ((today.month, today.day) < (born.month, born.day))

    adults = [p for p in patients if age(p) >= 18]
    children = [p for p in patients if age(p) < 18]
    assert len(children) == demo_service.CHILD_COUNT

    for p in patients:
        first, last = p.full_name.split(" ", 1)
        assert p.gender == FIRST_NAME_GENDER[first], f"{p.full_name} is {p.gender}"
        assert p.gender in (Gender.FEMALE, Gender.MALE)
        if p.email:
            assert p.email == f"{first}.{last}@example.com".lower()

    for child in children:
        assert child.email is None
        surname = child.full_name.split(" ", 1)[1]
        parents = [
            a for a in adults if a.phone == child.phone and a.full_name.endswith(surname)
        ]
        assert parents, f"{child.full_name} has no parent sharing surname and phone"
        assert 28 <= age(parents[0]) <= 44

    for p in patients:
        digits = "".join(c for c in p.phone if c.isdigit())
        local = digits[1:] if digits.startswith("0") else digits[3:]
        assert len(local) == 9 and (
            local.startswith("7") or local[:3] in {f"11{n}" for n in range(6)}
        ), f"not a Kenyan mobile number: {p.phone}"

    adult_phones = [a.phone for a in adults]
    assert len(set(adult_phones)) == len(adult_phones), "adults share a phone"
    assert any(a.phone.startswith("0") for a in adults) or any(
        a.phone.startswith("+254") for a in adults
    )
    assert any(a.email for a in adults) and any(a.email is None for a in adults)

    # --- Opening hours and bookings ---
    assert len({a.scheduled_at for a in appointments}) == len(appointments), (
        "two appointments in one slot"
    )
    per_patient_day = Counter((a.patient_id, a.scheduled_at.date()) for a in appointments)
    assert max(per_patient_day.values()) == 1, "a patient comes twice in a day"

    for a in appointments:
        day = a.scheduled_at.date()
        at = a.scheduled_at.time()
        assert at.minute in (0, 30) and at.second == 0
        if day == today:
            assert time(8) <= at <= time(16, 30)
        elif day.weekday() == 6:
            pytest.fail(f"appointment on a Sunday: {a.scheduled_at}")
        elif day.weekday() == 5:
            assert time(8) <= at <= time(11, 30), f"Saturday afternoon: {at}"
        else:
            assert time(8) <= at <= time(16, 30)

    todays = [a for a in appointments if a.scheduled_at.date() == today]
    assert len(todays) == demo_service.TODAY_VISITS

    # Statuses follow the clock.
    for a in appointments:
        if a.scheduled_at <= now:
            assert a.status in PAST_OUTCOMES, f"{a.scheduled_at} still {a.status}"
        else:
            assert a.status in BOOKED | {AppointmentStatus.CANCELLED}
    assert all(a.status in BOOKED | {AppointmentStatus.COMPLETED} for a in todays)

    # Everybody has been seen at least once (a cancelled or missed visit
    # doesn't count).
    seen = {
        a.patient_id
        for a in appointments
        if a.scheduled_at.date() < today and a.status == AppointmentStatus.COMPLETED
    }
    assert seen == set(by_id), "some patients have never been seen"

    # Children only come for check-ups.
    child_ids = {c.id for c in children}
    for a in appointments:
        if a.patient_id in child_ids:
            assert a.appointment_type.value == "check_up"

    # --- No-shows and cancellations ---
    no_shows = sorted(
        (a for a in appointments if a.status == AppointmentStatus.NO_SHOW),
        key=lambda a: a.scheduled_at,
        reverse=True,
    )
    assert len(no_shows) == 2
    recent, older = no_shows
    assert 1 <= (today - recent.scheduled_at.date()).days <= 3
    assert 4 <= (today - older.scheduled_at.date()).days <= 6
    for missed in no_shows:
        later = [
            a
            for a in appointments
            if a.patient_id == missed.patient_id and a.scheduled_at > missed.scheduled_at
        ]
        assert later == [], "a no-show patient was seen again before a call-back"

    call_backs = [f for f in follow_ups if f.appointment_id == recent.id]
    assert len(call_backs) == 1
    assert call_backs[0].follow_up_date == today
    assert call_backs[0].reason.startswith("Missed the ")
    assert not [f for f in follow_ups if f.appointment_id == older.id], (
        "the older no-show is left for the visitor to act on"
    )

    cancelled = [a for a in appointments if a.status == AppointmentStatus.CANCELLED]
    assert sum(a.scheduled_at.date() < today for a in cancelled) == 2
    assert sum(a.scheduled_at.date() > today for a in cancelled) == 2

    # --- Notes: reception notes only, always on misses and cancellations ---
    for a in appointments:
        if a.notes:
            assert a.notes in NOTES[a.status]
        if a.status in (AppointmentStatus.NO_SHOW, AppointmentStatus.CANCELLED):
            assert a.notes, f"{a.status} without a note"
    assert any(a.notes for a in appointments if a.status in BOOKED | {AppointmentStatus.COMPLETED})

    # --- Follow-ups ---
    appointment_by_id = {a.id: a for a in appointments}
    open_dates = Counter(
        (f.patient_id, f.follow_up_date)
        for f in follow_ups
        if f.status == FollowUpStatus.UPCOMING
    )
    assert max(open_dates.values()) == 1, "two open follow-ups for one patient on one day"

    for f in follow_ups:
        if f.appointment_id is None:
            continue
        source = appointment_by_id[f.appointment_id]
        assert source.patient_id == f.patient_id
        assert source.scheduled_at.date() < f.follow_up_date or (
            source.status == AppointmentStatus.NO_SHOW
        ), "follow-up due before the visit it came out of"

    completed = [f for f in follow_ups if f.status == FollowUpStatus.COMPLETED]
    assert len(completed) == demo_service.COMPLETED_FOLLOW_UPS
    for f in completed:
        done = f.completed_at.astimezone(now.tzinfo)
        assert done <= now
        assert done.date() >= f.follow_up_date


@pytest.mark.parametrize("offset", OFFSETS)
def test_dashboard_numbers_match_the_landing_page(client, offset):
    """
    The landing page preview (frontend/components/landing/ProductPreview.tsx)
    shows these numbers. They must be what a visitor then sees.
    """
    data = client.post(f"/api/v1/demo?tz_offset={offset}").get_json()["data"]
    headers = {"Authorization": f"Bearer {data['access_token']}"}

    metrics = client.get(f"/api/v1/dashboard?tz_offset={offset}", headers=headers).get_json()[
        "data"
    ]["metrics"]
    assert metrics == DEMO_METRICS

    groups = client.get(
        f"/api/v1/follow-ups?grouped=true&tz_offset={offset}", headers=headers
    ).get_json()["data"]
    assert (
        len(groups["overdue"]),
        len(groups["due_today"]),
        len(groups["upcoming"]),
        len(groups["booked"]),
        len(groups["completed"]),
    ) == (3, 2, 4, 1, 3)
    assert DEMO_METRICS == {
        "total_patients": 24,
        "appointments_today": 4,
        "upcoming_appointments": 32,
        "follow_ups_overdue": 3,
        "follow_ups_due_today": 2,
        "follow_ups_needing_attention": 5,
    }
