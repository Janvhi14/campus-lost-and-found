from functools import wraps

from flask import Blueprint, render_template, redirect, url_for, flash, abort
from flask_login import login_required, current_user

from app import db
from app.models import User, Item, Claim
from app.notify import notify

bp = Blueprint("admin", __name__, url_prefix="/admin")


def admin_required(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        if current_user.role != "admin":
            abort(403)
        return f(*args, **kwargs)
    return wrapper


def build_rows(claims):
    rows = []
    for c in claims:
        item = db.session.get(Item, c.item_id)
        claimant = db.session.get(User, c.claimant_id)
        finder = db.session.get(User, item.user_id) if item else None
        rows.append({"claim": c, "item": item, "claimant": claimant, "finder": finder})
    return rows


@bp.route("/")
@login_required
@admin_required
def dashboard():
    stats = {
        "users": User.query.count(),
        "lost": Item.query.filter_by(kind="lost").count(),
        "found": Item.query.filter_by(kind="found").count(),
        "open": Item.query.filter_by(status="open").count(),
        "returned": Item.query.filter_by(status="returned").count(),
        "pending": Claim.query.filter_by(status="pending").count(),
    }
    by_category = (db.session.query(Item.category, db.func.count(Item.id))
                   .group_by(Item.category)
                   .order_by(db.func.count(Item.id).desc()).all())
    top = by_category[0][1] if by_category else 1
    return render_template("admin_dashboard.html", stats=stats,
                           by_category=by_category, top=top)


@bp.route("/claims")
@login_required
@admin_required
def claims():
    pending = Claim.query.filter_by(status="pending").order_by(Claim.id).all()
    history = (Claim.query.filter(Claim.status != "pending")
               .order_by(Claim.id.desc()).limit(20).all())
    return render_template("admin_claims.html", pending=build_rows(pending),
                           history=build_rows(history))


@bp.route("/claims/<int:claim_id>/approve", methods=["POST"])
@login_required
@admin_required
def approve_claim(claim_id):
    claim = db.session.get(Claim, claim_id)
    if claim is None:
        abort(404)
    if claim.status != "pending":
        flash("This claim was already reviewed.", "warning")
        return redirect(url_for("admin.claims"))

    item = db.session.get(Item, claim.item_id)
    if item is None:
        abort(404)

    claim.status = "approved"
    item.status = "returned"
    notify(claim.claimant_id,
           f"Your claim for '{item.title}' was approved. You can collect your item.")
    notify(item.user_id,
           f"The item you found, '{item.title}', was returned to its owner. Thank you!")
    db.session.commit()
    flash(f"Claim approved. '{item.title}' is marked as returned.", "success")
    return redirect(url_for("admin.claims"))


@bp.route("/claims/<int:claim_id>/reject", methods=["POST"])
@login_required
@admin_required
def reject_claim(claim_id):
    claim = db.session.get(Claim, claim_id)
    if claim is None:
        abort(404)
    if claim.status != "pending":
        flash("This claim was already reviewed.", "warning")
        return redirect(url_for("admin.claims"))

    item = db.session.get(Item, claim.item_id)
    if item is None:
        abort(404)

    claim.status = "rejected"
    item.status = "open"            # the item can be claimed again
    notify(claim.claimant_id,
           f"Your claim for '{item.title}' was rejected. The proof was not enough.")
    db.session.commit()
    flash("Claim rejected. The item is open again.", "success")
    return redirect(url_for("admin.claims"))


@bp.route("/users")
@login_required
@admin_required
def users():
    all_users = User.query.order_by(User.id).all()
    counts = dict(db.session.query(Item.user_id, db.func.count(Item.id))
                  .group_by(Item.user_id).all())
    return render_template("admin_users.html", users=all_users, counts=counts)


@bp.route("/users/<int:user_id>/toggle-admin", methods=["POST"])
@login_required
@admin_required
def toggle_admin(user_id):
    user = db.session.get(User, user_id)
    if user is None:
        abort(404)
    if user.id == current_user.id:
        flash("You cannot change your own role.", "danger")
    else:
        user.role = "student" if user.role == "admin" else "admin"
        db.session.commit()
        flash(f"{user.name} is now {user.role}.", "success")
    return redirect(url_for("admin.users"))