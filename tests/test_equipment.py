from uuid import uuid4

import pytest
import pytest_asyncio

pytestmark = pytest.mark.asyncio


@pytest_asyncio.fixture
async def item(admin):
    name = f"Проектор {uuid4()}"
    r = await admin.post("/equipment", json={"name": name})
    assert r.status_code == 201
    assert r.json()["name"] == name
    return r.json()


async def test_admin_only(alice):
    assert (await alice.post("/equipment", json={"name": "Доска"})).status_code == 403


async def test_catalog(alice, item):
    assert item in (await alice.get("/equipment")).json()["data"]


async def test_unique_name(admin, item):
    r = await admin.post("/equipment", json={"name": item["name"].upper()})
    assert r.status_code == 409


async def test_attach_conflict(admin, resource, item):
    url = f"/resources/{resource['id']}/equipment"
    data = {"equipment_id": item["id"]}
    assert (await admin.post(url, json=data)).status_code == 201
    duplicate = await admin.post(url, json=data)
    assert duplicate.status_code == 409
    assert duplicate.json()["error"]["code"] == "INVALID_STATE"


async def test_filter_and_detach(admin, alice, resource, item):
    url = f"/resources/{resource['id']}/equipment"
    params = {"equipment_id": item["id"]}
    assert (await admin.post(url, json=params)).status_code == 201
    assert (await alice.get("/resources", params=params)).json()["data"] == [resource]
    assert (await admin.delete(f"{url}/{item['id']}")).status_code == 204
    assert (await alice.get("/resources", params=params)).json()["data"] == []


async def test_blank_name(admin):
    assert (await admin.post("/equipment", json={"name": "  "})).status_code == 422


async def test_attach_missing(admin, resource):
    r = await admin.post(
        f"/resources/{resource['id']}/equipment", json={"equipment_id": 999999999}
    )
    assert r.status_code == 404
    assert r.json()["error"]["code"] == "NOT_FOUND"
