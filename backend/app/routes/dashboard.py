from flask import Blueprint, request

from app.services import dashboard_service
from app.utils.dates import clinic_today, parse_offset
from app.utils.decorators import auth_required
from app.utils.responses import success_response

bp = Blueprint("dashboard", __name__)


def _offset_minutes() -> int:
    return parse_offset(request.args.get("tz_offset"))


@bp.get("/dashboard")
@auth_required
def get_dashboard():
    offset = _offset_minutes()
    return success_response(
        data=dashboard_service.build_dashboard(clinic_today(offset), offset)
    )
