# Upgrade Guide

## Upgrading to 1.0 from 0.x

The client is now async and uses `aiohttp` instead of `requests`.

- Every request method is now a coroutine, so `ecologi.impact("user")` becomes `await ecologi.impact("user")`, and the same for `user_exists()` and `get()`.
- Use the client as an async context manager (`async with Ecologi() as ecologi:`), or call `await ecologi.close()` when you're done, so the session it creates is closed.
- You can pass your own `aiohttp.ClientSession` with `Ecologi(session=session)`. The client never closes a session it was given.
- Network errors and timeouts are now raised as `EcologiException` instead of `requests` exceptions.
- Synchronous code can call the client with `asyncio.run(...)`.
