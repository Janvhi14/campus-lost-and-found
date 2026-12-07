from app import db
from app.models import Notification, User


def notify(user_id, message):
    """Add a notification for one user. The caller must commit."""
    db.session.add(Notification(user_id=user_id, message=message[:255]))


def notify_admins(message):
    """Add the same notification for every admin. The caller must commit."""
    for admin in User.query.filter_by(role="admin").all():
        notify(admin.id, message)