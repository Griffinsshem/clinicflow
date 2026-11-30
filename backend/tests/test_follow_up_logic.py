"""
Follow-up and appointment logic from the second demo review.

- A completed follow-up records when, and by whom, it was completed.
- An open follow-up whose patient already has a visit booked is "booked",
  not overdue or due today, and is left out of "needs attention".
- A no-show stays on record; seeing the patient again is a new booking.
  (Covered in test_scheduling_rules.py and test_appointments.py.)
- Patient search finds phone numbers written as 07… or +254 7….
"""

from datetime import date, datetime, timedelta, timezone

import pytest
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.models.enums import FollowUpStatus
from app.models.follow_up import FollowUp
from app.services.patient_service import phone_search_variants

EAT = timezone(timedelta(hours=3))
OFFSET = "tz_offset=180"


def _at(**delta) -> str:
    return (datetime.now(EAT) + timedelta(**delta)).replace(
        second=0, microsecond=0
    ).isoformat()


def _day(days: int) -> str:
    return (date.today() + timedelta(days=days)).isoformat()


def _grouped(client, session) -> dict:
    return client.get(
        f"/api/v1/follow-ups?grouped=true&{OFFSET}", headers=session["headers"]
    ).get_json()["data"]


def _complete(client, session, follow_up_id, **body):
    return client.post(
        f"/api/v1/follow-ups/{follow_up_id}/complete",
        headers=session["headers"],
        json=body,
    )


# --- When and by whom a follow-up was completed ----------------------------


class TestCompletionRecord:
    def test_completing_records_time_and_staff_member(
        self, client, register_clinic, make_patient, make_follow_up
    ):
        session = register_clinic()
        patient = make_patient(session)
        follow_up = make_follow_up(session, patient["id"], _day(0))
        assert follow_up["completed_at"] is None
        assert follow_up["completed_by"] is None

        before = datetime.now(timezone.utc)
        response = _complete(client, session, follow_up["id"])
        after = datetime.now(timezone.utc)

        assert response.status_code == 200, response.get_json()
        done = response.get_json()["data"]["follow_up"]
        completed_at = datetime.fromisoformat(done["completed_at"])
        assert before - timedelta(seconds=1) <= completed_at <= after + timedelta(seconds=1)
        assert done["completed_by"] == {"id": session["user_id"], "full_name": "Test Admin"}

    def test_recently_completed_is_ordered_by_completion_not_due_date(
        self, client, register_clinic, make_patient, make_follow_up
    ):
        session = register_clinic()
        patient = make_patient(session)
        due_later = make_follow_up(session, patient["id"], _day(5), reason="Due later")
        due_sooner = make_follow_up(session, patient["id"], _day(1), reason="Due sooner")

        # Completed in this order: the one due later first.
        _complete(client, session, due_later["id"])
        _complete(client, session, due_sooner["id"])

        completed = _grouped(client, session)["completed"]
        assert [f["reason"] for f in completed] == ["Due sooner", "Due later"]

    def test_database_refuses_completed_without_completion_time(
        self, app, register_clinic, make_patient
    ):
        session = register_clinic()
        patient = make_patient(session)

        with app.app_context():
            db.session.add(
                FollowUp(
                    clinic_id=session["clinic_id"],
                    patient_id=patient["id"],
                    follow_up_date=date.today(),
                    reason="Bypassing the service",
                    status=FollowUpStatus.COMPLETED,
                )
            )
            with pytest.raises(IntegrityError):
                db.session.commit()
            db.session.rollback()
            db.session.remove()


# --- Follow-ups whose patient is already booked ------------------------------


class TestBookedFollowUps:
    @pytest.fixture
    def overdue(self, register_clinic, make_patient, make_follow_up):
        session = register_clinic()
        patient = make_patient(session, full_name="Waiting Patient")
        follow_up = make_follow_up(session, patient["id"], _day(-3))
        return session, patient, follow_up

    def test_overdue_without_a_booking_stays_overdue(self, client, overdue):
        session, _, follow_up = overdue

        groups = _grouped(client, session)

        assert [f["id"] for f in groups["overdue"]] == [follow_up["id"]]
        assert groups["booked"] == []

    def test_a_booked_visit_moves_it_out_of_overdue(
        self, client, overdue, make_appointment
    ):
        session, patient, follow_up = overdue
        visit = make_appointment(session, patient["id"], _at(days=4))

        groups = _grouped(client, session)

        assert groups["overdue"] == []
        [booked] = groups["booked"]
        assert booked["id"] == follow_up["id"]
        assert booked["is_overdue"] is False
        assert booked["is_due_today"] is False
        assert datetime.fromisoformat(booked["booked_for"]) == datetime.fromisoformat(
            visit["scheduled_at"]
        )

    def test_due_today_with_a_booking_is_not_due_today(
        self, client, register_clinic, make_patient, make_follow_up, make_appointment
    ):
        session = register_clinic()
        patient = make_patient(session)
        make_follow_up(session, patient["id"], _day(0))
        make_appointment(session, patient["id"], _at(days=2))

        groups = _grouped(client, session)

        assert groups["due_today"] == []
        assert len(groups["booked"]) == 1

    def test_dashboard_needs_attention_leaves_out_booked(
        self, client, overdue, make_appointment
    ):
        session, patient, _ = overdue

        def attention():
            data = client.get(
                f"/api/v1/dashboard?{OFFSET}", headers=session["headers"]
            ).get_json()["data"]
            return data["metrics"]["follow_ups_needing_attention"], data[
                "attention_follow_ups"
            ]

        assert attention()[0] == 1
        make_appointment(session, patient["id"], _at(days=4))
        count, items = attention()
        assert count == 0
        assert items == []

    def test_overdue_filter_leaves_out_booked(self, client, overdue, make_appointment):
        session, patient, _ = overdue
        make_appointment(session, patient["id"], _at(days=4))

        listed = client.get(
            f"/api/v1/follow-ups?overdue=true&{OFFSET}", headers=session["headers"]
        ).get_json()["data"]

        assert listed == []

    def test_cancelled_or_missed_visits_do_not_count(
        self, client, overdue, make_appointment
    ):
        session, patient, _ = overdue
        make_appointment(session, patient["id"], _at(days=4), status="cancelled")
        make_appointment(session, patient["id"], _at(days=-1), status="no_show")

        groups = _grouped(client, session)

        assert len(groups["overdue"]) == 1
        assert groups["booked"] == []

    def test_cancelling_the_booking_makes_it_overdue_again(
        self, client, overdue, make_appointment
    ):
        session, patient, _ = overdue
        visit = make_appointment(session, patient["id"], _at(days=4))
        assert len(_grouped(client, session)["booked"]) == 1

        client.patch(
            f"/api/v1/appointments/{visit['id']}",
            headers=session["headers"],
            json={"status": "cancelled"},
        )

        groups = _grouped(client, session)
        assert len(groups["overdue"]) == 1
        assert groups["booked"] == []

    def test_a_visit_earlier_today_not_yet_marked_still_counts(
        self, client, overdue, make_appointment
    ):
        session, patient, _ = overdue
        make_appointment(session, patient["id"], _at(minutes=-1))

        assert len(_grouped(client, session)["booked"]) == 1

    def test_patient_page_shows_the_booking(self, client, overdue, make_appointment):
        session, patient, follow_up = overdue
        make_appointment(session, patient["id"], _at(days=4))

        listed = client.get(
            f"/api/v1/patients/{patient['id']}/follow-ups?{OFFSET}",
            headers=session["headers"],
        ).get_json()["data"]

        [item] = listed
        assert item["id"] == follow_up["id"]
        assert item["booked_for"] is not None
        assert item["is_overdue"] is False

    def test_completed_follow_ups_are_never_booked(
        self, client, register_clinic, make_patient, make_follow_up, make_appointment
    ):
        session = register_clinic()
        patient = make_patient(session)
        follow_up = make_follow_up(session, patient["id"], _day(0))
        _complete(client, session, follow_up["id"])
        make_appointment(session, patient["id"], _at(days=4))

        [done] = _grouped(client, session)["completed"]
        assert done["booked_for"] is None


# --- Phone search --------------------------------------------------------------


class TestPhoneSearchVariants:
    @pytest.mark.parametrize(
        "term,expected",
        [
            ("0712", ["0712", "254712"]),
            ("0712 345 678", ["0712345678", "254712345678"]),
            ("+254 712", ["254712", "0712"]),
            ("254-712-345", ["254712345", "0712345"]),
            ("712345", ["712345"]),
            ("07", []),  # too short to treat as a phone number
            ("Amina", []),
            ("amina 0712", []),  # mixed text is a name search
        ],
    )
    def test_variants(self, term, expected):
        assert phone_search_variants(term) == expected


class TestPhoneSearch:
    @pytest.fixture
    def session(self, register_clinic, make_patient):
        session = register_clinic()
        make_patient(session, full_name="International Format", phone="+254712345678")
        make_patient(session, full_name="Local Format", phone="0723 456 789")
        make_patient(session, full_name="No Phone")
        return session

    def _names(self, client, session, term):
        response = client.get(
            "/api/v1/patients", headers=session["headers"], query_string={"search": term}
        )
        return sorted(p["full_name"] for p in response.get_json()["data"])

    @pytest.mark.parametrize(
        "term,expected",
        [
            ("0712", ["International Format"]),
            ("0712 345 678", ["International Format"]),
            ("+254 723", ["Local Format"]),
            ("723456", ["Local Format"]),
            ("254 7", ["International Format", "Local Format"]),
            ("format", ["International Format", "Local Format"]),
        ],
    )
    def test_finds_patients_however_the_number_is_written(
        self, client, session, term, expected
    ):
        assert self._names(client, session, term) == expected

    def test_does_not_find_another_clinics_patients(
        self, client, session, register_clinic, make_patient
    ):
        other = register_clinic(clinic_name="Other", email="other@example.com")
        make_patient(other, full_name="Other Clinic Patient", phone="0712 000 111")

        assert self._names(client, session, "0712") == ["International Format"]
