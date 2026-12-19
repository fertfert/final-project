from sqlalchemy import text

from .db import one


async def catalog(c):
    return (
        (await c.execute(text("SELECT id,name FROM equipment ORDER BY id")))
        .mappings()
        .all()
    )


async def create(c, name):
    return await one(
        c,
        "INSERT INTO equipment(name,normalized) VALUES(:name,:norm) ON CONFLICT DO NOTHING RETURNING id,name",
        name=name,
        norm=name.casefold(),
    )


async def exists(c, eid):
    return await one(c, "SELECT id FROM equipment WHERE id=:eid", eid=eid)


async def attach(c, rid, eid):
    return await one(
        c,
        "INSERT INTO room_equipment VALUES(:rid,:eid) ON CONFLICT DO NOTHING RETURNING *",
        rid=rid,
        eid=eid,
    )


async def detach(c, rid, eid):
    return await one(
        c,
        "DELETE FROM room_equipment WHERE resource_id=:rid AND equipment_id=:eid RETURNING *",
        rid=rid,
        eid=eid,
    )
