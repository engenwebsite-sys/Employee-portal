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
    asset_id = created.json()["id"]
    asset_url = f"{api}/{asset_id}"

    for role in ("hr", "manager", "employee"):
        assert client.get(api, headers=headers[role]).status_code == 403
        assert client.post(api, headers=headers[role], json=laptop).status_code == 403
        assert client.put(asset_url, headers=headers[role], json=laptop).status_code == 403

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
    assert updated.json() == {"id": asset_id, **rental}

    purchased = client.put(asset_url, headers=headers["owner"], json=laptop)
    assert purchased.status_code == 200, purchased.text
    assert purchased.json()["rental_start_date"] is None
    assert purchased.json()["rental_return_date"] is None

    custom = client.post(api, headers=headers["owner"], json={**laptop, "category": "  Network Equipment  "})
    assert custom.status_code == 201, custom.text
    assert custom.json()["category"] == "Network Equipment"
    assert client.get(api, headers=headers["super_admin"]).json()[0]["category"] == "Network Equipment"
    changed_category = client.put(asset_url, headers=headers["owner"], json={**laptop, "category": "Storage Devices"})
    assert changed_category.status_code == 200, changed_category.text
    assert changed_category.json()["category"] == "Storage Devices"
    assert client.post(api, headers=headers["owner"], json={**laptop, "category": "  "}).status_code == 422
    assert client.post(api, headers=headers["owner"], json={**laptop, "category": "x" * 31}).status_code == 422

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
