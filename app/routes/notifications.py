from flask import Blueprint, render_template
from flask_login import login_required, current_user

from app import db
from app.models import Notification

bp = Blueprint("notifications", __name__)


@bp.route("/notifications")
@login_required
def list_notifications():
    notes = (Notification.query.filter_by(user_id=current_user.id)
             .order_by(Notification.created_at.desc()).limit(50).all())
    page = render_template("notifications.html", notes=notes)

    # Mark everything as read after the page is built, so new ones show as "New"
    Notification.query.filter_by(user_id=current_user.id, is_read=False).update(
        {"is_read": True})
    db.session.commit()
    return page