import asyncio

import pytest

from tests.acceptance.conftest import idem, slot

pytestmark = pytest.mark.asyncio


async def test_midnight_end(alice, resource):
    r = await alice.post("/bookings", json=slot(resource["id"], 23), headers=idem())
    assert r.status_code == 201


async def test_cross_midnight(alice, resource):
    r = await alice.post("/bookings", json=slot(resource["id"], 23, 75), headers=idem())
    assert r.status_code == 422


async def test_replay_after_cancel(alice, anon, booking_payload):
    key = idem()
    first = await alice.post("/bookings", json=booking_payload, headers=key)
    assert first.status_code == 201
    await alice.post(f"/bookings/{first.json()['id']}/cancel")
    replay = await anon.post(
        "/bookings",
        json=booking_payload,
        headers={**key, "Authorization": alice.headers["Authorization"]},
    )
    assert replay.json() == first.json()


async def test_parallel_quota(alice, resource):
    responses = await asyncio.gather(
        *(
            alice.post("/bookings", json=slot(resource["id"], h), headers=idem())
            for h in range(8, 14)
        )
    )
    assert sorted(r.status_code for r in responses) == [201] * 5 + [409]


async def test_private_read(alice, bob, booking_payload):
    created = await alice.post("/bookings", json=booking_payload, headers=idem())
    assert created.status_code == 201
    assert (await bob.get(f"/bookings/{created.json()['id']}")).status_code == 404


async def test_concurrent_slow_calendar(alice, calendar, calendar_booking_payload):
    import time
    from datetime import datetime

    await calendar("slow")
    day = datetime.fromisoformat(calendar_booking_payload["starts_at"]).date()
    started = time.monotonic()
    responses = await asyncio.gather(
        *(
            alice.post(
                "/bookings",
                headers=idem(),
                json=slot(calendar_booking_payload["resource_id"], hour=h, day=day),
            )
            for h in range(9, 13)
        )
    )
    assert time.monotonic() - started < 15
    assert all(
        r.status_code == 201 and r.json()["calendar_data_stale"] for r in responses
    )
