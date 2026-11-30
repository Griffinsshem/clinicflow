from flask import Blueprint, request

from app.schemas.base import parse_request
from app.schemas.filters import parse_follow_up_filters
from app.schemas.follow_up import (
    FollowUpCompleteSchema,
    FollowUpCreateSchema,
    FollowUpUpdateSchema,
)
from app.services import follow_up_service
from app.utils.dates import clinic_day_start, clinic_today
from app.utils.decorators import auth_required
from app.utils.errors import ApiError
from app.utils.pagination import parse_pagination
from app.utils.responses import success_response

bp = Blueprint("follow_ups", __name__)


def _today():
    return clinic_today(request.args.get("tz_offset"))


def _since():
    """Start of the clinic's today: booked visits count from here."""
    return clinic_day_start(request.args.get("tz_offset"))


def _one(follow_up) -> dict:
    return follow_up_service.serialize([follow_up], _today(), _since())[0]


@bp.get("/follow-ups")
@auth_required
def list_follow_ups():
    today = _today()

    if request.args.get("grouped", "").lower() in {"1", "true", "yes"}:
        return success_response(data=follow_up_service.list_grouped(today, _since()))

    page, limit = parse_pagination(request.args)
    filters = parse_follow_up_filters(request.args)
    follow_ups, meta = follow_up_service.list_follow_ups(
        filters, today, _since(), page, limit
    )
    return success_response(
        data=follow_up_service.serialize(follow_ups, today, _since()), meta=meta
    )


@bp.post("/follow-ups")
@auth_required
def create_follow_up():
    data = parse_request(FollowUpCreateSchema, request.get_json(silent=True))
    follow_up = follow_up_service.create_follow_up(data.model_dump())
    return success_response(
        data=_one(follow_up),
        message="Follow-up created.",
        status_code=201,
    )


@bp.patch("/follow-ups/<int:follow_up_id>")
@auth_required
def update_follow_up(follow_up_id: int):
    data = parse_request(FollowUpUpdateSchema, request.get_json(silent=True))
    changes = data.changed_fields()
    if not changes:
        raise ApiError("No changes were provided.", 422)

    follow_up = follow_up_service.update_follow_up(follow_up_id, changes)
    return success_response(
        data=_one(follow_up),
        message="Follow-up updated.",
    )


@bp.delete("/follow-ups/<int:follow_up_id>")
@auth_required
def delete_follow_up(follow_up_id: int):
    follow_up_service.delete_follow_up(follow_up_id)
    return success_response(message="Follow-up removed.")


@bp.post("/follow-ups/<int:follow_up_id>/complete")
@auth_required
def complete_follow_up(follow_up_id: int):
    data = parse_request(FollowUpCompleteSchema, request.get_json(silent=True) or {})
    follow_up, appointment = follow_up_service.complete_follow_up(
        follow_up_id, data.model_dump()
    )

    return success_response(
        data={
            "follow_up": _one(follow_up),
            "appointment": appointment.to_dict() if appointment else None,
        },
        message=(
            "Follow-up completed and next appointment scheduled."
            if appointment
            else "Follow-up completed."
        ),
    )


@bp.get("/patients/<int:patient_id>/follow-ups")
@auth_required
def list_patient_follow_ups(patient_id: int):
    return success_response(
        data=follow_up_service.list_for_patient(patient_id, _today(), _since())
    )
