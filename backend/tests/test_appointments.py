"""Appointment CRUD, validation, status transitions, and filtering."""

from datetime import datetime, timedelta, timezone
from urllib.parse import quote

import pytest


def _days_ahead(days: int) -> str:
    """An ISO timestamp N days from now, so tests never age into the past."""
    when = datetime.now(timezone(timedelta(hours=3))) + timedelta(days=days)
    return when.replace(second=0, microsecond=0).isoformat()


def _hours_ago(hours: int) -> str:
    when = datetime.now(timezone(timedelta(hours=3))) - timedelta(hours=hours)
    return when.replace(second=0, microsecond=0).isoformat()


class TestAppointmentCrud:
    def test_schedules_an_appointment(self, client, register_clinic, make_patient):
        session = register_clinic()
        patient = make_patient(session)

        response = client.post(
            "/api/v1/appointments",
            headers=session["headers"],
            json={
                "patient_id": patient["id"],
                "scheduled_at": _days_ahead(10),
                "appointment_type": "consultation",
                "notes": "Initial visit",
            },
        )
        assert response.status_code == 201
        data = response.get_json()["data"]
        assert data["status"] == "scheduled"
        assert data["patient"]["full_name"] == patient["full_name"]

    def test_defaults_type_and_status(self, client, register_clinic, make_patient):
        session = register_clinic()
        patient = make_patient(session)
        appointment = client.post(
            "/api/v1/appointments",
            headers=session["headers"],
            json={"patient_id": patient["id"], "scheduled_at": _days_ahead(10)},
        ).get_json()["data"]

        assert appointment["appointment_type"] == "consultation"
        assert appointment["status"] == "scheduled"

    def test_lists_patient_history(
        self, client, register_clinic, make_patient, make_appointment
    ):
        session = register_clinic()
        patient = make_patient(session)
        make_appointment(session, patient["id"], _days_ahead(5))
        make_appointment(session, patient["id"], _days_ahead(30))

        response = client.get(
            f"/api/v1/patients/{patient['id']}/appointments", headers=session["headers"]
        )
        data = response.get_json()["data"]
        assert len(data) == 2
        # Newest first.
        assert data[0]["scheduled_at"] > data[1]["scheduled_at"]

    def test_deleting_patient_cascades_to_appointments(
        self, client, register_clinic, make_patient, make_appointment
    ):
        session = register_clinic()
        patient = make_patient(session)
        appointment = make_appointment(session, patient["id"])

        client.delete(f"/api/v1/patients/{patient['id']}", headers=session["headers"])

        assert client.get(
            f"/api/v1/appointments/{appointment['id']}", headers=session["headers"]
        ).status_code == 404


class TestAppointmentValidation:
    def test_rejects_naive_datetime(self, client, register_clinic, make_patient):
        """Without an offset, the intended instant is ambiguous."""
        session = register_clinic()
        patient = make_patient(session)

        response = client.post(
            "/api/v1/appointments",
            headers=session["headers"],
            json={"patient_id": patient["id"], "scheduled_at": _days_ahead(10)[:19]},
        )
        assert response.status_code == 422
        assert "scheduled_at" in response.get_json()["errors"]

    @pytest.mark.parametrize(
        "payload,bad_field",
        [
            ({"appointment_type": "surgery"}, "appointment_type"),
            ({"status": "pending"}, "status"),
            ({"notes": "x" * 1001}, "notes"),
        ],
    )
    def test_rejects_invalid_fields(
        self, client, register_clinic, make_patient, payload, bad_field
    ):
        session = register_clinic()
        patient = make_patient(session)
        response = client.post(
            "/api/v1/appointments",
            headers=session["headers"],
            json={
                "patient_id": patient["id"],
                "scheduled_at": _days_ahead(10),
                **payload,
            },
        )
        assert response.status_code == 422
        assert bad_field in response.get_json()["errors"]

    def test_rejects_nonexistent_patient(self, client, register_clinic):
        session = register_clinic()
        response = client.post(
            "/api/v1/appointments",
            headers=session["headers"],
            json={"patient_id": 999999, "scheduled_at": _days_ahead(10)},
        )
        assert response.status_code == 404

    def test_cannot_reassign_patient(
        self, client, register_clinic, make_patient, make_appointment
    ):
        """patient_id is not updatable — cancel and rebook instead."""
        session = register_clinic()
        patient = make_patient(session)
        other = make_patient(session, full_name="Other Patient")
        appointment = make_appointment(session, patient["id"])

        response = client.patch(
            f"/api/v1/appointments/{appointment['id']}",
            headers=session["headers"],
            json={"patient_id": other["id"]},
        )
        assert response.status_code == 422


class TestStatusTransitions:
    @pytest.mark.parametrize(
        "first,second",
        [("confirmed", "completed"), ("scheduled", "cancelled"), ("no_show", "completed")],
    )
    def test_allows_legal_transitions(
        self, client, register_clinic, make_patient, make_appointment, first, second
    ):
        session = register_clinic()
        patient = make_patient(session)
        # Yesterday: recording an outcome (completed, no-show) needs a visit
        # that has already happened.
        appointment = make_appointment(session, patient["id"], _hours_ago(24))

        for status in (first, second):
            response = client.patch(
                f"/api/v1/appointments/{appointment['id']}",
                headers=session["headers"],
                json={"status": status},
            )
            assert response.status_code == 200, response.get_json()
        assert response.get_json()["data"]["status"] == second

    @pytest.mark.parametrize(
        "terminal,attempted",
        [("cancelled", "completed"), ("completed", "scheduled"), ("completed", "cancelled")],
    )
    def test_rejects_illegal_transitions(
        self, client, register_clinic, make_patient, make_appointment, terminal, attempted
    ):
        session = register_clinic()
        patient = make_patient(session)
        appointment = make_appointment(session, patient["id"], _hours_ago(24))

        first = client.patch(
            f"/api/v1/appointments/{appointment['id']}",
            headers=session["headers"],
            json={"status": terminal},
        )
        assert first.status_code == 200, first.get_json()
        response = client.patch(
            f"/api/v1/appointments/{appointment['id']}",
            headers=session["headers"],
            json={"status": attempted},
        )
        assert response.status_code == 422
        assert "status" in response.get_json()["errors"]


class TestAppointmentFilters:
    def test_filters_by_status_and_type(
        self, client, register_clinic, make_patient, make_appointment
    ):
        session = register_clinic()
        patient = make_patient(session)
        make_appointment(session, patient["id"], appointment_type="check_up")
        second = make_appointment(session, patient["id"], appointment_type="consultation")
        client.patch(
            f"/api/v1/appointments/{second['id']}",
            headers=session["headers"],
            json={"status": "confirmed"},
        )

        by_status = client.get(
            "/api/v1/appointments?status=confirmed", headers=session["headers"]
        )
        assert len(by_status.get_json()["data"]) == 1

        by_type = client.get(
            "/api/v1/appointments?appointment_type=check_up", headers=session["headers"]
        )
        assert len(by_type.get_json()["data"]) == 1

    def test_filters_by_date_range(
        self, client, register_clinic, make_patient, make_appointment
    ):
        session = register_clinic()
        patient = make_patient(session)
        make_appointment(session, patient["id"], _days_ahead(5))
        make_appointment(session, patient["id"], _days_ahead(40))

        date_from = quote(_days_ahead(20))
        response = client.get(
            f"/api/v1/appointments?date_from={date_from}",
            headers=session["headers"],
        )
        assert len(response.get_json()["data"]) == 1

    def test_invalid_filter_errors_rather_than_ignoring(self, client, register_clinic):
        """A filter that fails open would silently return everything."""
        session = register_clinic()
        response = client.get(
            "/api/v1/appointments?status=nonsense", headers=session["headers"]
        )
        assert response.status_code == 422
        assert "status" in response.get_json()["errors"]


class TestListOrder:
    """
    The appointments page asks for "from today" by default and shows 20
    per page. Page 1 must be what's coming up next, not the furthest-away
    visits.
    """

    def _list(self, client, session, **params):
        return client.get(
            "/api/v1/appointments", headers=session["headers"], query_string=params
        ).get_json()

    def test_from_a_start_date_soonest_comes_first(
        self, client, register_clinic, make_patient, make_appointment
    ):
        session = register_clinic()
        patients = [make_patient(session, full_name=f"Patient {n}") for n in range(25)]
        for n, patient in enumerate(patients):
            make_appointment(session, patient["id"], _days_ahead(n + 1))

        body = self._list(client, session, date_from=_days_ahead(0), limit=20, page=1)
        assert "data" in body, body
        times = [a["scheduled_at"] for a in body["data"]]

        assert times == sorted(times)
        assert body["data"][0]["patient_id"] == patients[0]["id"]
        assert body["meta"]["total"] == 25

    def test_without_a_start_date_newest_comes_first(
        self, client, register_clinic, make_patient, make_appointment
    ):
        session = register_clinic()
        patient_a = make_patient(session, full_name="Patient A")
        patient_b = make_patient(session, full_name="Patient B")
        make_appointment(session, patient_a["id"], _days_ahead(5))
        make_appointment(session, patient_b["id"], _days_ahead(30))

        times = [a["scheduled_at"] for a in self._list(client, session)["data"]]

        assert times == sorted(times, reverse=True)
