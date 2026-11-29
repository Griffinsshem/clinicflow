"""
API support for the frontend/UX improvements.

- Removing a follow-up added by mistake (open ones only).
- Each patient's last completed visit and next booking in the list.
- A flag telling the frontend a login is a demo account.
"""

from datetime import date, datetime, timedelta, timezone

import pytest

from app.models.user import DEMO_EMAIL_DOMAIN

EAT = timezone(timedelta(hours=3))


def _at(**delta) -> str:
    return (datetime.now(EAT) + timedelta(**delta)).replace(
        second=0, microsecond=0
    ).isoformat()


class TestDeleteFollowUp:
    def test_removes_an_open_follow_up(
        self, client, register_clinic, make_patient, make_follow_up
    ):
        session = register_clinic()
        patient = make_patient(session)
        follow_up = make_follow_up(session, patient["id"], date.today().isoformat())

        response = client.delete(
            f"/api/v1/follow-ups/{follow_up['id']}", headers=session["headers"]
        )

        assert response.status_code == 200
        remaining = client.get(
            f"/api/v1/patients/{patient['id']}/follow-ups", headers=session["headers"]
        ).get_json()["data"]
        assert remaining == []

    def test_keeps_completed_follow_ups_as_history(
        self, client, register_clinic, make_patient, make_follow_up
    ):
        session = register_clinic()
        patient = make_patient(session)
        follow_up = make_follow_up(session, patient["id"], date.today().isoformat())
        client.post(
            f"/api/v1/follow-ups/{follow_up['id']}/complete", headers=session["headers"]
        )

        response = client.delete(
            f"/api/v1/follow-ups/{follow_up['id']}", headers=session["headers"]
        )

        assert response.status_code == 422
        assert "history" in response.get_json()["message"]

    def test_cannot_remove_another_clinics_follow_up(
        self, client, register_clinic, make_patient, make_follow_up
    ):
        owner = register_clinic(email="owner@clinic.test")
        intruder = register_clinic(email="intruder@clinic.test")
        patient = make_patient(owner)
        follow_up = make_follow_up(owner, patient["id"], date.today().isoformat())

        response = client.delete(
            f"/api/v1/follow-ups/{follow_up['id']}", headers=intruder["headers"]
        )

        assert response.status_code == 404


class TestPatientVisitSummary:
    def _listed(self, client, session, patient_id):
        rows = client.get("/api/v1/patients", headers=session["headers"]).get_json()["data"]
        return next(row for row in rows if row["id"] == patient_id)

    def test_shows_last_completed_and_next_booked_visit(
        self, client, register_clinic, make_patient, make_appointment
    ):
        session = register_clinic()
        patient = make_patient(session)
        make_appointment(session, patient["id"], _at(days=-30), status="completed")
        recent = make_appointment(session, patient["id"], _at(days=-3), status="completed")
        nearest = make_appointment(session, patient["id"], _at(days=5))
        make_appointment(session, patient["id"], _at(days=20))

        row = self._listed(client, session, patient["id"])

        assert row["last_visit_at"] == recent["scheduled_at"]
        assert row["next_visit_at"] == nearest["scheduled_at"]

    def test_cancelled_and_missed_visits_do_not_count(
        self, client, register_clinic, make_patient, make_appointment
    ):
        session = register_clinic()
        patient = make_patient(session)
        make_appointment(session, patient["id"], _at(days=-2), status="no_show")
        cancelled = make_appointment(session, patient["id"], _at(days=4))
        client.patch(
            f"/api/v1/appointments/{cancelled['id']}",
            headers=session["headers"],
            json={"status": "cancelled"},
        )

        row = self._listed(client, session, patient["id"])

        assert row["last_visit_at"] is None
        assert row["next_visit_at"] is None

    def test_patient_without_visits(self, client, register_clinic, make_patient):
        session = register_clinic()
        patient = make_patient(session)

        row = self._listed(client, session, patient["id"])

        assert row["last_visit_at"] is None
        assert row["next_visit_at"] is None

    def test_other_clinics_visits_never_leak_in(
        self, client, register_clinic, make_patient, make_appointment
    ):
        """The summary query is scoped by clinic, not only by patient ID."""
        mine = register_clinic(email="mine@clinic.test")
        theirs = register_clinic(email="theirs@clinic.test")
        my_patient = make_patient(mine)
        their_patient = make_patient(theirs)
        make_appointment(theirs, their_patient["id"], _at(days=2))

        row = self._listed(client, mine, my_patient["id"])

        assert row["next_visit_at"] is None


class TestDemoFlag:
    def test_registered_accounts_are_not_demo(self, client, register_clinic):
        session = register_clinic()

        me = client.get("/api/v1/auth/me", headers=session["headers"]).get_json()["data"]

        assert me["user"]["is_demo"] is False

    def test_demo_accounts_are_flagged(self, app, client):
        app.config["DEMO_ENABLED"] = True
        try:
            created = client.post("/api/v1/demo").get_json()["data"]
        finally:
            app.config["DEMO_ENABLED"] = False

        assert created["user"]["is_demo"] is True

    @pytest.mark.parametrize("email", [f"me@{DEMO_EMAIL_DOMAIN}", f"Me@{DEMO_EMAIL_DOMAIN.upper()}"])
    def test_registration_refuses_the_demo_domain(self, client, email):
        response = client.post(
            "/api/v1/auth/register",
            json={
                "clinic_name": "Sneaky Clinic",
                "full_name": "Not A Demo",
                "email": email,
                "password": "correct-horse-battery",
            },
        )

        assert response.status_code == 422
        assert "email" in response.get_json()["errors"]
