from pydantic_settings import BaseSettings
from sqlalchemy import URL, text
from sqlalchemy.ext.asyncio import create_async_engine


class Settings(BaseSettings):
    postgres_password: str
    calendar_base_url: str = "https://isdayoff.ru"


settings = Settings()
engine = create_async_engine(
    URL.create(
        "postgresql+asyncpg",
        username="booking",
        password=settings.postgres_password,
        host="db",
        database="booking",
    )
)
transaction = engine.begin


async def one(conn, sql, **params):
    return (await conn.execute(text(sql), params)).mappings().first()


async def page(conn, query, params, order, limit, offset):
    limit = min(limit, 100)
    total = await conn.scalar(text("SELECT count(*) FROM (" + query + ") q"), params)
    rows = await conn.execute(
        text(query + " ORDER BY " + order + " LIMIT :limit OFFSET :offset"),
        dict(params, limit=limit, offset=offset),
    )
    return {
        "data": rows.mappings().all(),
        "pagination": {
            "total": total,
            "limit": limit,
            "offset": offset,
            "has_more": offset + limit < total,
        },
    }


async def rooms(c, active, limit, offset, equipment_id):
    query = "SELECT * FROM resources"
    params = {}
    if active is not None:
        query += " WHERE is_active=:active"
        params["active"] = active
    if equipment_id is not None:
        query += " AND " if params else " WHERE "
        query += (
            "id IN (SELECT resource_id FROM room_equipment WHERE equipment_id=:eid)"
        )
        params["eid"] = equipment_id
    return await page(c, query, params, "id", limit, offset)


async def room(c, rid):
    return await one(c, "SELECT * FROM resources WHERE id=:id", id=rid)


async def add_room(c, values):
    return await one(
        c,
        "INSERT INTO resources(name,capacity,is_active) VALUES(:name,:capacity,:is_active) RETURNING *",
        **values,
    )


async def account(c, name):
    return await one(c, "SELECT * FROM users WHERE username=:name", name=name)


async def save_token(c, digest, uid):
    await c.execute(
        text("INSERT INTO tokens(digest,user_id) VALUES(:digest,:uid)"),
        {"digest": digest, "uid": uid},
    )


async def principal(c, digest):
    return await one(
        c,
        "SELECT id,admin FROM users JOIN tokens ON user_id=id WHERE digest=:digest AND expires>now()",
        digest=digest,
    )
