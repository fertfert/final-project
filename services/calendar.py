import asyncio
import random
from time import monotonic
from weakref import WeakValueDictionary

import httpx


class Calendar:
    def __init__(self, client):
        self.client = client
        self.cache = {}
        self.locks = WeakValueDictionary()

    async def check(self, day):
        async with self.locks.setdefault(day, asyncio.Lock()):
            cached = self.cache.get(day)
            if cached and monotonic() < cached[2]:
                return cached[:2]
            for attempt in range(3):
                try:
                    response = await self.client.get(day.strftime("%Y%m%d"))
                except (
                    httpx.TimeoutException,
                    httpx.NetworkError,
                    httpx.RemoteProtocolError,
                ):
                    pass
                except httpx.HTTPError:
                    break
                else:
                    value = response.text.strip()
                    if response.is_success and value in ("0", "1"):
                        self.cache[day] = (value == "0", False, float("inf"))
                        return self.cache[day][:2]
                    if not response.is_server_error:
                        break
                if attempt < 2:
                    await asyncio.sleep(0.1 * 2**attempt + random.uniform(0, 0.05))
            self.cache[day] = (day.weekday() < 5, True, monotonic() + 10)
            return self.cache[day][:2]
