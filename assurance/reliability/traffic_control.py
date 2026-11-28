import asyncio
import os
import time

from fastapi.responses import JSONResponse


class TrafficControlMiddleware:

    def __init__(self, app):
        self.app = app

        self.max_concurrent = int(
            os.getenv("ASSURANCE_MAX_CONCURRENT", "32")
        )

        self.queue_timeout = float(
            os.getenv("ASSURANCE_QUEUE_TIMEOUT", "5")
        )

        self.semaphore = asyncio.Semaphore(
            self.max_concurrent
        )

        self.active = 0
        self.peak_active = 0
        self.accepted = 0
        self.rejected = 0

    async def __call__(self, scope, receive, send):

        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        start = time.monotonic()

        try:
            await asyncio.wait_for(
                self.semaphore.acquire(),
                timeout=self.queue_timeout
            )

        except asyncio.TimeoutError:

            self.rejected += 1

            response = JSONResponse(
                status_code=503,
                content={
                    "status": "OVERLOADED",
                    "message": "Server busy. Retry later."
                },
                headers={"Retry-After": "2"}
            )

            await response(scope, receive, send)
            return

        self.active += 1
        self.accepted += 1

        self.peak_active = max(
            self.peak_active,
            self.active
        )

        queue_time = round(
            (time.monotonic() - start) * 1000, 2
        )

        async def send_response(message):

            if message["type"] == "http.response.start":

                headers = list(
                    message.get("headers", [])
                )

                headers.append((
                    b"x-queue-time-ms",
                    str(queue_time).encode("ascii")
                ))

                message["headers"] = headers

            await send(message)

        try:
            await self.app(
                scope,
                receive,
                send_response
            )

        finally:
            self.active -= 1
            self.semaphore.release()

