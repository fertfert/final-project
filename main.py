import asyncio
from contextlib import asynccontextmanager, suppress
from uuid import uuid4

import httpx
from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from repositories.db import engine, settings
from routers import bookings, core, equipment
from services.accounts import Problem
from services.bookings import sweeper
from services.calendar import Calendar


@asynccontextmanager
async def lifespan(app):
    async with httpx.AsyncClient(
        base_url=settings.calendar_base_url, timeout=httpx.Timeout(1.5, connect=0.7)
    ) as client:
        app.state.calendar = Calendar(client)
        task = asyncio.create_task(sweeper())
        try:
            yield
        finally:
            task.cancel()
            with suppress(asyncio.CancelledError):
                await task
            await engine.dispose()


app = FastAPI(lifespan=lifespan)
app.include_router(bookings.router, prefix="/api/v1")
app.include_router(equipment.router, prefix="/api/v1")
app.include_router(core.router, prefix="/api/v1")


def error(status, code, message, details=None):
    return JSONResponse(
        {
            "error": {
                "code": code,
                "message": message,
                "details": details or [],
                "request_id": uuid4().hex,
            }
        },
        status_code=status,
    )


@app.exception_handler(Problem)
async def business(request, exc):
    status = {
        "AUTH": 401,
        "FORBIDDEN": 403,
        "NOT_FOUND": 404,
        "INVALID_REQUEST": 400,
        "VALIDATION_ERROR": 422,
        "NON_WORKING_DAY": 422,
    }.get(exc.code, 409)
    details = (
        [{"field": exc.field, "issue": "business_rule", "message": exc.message}]
        if exc.field
        else []
    )
    return error(
        status, "FORBIDDEN" if exc.code == "AUTH" else exc.code, exc.message, details
    )


@app.exception_handler(RequestValidationError)
async def validation(request, exc):
    return error(
        422,
        "VALIDATION_ERROR",
        "Проверьте параметры запроса",
        [
            {
                "field": ".".join(map(str, i["loc"][1:])),
                "issue": i["type"],
                "message": i["msg"],
            }
            for i in exc.errors()
        ],
    )


@app.exception_handler(Exception)
async def unexpected(request, exc):
    return error(500, "INTERNAL_ERROR", "Внутренняя ошибка")
