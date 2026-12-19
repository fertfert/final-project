import asyncio
import random

import httpx


class Calendar:
    def __init__(self, client):
        self.client = client
        self.cache = {}
        self.locks = [asyncio.Lock() for _ in range(64)]

    async def check(self, day):
        async with self.locks[day.toordinal() % 64]:
            if day in self.cache:
                return self.cache[day], False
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
                        self.cache[day] = value == "0"
                        return self.cache[day], False
                    if not response.is_server_error:
                        break
                if attempt < 2:
                    await asyncio.sleep(0.1 * 2**attempt + random.uniform(0, 0.05))
            return day.weekday() < 5, True
