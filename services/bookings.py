import asyncio
import logging
from datetime import datetime, time, timedelta, timezone

from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from repositories import bookings as repo
from repositories import db

from .accounts import Problem, get_room

MSK = timezone(timedelta(hours=3))


def validate(start, end):
    if start <= datetime.now(MSK):
        raise Problem("VALIDATION_ERROR", "Время начала уже прошло", "starts_at")
    if start.minute % 15 or start.second or start.microsecond:
        raise Problem(
            "VALIDATION_ERROR", "Выберите начало с шагом 15 минут", "starts_at"
        )
    if not timedelta(minutes=15) <= end - start <= timedelta(hours=8):
        raise Problem(
            "VALIDATION_ERROR",
            "Допустимая длительность от 15 минут до 8 часов",
            "ends_at",
        )
    if (end - timedelta(microseconds=1)).date() != start.date():
        raise Problem("VALIDATION_ERROR", "Бронь выходит за границы суток", "ends_at")


def replay(previous, payload):
    if previous.payload != payload:
        raise Problem("IDEMPOTENCY_MISMATCH", "Ключ уже использован с другими данными")
    return previous.result


async def create(uid, key, values, calendar):
    for name in ("starts_at", "ends_at"):
        values[name] = values[name].astimezone(MSK)
    payload = {
        k: v.isoformat() if isinstance(v, datetime) else v for k, v in values.items()
    }
    start, end, rid = values["starts_at"], values["ends_at"], values["resource_id"]
    async with db.transaction() as c:
        previous = await repo.previous(c, uid, key)
        if previous:
            return replay(previous, payload)
        room = await get_room(c, rid)
        if not room.is_active:
            raise Problem("RESOURCE_INACTIVE", "Переговорка недоступна")
    validate(start, end)
    working, stale = await calendar.check(start.date())
    try:
        async with db.transaction() as c:
            await repo.lock(c, uid)
            previous = await repo.previous(c, uid, key)
            if previous:
                return replay(previous, payload)
            validate(start, end)
            if not working:
                raise Problem("NON_WORKING_DAY", "Нерабочий день", "starts_at")
            await repo.expire(c)
            if await repo.occupied(c, rid, start, end):
                raise Problem("SLOT_TAKEN", "Интервал занят")
            if await repo.count_active(c, uid) >= 5:
                raise Problem("BOOKING_LIMIT_REACHED", "Уже есть пять активных броней")
            row = await repo.insert(c, uid, values, stale)
            result = {
                k: v.isoformat() if isinstance(v, datetime) else v
                for k, v in row.items()
            }
            await repo.save(c, uid, key, payload, result)
            return result
    except IntegrityError as exc:
        if exc.orig.sqlstate == "23P01":
            raise Problem("SLOT_TAKEN", "Интервал занят") from exc
        raise


async def detail(uid, bid):
    async with db.transaction() as c:
        row = await repo.get(c, bid)
        if not row or row.user_id != uid:
            raise Problem("NOT_FOUND", "Бронь не найдена")
        return row


async def change(uid, bid, target):
    async with db.transaction() as c:
        await repo.expire(c)
        row = await repo.get(c, bid, True)
        if not row:
            raise Problem("NOT_FOUND", "Бронь не найдена")
        if row.user_id != uid:
            raise Problem("FORBIDDEN", "Только владелец может изменить бронь")
        if row.status == "cancelled" or (
            row.status == "confirmed" and target == "confirmed"
        ):
            raise Problem("INVALID_STATE", "Переход недоступен")
        return await repo.update(c, bid, target)


async def listing(uid, filters, sort, limit, offset):
    if sort not in ("starts_at", "created_at", "-starts_at", "-created_at"):
        raise Problem("INVALID_REQUEST", "Неизвестная сортировка")
    async with db.transaction() as c:
        return await repo.listing(c, uid, filters, sort, limit, offset)


async def availability(rid, day):
    cursor = datetime.combine(day, time.min, MSK)
    end = cursor + timedelta(days=1)
    slots = []
    async with db.transaction() as c:
        room = await get_room(c, rid)
        if room.is_active:
            for start, stop in await repo.occupied(c, rid, cursor, end):
                if cursor < start:
                    slots.append({"starts_at": cursor, "ends_at": start})
                cursor = max(cursor, stop)
            if cursor < end:
                slots.append({"starts_at": cursor, "ends_at": end})
    return {"resource_id": rid, "date": day, "slots": slots}


async def sweeper():
    while True:
        try:
            async with db.transaction() as c:
                await repo.expire(c)
        except (SQLAlchemyError, OSError, TimeoutError):
            logging.getLogger(__name__).exception(
                "Не удалось отменить просроченные брони"
            )
        await asyncio.sleep(5)
