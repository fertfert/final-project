import asyncio
import hashlib
import secrets

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError

from repositories import db


class Problem(Exception):
    def __init__(self, code, message, field=None):
        self.code, self.message, self.field = code, message, field


def require_admin(user):
    if not user.admin:
        raise Problem("FORBIDDEN", "Нужны права администратора")


def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()


async def login(name, password):
    async with db.transaction() as c:
        account = await db.account(c, name)
    if account:
        try:
            await asyncio.to_thread(
                PasswordHasher().verify, account.password_hash, password
            )
        except VerifyMismatchError:
            pass
        else:
            token = secrets.token_urlsafe(32)
            async with db.transaction() as c:
                await db.save_token(c, digest(token), account.id)
            return {"access_token": token, "token_type": "bearer"}
    raise Problem("AUTH", "Неверные учётные данные")


async def identify(token):
    async with db.transaction() as c:
        user = await db.principal(c, digest(token))
    if not user:
        raise Problem("AUTH", "Требуется авторизация")
    return user


async def get_room(c, rid):
    room = await db.room(c, rid)
    if not room:
        raise Problem("NOT_FOUND", "Переговорка не найдена")
    return room


async def detail(rid):
    async with db.transaction() as c:
        return await get_room(c, rid)


async def rooms(active, limit, offset, equipment_id):
    async with db.transaction() as c:
        return await db.rooms(c, active, limit, offset, equipment_id)


async def create(user, values):
    require_admin(user)
    async with db.transaction() as c:
        return await db.add_room(c, values)


async def health():
    async with db.transaction() as c:
        await db.one(c, "SELECT 1")
    return {"status": "ok"}
