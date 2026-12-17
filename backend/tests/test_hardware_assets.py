from datetime import date

from sqlalchemy import select

from app.core.config import settings
from app.db.session import SessionLocal
from app.models import Employee, User

from .conftest import auth, login, make_user


def test_hardware_inventory_is_restricted_to_super_admins(client, monkeypatch):
    emails = {
        "owner": "asset-owner@nemilink.com",
        "super_admin": "asset-super-admin@nemilink.com",
        "hr": "asset-hr@nemilink.com",
        "manager": "asset-manager@nemilink.com",
        "employee": "asset-employee@nemilink.com",
    }
    monkeypatch.setattr(settings, "super_admin_emails", f"{emails['owner']},{emails['super_admin']}")
    roles = {"owner": "hr", "super_admin": "employee", "hr": "hr", "manager": "manager", "employee": "employee"}
    headers = {}
    for account, email in emails.items():
        make_user(email, roles[account])
        authenticated = login(client, email)
        assert authenticated.status_code == 200, authenticated.text
        headers[account] = auth(authenticated.json())

    api = "/api/v1/assets"
    laptop = {
        "name": "QA Laptop", "category": "Laptop", "brand_model": "Example Model",
        "serial_or_tag": "QA-TAG", "acquisition": "Purchased", "vendor": "Example Vendor",
        "purchase_date": "2026-12-10",
    }
    assert client.get(api).status_code == 401
    assert client.get(api, headers=headers["owner"]).json() == []
    created = client.post(api, headers=headers["owner"], json=laptop)
    assert created.status_code == 201, created.text
    assert created.json()["assigned_to"] is None
    asset_id = created.json()["id"]
    asset_url = f"{api}/{asset_id}"
    assert client.delete(asset_url).status_code == 401

    for role in ("hr", "manager", "employee"):
        assert client.get(api, headers=headers[role]).status_code == 403
        assert client.post(api, headers=headers[role], json=laptop).status_code == 403
        assert client.put(asset_url, headers=headers[role], json=laptop).status_code == 403
        assert client.delete(asset_url, headers=headers[role]).status_code == 403

    listing = client.get(api, headers=headers["super_admin"])
    assert listing.status_code == 200
    assert listing.headers["Cache-Control"] == "no-store"
    assert listing.json()[0]["purchase_date"] == "2026-12-10"

    rental = {
        **laptop, "acquisition": "Rented", "purchase_date": None,
        "rental_start_date": "2026-12-10", "rental_return_date": "2027-01-10",
    }
    invalid = client.put(asset_url, headers=headers["owner"], json={**rental, "rental_return_date": "2026-12-09"})
    assert invalid.status_code == 422
    assert client.put(asset_url, headers=headers["owner"], json={**rental, "purchase_date": "2026-12-10"}).status_code == 422
    updated = client.put(asset_url, headers=headers["super_admin"], json=rental)
    assert updated.status_code == 200, updated.text
    assert updated.json() == {"id": asset_id, "assigned_to": None, **rental}

    purchased = client.put(asset_url, headers=headers["owner"], json=laptop)
    assert purchased.status_code == 200, purchased.text
    assert purchased.json()["rental_start_date"] is None
    assert purchased.json()["rental_return_date"] is None

    contractor_name = "\u0b85\u0bb0\u0bc1\u0ba3\u0bcd Kumar"
    custom = client.post(
        api, headers=headers["owner"],
        json={**laptop, "category": "  Network Equipment  ", "assigned_to": f"  {contractor_name}  "},
    )
    assert custom.status_code == 201, custom.text
    assert custom.json()["category"] == "Network Equipment"
    assert custom.json()["assigned_to"] == contractor_name
    assert client.get(api, headers=headers["super_admin"]).json()[0]["category"] == "Network Equipment"
    changed_category = client.put(asset_url, headers=headers["owner"], json={**laptop, "category": "Storage Devices"})
    assert changed_category.status_code == 200, changed_category.text
    assert changed_category.json()["category"] == "Storage Devices"
    assert client.post(api, headers=headers["owner"], json={**laptop, "category": "  "}).status_code == 422
    assert client.post(api, headers=headers["owner"], json={**laptop, "category": "x" * 31}).status_code == 422

    assigned = client.put(asset_url, headers=headers["owner"], json={**laptop, "assigned_to": "New assignee"})
    assert assigned.status_code == 200, assigned.text
    assert assigned.json()["assigned_to"] == "New assignee"
    preserved = client.put(asset_url, headers=headers["owner"], json=laptop)
    assert preserved.status_code == 200, preserved.text
    assert preserved.json()["assigned_to"] == "New assignee"
    cleared = client.put(asset_url, headers=headers["owner"], json={**laptop, "assigned_to": "  "})
    assert cleared.status_code == 200, cleared.text
    assert cleared.json()["assigned_to"] is None
    assert client.put(asset_url, headers=headers["owner"], json={**laptop, "assigned_to": "x" * 151}).status_code == 422

    employee_ids = {}
    with SessionLocal() as db:
        for account in ("owner", "employee"):
            user = db.scalar(select(User).where(User.email == emails[account]))
            profile = Employee(
                user_id=user.id, employee_code=f"QA-{account}", name=account,
                joining_date=date(2026, 1, 1), probation_end_date=date(2026, 3, 1),
            )
            db.add(profile)
            db.flush()
            employee_ids[account] = profile.id
        db.commit()

    employees = "/api/v1/employees"
    owner_url = f"{employees}/{employee_ids['owner']}"
    employee_url = f"{employees}/{employee_ids['employee']}"
    assert client.post(owner_url + "/reset-password", headers=headers["hr"]).status_code == 403
    assert client.patch(owner_url, headers=headers["hr"], json={"email": "renamed-owner@nemilink.com"}).status_code == 403
    assert client.patch(employee_url, headers=headers["hr"], json={"email": emails["owner"]}).status_code == 403
    assert client.patch(owner_url, headers=headers["hr"], json={"designation": "Updated designation"}).status_code == 200

    access_url = api + "/access"
    viewer_access_url = f"{access_url}/{employee_ids['employee']}"
    grant = {"can_view_assets": True}
    assert client.get(access_url, headers=headers["hr"]).status_code == 403
    assert client.put(viewer_access_url, headers=headers["hr"], json=grant).status_code == 403
    roster = client.get(access_url, headers=headers["owner"])
    assert roster.status_code == 200, roster.text
    assert roster.headers["Cache-Control"] == "no-store"
    assert [row["employee_id"] for row in roster.json()] == [employee_ids["employee"]]
    assert roster.json()[0]["can_view_assets"] is False
    assert roster.json()[0]["can_edit_assets"] is False

    signed_in_viewer = headers["employee"]
    assert client.get("/api/v1/me", headers=signed_in_viewer).json()["can_view_assets"] is False
    assert client.get(api, headers=signed_in_viewer).status_code == 403
    granted = client.put(viewer_access_url, headers=headers["owner"], json=grant)
    assert granted.status_code == 200, granted.text
    assert granted.json()["can_view_assets"] is True
    assert granted.json()["can_edit_assets"] is False
    assert client.get("/api/v1/me", headers=signed_in_viewer).json()["can_view_assets"] is True
    assert login(client, emails["employee"]).json()["user"]["can_view_assets"] is True

    visible = client.get(api, headers=signed_in_viewer)
    assert visible.status_code == 200, visible.text
    assert {row["id"]: row["assigned_to"] for row in visible.json()} == {
        asset_id: None,
        custom.json()["id"]: contractor_name,
    }
    assert client.post(api, headers=signed_in_viewer, json=laptop).status_code == 403
    assert client.put(asset_url, headers=signed_in_viewer, json={**rental, "assigned_to": "Viewer"}).status_code == 403
    assert client.delete(asset_url, headers=signed_in_viewer).status_code == 403
    assert client.get(access_url, headers=signed_in_viewer).status_code == 403
    assert client.put(viewer_access_url, headers=signed_in_viewer, json=grant).status_code == 403
    assert client.post(employee_url + "/reset-password", headers=headers["hr"]).status_code == 403
    assert client.patch(employee_url, headers=headers["hr"], json={"email": "viewer-renamed@nemilink.com"}).status_code == 403

    edit_grant = {"can_view_assets": True, "can_edit_assets": True}
    assert client.put(viewer_access_url, headers=headers["hr"], json=edit_grant).status_code == 403
    assert client.put(viewer_access_url, headers=signed_in_viewer, json=edit_grant).status_code == 403
    assert client.put(
        viewer_access_url, headers=headers["owner"],
        json={"can_view_assets": False, "can_edit_assets": True},
    ).status_code == 422
    editor = client.put(viewer_access_url, headers=headers["owner"], json=edit_grant)
    assert editor.status_code == 200, editor.text
    assert editor.json()["can_edit_assets"] is True
    assert client.get(access_url, headers=headers["owner"]).json()[0]["can_edit_assets"] is True
    assert client.get("/api/v1/me", headers=signed_in_viewer).json()["can_edit_assets"] is True
    assert login(client, emails["employee"]).json()["user"]["can_edit_assets"] is True
    assert client.get(api, headers=signed_in_viewer).status_code == 200
    edited = client.put(asset_url, headers=signed_in_viewer, json={**laptop, "assigned_to": "Updated by editor"})
    assert edited.status_code == 200, edited.text
    assert edited.json()["assigned_to"] == "Updated by editor"
    editor_created = client.post(
        api, headers=signed_in_viewer, json={**laptop, "name": "Asset added by editor"},
    )
    assert editor_created.status_code == 201, editor_created.text
    editor_asset_id = editor_created.json()["id"]
    editor_asset_url = f"{api}/{editor_asset_id}"
    assert any(row["id"] == editor_asset_id for row in client.get(api, headers=headers["owner"]).json())
    assert client.delete(editor_asset_url, headers=signed_in_viewer).status_code == 403
    assert client.delete(asset_url, headers=signed_in_viewer).status_code == 403
    assert client.get(access_url, headers=signed_in_viewer).status_code == 403
    assert client.put(viewer_access_url, headers=signed_in_viewer, json=edit_grant).status_code == 403

    downgraded = client.put(viewer_access_url, headers=headers["owner"], json=grant)
    assert downgraded.status_code == 200
    assert downgraded.json()["can_view_assets"] is True
    assert downgraded.json()["can_edit_assets"] is False
    assert client.get("/api/v1/me", headers=signed_in_viewer).json()["can_edit_assets"] is False
    assert client.get(api, headers=signed_in_viewer).status_code == 200
    assert client.put(asset_url, headers=signed_in_viewer, json=laptop).status_code == 403
    assert client.post(api, headers=signed_in_viewer, json=laptop).status_code == 403

    assert client.put(viewer_access_url, headers=headers["owner"], json=edit_grant).status_code == 200
    revoked = client.put(viewer_access_url, headers=headers["super_admin"], json={"can_view_assets": False})
    assert revoked.status_code == 200, revoked.text
    assert revoked.json()["can_view_assets"] is False
    assert revoked.json()["can_edit_assets"] is False
    assert client.put(asset_url, headers=signed_in_viewer, json=laptop).status_code == 403
    assert client.post(api, headers=signed_in_viewer, json=laptop).status_code == 403
    assert client.get("/api/v1/me", headers=signed_in_viewer).json()["can_view_assets"] is False
    assert client.get(api, headers=signed_in_viewer).status_code == 403
    assert len(client.get(api, headers=headers["owner"]).json()) == 3
    assert client.delete(editor_asset_url, headers=headers["owner"]).status_code == 204

    deleted = client.delete(asset_url, headers=headers["super_admin"])
    assert deleted.status_code == 204, deleted.text
    assert deleted.content == b""
    assert [row["id"] for row in client.get(api, headers=headers["owner"]).json()] == [custom.json()["id"]]
    assert client.delete(asset_url, headers=headers["super_admin"]).status_code == 404

    with SessionLocal() as db:
        employee_user = db.scalar(select(User).where(User.email == emails["employee"]))
        employee_user.is_active = False
        db.commit()
    assert client.put(viewer_access_url, headers=headers["owner"], json=grant).status_code == 409
    assert client.put(viewer_access_url, headers=headers["owner"], json=edit_grant).status_code == 409
