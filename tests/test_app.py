from datetime import date, timedelta

from app import db
from app.models import Item, Claim, Notification

PROOF = "Pink bottle with a loop on the lid and a dent at the bottom"


def report_data(**changes):
    data = {"title": "Blue bottle", "description": "blue steel bottle",
            "category": "Bottle", "location": "Library",
            "date": date.today().isoformat()}
    data.update(changes)
    return data


# ---------- access control ----------

def test_browse_items_is_public(app):
    assert app.test_client().get("/items").status_code == 200


def test_report_requires_login(app):
    resp = app.test_client().get("/report/lost")
    assert resp.status_code == 302
    assert "login" in resp.headers["Location"]


def test_student_cannot_open_admin(app, make_user, login_as):
    uid = make_user("Stu", "stu@test.com")
    client = app.test_client()
    login_as(client, uid)
    assert client.get("/admin/").status_code == 403


def test_admin_can_open_admin(app, make_user, login_as):
    uid = make_user("Boss", "boss@test.com", role="admin")
    client = app.test_client()
    login_as(client, uid)
    assert client.get("/admin/").status_code == 200


# ---------- reporting ----------

def test_report_lost_item_saves(app, make_user, login_as):
    uid = make_user("Stu", "stu@test.com")
    client = app.test_client()
    login_as(client, uid)
    resp = client.post("/report/lost", data=report_data())
    assert resp.status_code == 302
    with app.app_context():
        assert Item.query.count() == 1
        assert Item.query.first().kind == "lost"


def test_future_date_rejected(app, make_user, login_as):
    uid = make_user("Stu", "stu@test.com")
    client = app.test_client()
    login_as(client, uid)
    future = (date.today() + timedelta(days=3)).isoformat()
    client.post("/report/lost", data=report_data(date=future))
    with app.app_context():
        assert Item.query.count() == 0


def test_invalid_category_rejected(app, make_user, login_as):
    uid = make_user("Stu", "stu@test.com")
    client = app.test_client()
    login_as(client, uid)
    client.post("/report/lost", data=report_data(category="Spaceship"))
    with app.app_context():
        assert Item.query.count() == 0


def test_matching_owner_gets_notified(app, make_user, make_item, login_as):
    owner = make_user("Owner", "owner@test.com")
    finder = make_user("Finder", "finder@test.com")
    make_item(owner, kind="lost", title="Blue bottle")
    client = app.test_client()
    login_as(client, finder)
    client.post("/report/found", data=report_data(title="Blue bottle"))
    with app.app_context():
        assert Notification.query.filter_by(user_id=owner).count() >= 1


# ---------- claims ----------

def test_cannot_claim_own_item(app, make_user, make_item, login_as):
    finder = make_user("Finder", "finder@test.com")
    item_id = make_item(finder)
    client = app.test_client()
    login_as(client, finder)
    client.post(f"/item/{item_id}/claim", data={"proof": PROOF})
    with app.app_context():
        assert Claim.query.count() == 0


def test_short_proof_rejected(app, make_user, make_item, login_as):
    finder = make_user("Finder", "finder@test.com")
    claimant = make_user("Claimant", "claimant@test.com")
    item_id = make_item(finder)
    client = app.test_client()
    login_as(client, claimant)
    client.post(f"/item/{item_id}/claim", data={"proof": "mine"})
    with app.app_context():
        assert Claim.query.count() == 0


def test_claim_locks_item_and_notifies(app, make_user, make_item, login_as):
    finder = make_user("Finder", "finder@test.com")
    claimant = make_user("Claimant", "claimant@test.com")
    admin = make_user("Boss", "boss@test.com", role="admin")
    item_id = make_item(finder)
    client = app.test_client()
    login_as(client, claimant)
    client.post(f"/item/{item_id}/claim", data={"proof": PROOF})
    with app.app_context():
        assert db.session.get(Item, item_id).status == "matched"
        assert Claim.query.count() == 1
        assert Notification.query.filter_by(user_id=finder).count() == 1
        assert Notification.query.filter_by(user_id=admin).count() == 1


def test_admin_approves_claim(app, make_user, make_item, login_as):
    finder = make_user("Finder", "finder@test.com")
    claimant = make_user("Claimant", "claimant@test.com")
    admin = make_user("Boss", "boss@test.com", role="admin")
    item_id = make_item(finder)

    c1 = app.test_client()
    login_as(c1, claimant)
    c1.post(f"/item/{item_id}/claim", data={"proof": PROOF})

    c2 = app.test_client()
    login_as(c2, admin)
    c2.post("/admin/claims/1/approve")
    with app.app_context():
        assert db.session.get(Item, item_id).status == "returned"
        assert db.session.get(Claim, 1).status == "approved"
        assert Notification.query.filter_by(user_id=claimant).count() == 1


def test_admin_rejects_claim_item_reopens(app, make_user, make_item, login_as):
    finder = make_user("Finder", "finder@test.com")
    claimant = make_user("Claimant", "claimant@test.com")
    admin = make_user("Boss", "boss@test.com", role="admin")
    item_id = make_item(finder)

    c1 = app.test_client()
    login_as(c1, claimant)
    c1.post(f"/item/{item_id}/claim", data={"proof": PROOF})

    c2 = app.test_client()
    login_as(c2, admin)
    c2.post("/admin/claims/1/reject")
    with app.app_context():
        assert db.session.get(Item, item_id).status == "open"
        assert db.session.get(Claim, 1).status == "rejected"


def test_student_cannot_approve_claim(app, make_user, make_item, login_as):
    finder = make_user("Finder", "finder@test.com")
    claimant = make_user("Claimant", "claimant@test.com")
    item_id = make_item(finder)
    client = app.test_client()
    login_as(client, claimant)
    client.post(f"/item/{item_id}/claim", data={"proof": PROOF})
    assert client.post("/admin/claims/1/approve").status_code == 403


# ---------- delete and notifications ----------

def test_cannot_delete_someone_elses_item(app, make_user, make_item, login_as):
    owner = make_user("Owner", "owner@test.com")
    other = make_user("Other", "other@test.com")
    item_id = make_item(owner)
    client = app.test_client()
    login_as(client, other)
    assert client.post(f"/item/{item_id}/delete").status_code == 403


def test_notifications_marked_read_after_viewing(app, make_user, login_as):
    uid = make_user("Stu", "stu@test.com")
    with app.app_context():
        db.session.add(Notification(user_id=uid, message="Hello test"))
        db.session.commit()
    client = app.test_client()
    login_as(client, uid)
    resp = client.get("/notifications")
    assert b"Hello test" in resp.data
    with app.app_context():
        assert Notification.query.filter_by(user_id=uid, is_read=False).count() == 0