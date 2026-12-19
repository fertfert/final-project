import json

from sqlalchemy import text

from .db import one, page


async def lock(c, uid):
    await one(c, "SELECT id FROM users WHERE id=:uid FOR UPDATE", uid=uid)


async def previous(c, uid, key):
    return await one(
        c,
        "SELECT payload,result FROM attempts WHERE user_id=:uid AND key=:key",
        uid=uid,
        key=key,
    )


async def save(c, uid, key, payload, result):
    await c.execute(
        text("INSERT INTO attempts VALUES(:uid,:key,:payload,:result)"),
        {
            "uid": uid,
            "key": key,
            "payload": json.dumps(payload),
            "result": json.dumps(result),
        },
    )


async def expire(c):
    await c.execute(
        text("""UPDATE bookings SET status='cancelled'
        WHERE status='pending' AND created_at <= now()-interval '15 minutes'""")
    )


async def count_active(c, uid):
    return await c.scalar(
        text(
            "SELECT count(*) FROM bookings WHERE user_id=:uid AND status!='cancelled' AND ends_at>now()"
        ),
        {"uid": uid},
    )


async def occupied(c, rid, start, end):
    result = await c.execute(
        text("""SELECT starts_at,ends_at FROM bookings WHERE resource_id=:rid
        AND status!='cancelled' AND starts_at<:end AND ends_at>:start ORDER BY starts_at"""),
        {"rid": rid, "start": start, "end": end},
    )
    return result.all()


async def insert(c, uid, values, stale):
    return await one(
        c,
        """INSERT INTO bookings(user_id,resource_id,starts_at,ends_at,comment,calendar_data_stale)
    VALUES(:uid,:resource_id,:starts_at,:ends_at,:comment,:stale) RETURNING *""",
        uid=uid,
        stale=stale,
        **values,
    )


async def get(c, bid, lock_row=False):
    return await one(
        c,
        "SELECT * FROM bookings WHERE id=:bid" + (" FOR UPDATE" if lock_row else ""),
        bid=bid,
    )


async def update(c, bid, state):
    return await one(
        c,
        "UPDATE bookings SET status=:state WHERE id=:bid RETURNING *",
        bid=bid,
        state=state,
    )


async def listing(c, uid, filters, sort, limit, offset):
    params = {"uid": uid}
    query = "SELECT * FROM bookings WHERE user_id=:uid"
    for key, expression in {
        "resource_id": "resource_id=",
        "status": "status=",
        "lower": "starts_at>=",
        "upper": "starts_at<",
    }.items():
        if filters[key] is not None:
            query += f" AND {expression}:{key}"
            params[key] = filters[key]
    field = {"starts_at": "starts_at", "created_at": "created_at"}[
        sort.removeprefix("-")
    ]
    order = field + (" DESC" if sort.startswith("-") else "") + ",id"
    return await page(c, query, params, order, limit, offset)
