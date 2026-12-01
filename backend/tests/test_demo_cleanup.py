"""
Expired demo clinics are deleted; nothing else ever is.

A demo clinic can only be opened with the token handed out when it was
created. Once that token has expired (plus a margin), the clinic and
everything in it is deleted: on each new demo (a batch), or with
`flask demo-cleanup`.
"""

from datetime import timedelta

import pytest
from sqlalchemy import func, select, text

from app.extensions import db
from app.models.appointment import Appointment
from app.models.clinic import Clinic
from app.models.follow_up import FollowUp
from app.models.patient import Patient
from app.models.user import User
from app.routes import demo as demo_routes
from app.services import demo_service


def _new_demo(client) -> dict:
    response = client.post("/api/v1/demo?tz_offset=180")
    assert response.status_code == 201, response.get_json()
    data = response.get_json()["data"]
    return {
        "clinic_id": data["clinic"]["id"],
        "headers": {"Authorization": f"Bearer {data['access_token']}"},
    }


def _age(app, clinic_id: int, age: timedelta) -> None:
    """Pretend the clinic was created `age` ago."""
    with app.app_context():
        db.session.execute(
            text("UPDATE clinics SET created_at = now() - :age WHERE id = :id"),
            {"age": age, "id": clinic_id},
        )
        db.session.commit()


def _exists(app, clinic_id: int) -> bool:
    with app.app_context():
        return db.session.get(Clinic, clinic_id) is not None


def _rows(app, clinic_id: int) -> dict:
    with app.app_context():
        return {
            model.__name__: db.session.scalar(
                select(func.count()).select_from(model).where(model.clinic_id == clinic_id)
            )
            for model in (User, Patient, Appointment, FollowUp)
        }


@pytest.fixture
def retention(app) -> timedelta:
    with app.app_context():
        return demo_service.demo_retention()


def test_retention_is_sign_in_lifetime_plus_an_hour(app, retention):
    assert retention == app.config["JWT_ACCESS_TOKEN_EXPIRES"] + timedelta(hours=1)


def test_demo_clinics_are_marked_and_real_ones_are_not(app, client, register_clinic):
    demo = _new_demo(client)
    real = register_clinic()

    with app.app_context():
        assert db.session.get(Clinic, demo["clinic_id"]).is_demo is True
        assert db.session.get(Clinic, real["clinic_id"]).is_demo is False


def test_expired_demo_is_deleted_with_everything_in_it(app, client, retention):
    demo = _new_demo(client)
    before = _rows(app, demo["clinic_id"])
    assert all(before.values()), before
    _age(app, demo["clinic_id"], retention + timedelta(minutes=1))

    with app.app_context():
        assert demo_service.delete_expired_demo_clinics() == 1

    assert not _exists(app, demo["clinic_id"])
    assert _rows(app, demo["clinic_id"]) == {
        "User": 0,
        "Patient": 0,
        "Appointment": 0,
        "FollowUp": 0,
    }


def test_a_demo_inside_its_retention_is_kept(app, client, retention):
    demo = _new_demo(client)
    _age(app, demo["clinic_id"], retention - timedelta(minutes=1))

    with app.app_context():
        assert demo_service.delete_expired_demo_clinics() == 0

    assert _exists(app, demo["clinic_id"])


def test_real_clinics_are_never_deleted(app, client, register_clinic, make_patient, retention):
    real = register_clinic()
    make_patient(real)
    _age(app, real["clinic_id"], timedelta(days=400))

    with app.app_context():
        assert demo_service.delete_expired_demo_clinics() == 0

    assert _exists(app, real["clinic_id"])
    assert _rows(app, real["clinic_id"])["Patient"] == 1


def test_creating_a_demo_tidies_up_expired_ones(app, client, retention):
    old = _new_demo(client)
    _age(app, old["clinic_id"], retention + timedelta(hours=5))
    recent = _new_demo(client)  # deletes `old` on its way

    assert not _exists(app, old["clinic_id"])
    assert _exists(app, recent["clinic_id"])
    # The fresh demo is unaffected and usable.
    me = client.get("/api/v1/auth/me", headers=recent["headers"])
    assert me.status_code == 200


def test_each_new_demo_deletes_at_most_a_batch_oldest_first(
    app, client, retention, monkeypatch
):
    monkeypatch.setattr(demo_routes, "CLEANUP_BATCH_ON_CREATE", 2)
    # Created first, aged afterwards: each new demo already tidies up.
    expired = [_new_demo(client)["clinic_id"] for _ in range(3)]
    for clinic_id, hours_over in zip(expired, (3, 2, 1)):  # oldest first
        _age(app, clinic_id, retention + timedelta(hours=hours_over))

    _new_demo(client)

    assert [_exists(app, clinic_id) for clinic_id in expired] == [False, False, True]


def test_a_failing_clean_up_never_breaks_the_demo(app, client, monkeypatch):
    def broken(**_kwargs):
        raise RuntimeError("database hiccup")

    monkeypatch.setattr(demo_routes, "delete_expired_demo_clinics", broken)

    demo = _new_demo(client)

    assert client.get("/api/v1/auth/me", headers=demo["headers"]).status_code == 200


def test_cli_dry_run_counts_and_deletes_nothing(app, client, retention):
    demo = _new_demo(client)
    _age(app, demo["clinic_id"], retention + timedelta(minutes=5))

    result = app.test_cli_runner().invoke(args=["demo-cleanup", "--dry-run"])

    assert result.exit_code == 0, result.output
    assert "1 demo clinic(s)" in result.output
    assert _exists(app, demo["clinic_id"])


def test_cli_clears_a_backlog_in_batches(app, client, register_clinic, retention):
    current = _new_demo(client)
    demos = [_new_demo(client) for _ in range(3)]
    for demo in demos:
        _age(app, demo["clinic_id"], retention + timedelta(days=2))
    real = register_clinic()
    _age(app, real["clinic_id"], timedelta(days=30))

    result = app.test_cli_runner().invoke(args=["demo-cleanup", "--batch-size", "1"])

    assert result.exit_code == 0, result.output
    assert "Done: deleted 3 demo clinic(s)" in result.output
    assert not any(_exists(app, d["clinic_id"]) for d in demos)
    assert _exists(app, real["clinic_id"])
    assert _exists(app, current["clinic_id"])
