import asyncio
from collections.abc import AsyncIterator

import aiohttp
import pytest
from aiohttp import web
from aiohttp.test_utils import TestServer

from ecologi import Ecologi, EcologiException, NotFoundException
from ecologi.ecologi import TIMEOUT


async def impact(request: web.Request) -> web.Response:
    username = request.match_info["username"]
    if username == "owenvoke":
        return web.json_response({"trees": 1733, "carbonOffset": 41.05})
    if username == "broken":
        return web.json_response({}, status=500)
    if username == "proxy-error":
        return web.Response(
            text="<html><body>502 Bad Gateway</body></html>",
            status=502,
            content_type="text/html",
        )
    if username == "proxy-not-found":
        return web.Response(
            text="<h1>Not Found</h1>", status=404, content_type="text/html"
        )
    if username == "empty-error":
        return web.Response(status=503)
    if username == "list-error":
        return web.json_response(["unexpected"], status=500)
    if username == "html-ok":
        return web.Response(text="<html></html>", content_type="text/html")
    if username == "list-ok":
        return web.json_response([{"trees": 1}])
    if username == "null-ok":
        return web.json_response(None)
    if username == "empty-ok":
        return web.Response(status=200)
    if username == "slow":
        await asyncio.sleep(1)
        return web.json_response({"trees": 1})
    return web.json_response({"responseCode": "Not Found Exception"}, status=404)


@pytest.fixture
async def base_uri() -> AsyncIterator[str]:
    app = web.Application()
    app.router.add_get("/users/{username}/impact", impact)
    server = TestServer(app)
    await server.start_server()
    yield str(server.make_url("")).rstrip("/")
    await server.close()


async def test_me(base_uri: str):
    async with Ecologi(base_uri=base_uri) as ecologi:
        impact = await ecologi.impact("owenvoke")

    assert type(impact) == dict
    assert impact.get("trees") == 1733
    assert impact.get("carbonOffset") == 41.05


async def test_authenticated(base_uri: str):
    async with Ecologi(base_uri=base_uri) as ecologi:
        user_exists = await ecologi.user_exists("owenvoke")

    assert type(user_exists) == bool
    assert user_exists is True


async def test_not_authenticated(base_uri: str):
    async with Ecologi(base_uri=base_uri) as ecologi:
        me = await ecologi.user_exists("non-existant-user")

    assert type(me) == bool
    assert me is False


async def test_server_error_raises(base_uri: str):
    async with Ecologi(base_uri=base_uri) as ecologi:
        with pytest.raises(EcologiException, match="Unknown error"):
            await ecologi.impact("broken")


@pytest.mark.parametrize(
    "username",
    [
        "proxy-error",
        "empty-error",
        "list-error",
        "html-ok",
        "empty-ok",
        "list-ok",
        "null-ok",
    ],
)
async def test_invalid_response_body_raises(base_uri: str, username: str):
    async with Ecologi(base_uri=base_uri) as ecologi:
        with pytest.raises(EcologiException):
            await ecologi.impact(username)


async def test_non_json_not_found_raises_not_found(base_uri: str):
    async with Ecologi(base_uri=base_uri) as ecologi:
        with pytest.raises(NotFoundException, match="Not Found"):
            await ecologi.impact("proxy-not-found")
        assert await ecologi.user_exists("proxy-not-found") is False


async def test_connection_error_raises():
    # Nothing listens on port 1, so the connection is refused
    async with Ecologi(base_uri="http://127.0.0.1:1") as ecologi:
        with pytest.raises(EcologiException):
            await ecologi.impact("owenvoke")


async def test_requests_time_out(base_uri: str):
    assert Ecologi().timeout == TIMEOUT == 10

    async with Ecologi(base_uri=base_uri, timeout=0.1) as ecologi:
        with pytest.raises(EcologiException):
            await ecologi.impact("slow")


async def test_injected_session_is_used_and_not_closed(base_uri: str):
    async with aiohttp.ClientSession() as session:
        async with Ecologi(base_uri=base_uri, session=session) as ecologi:
            await ecologi.impact("owenvoke")
            assert ecologi._session is session

        assert not session.closed


async def test_own_session_is_closed(base_uri: str):
    ecologi = Ecologi(base_uri=base_uri)
    await ecologi.impact("owenvoke")
    session = ecologi._session
    assert session is not None

    await ecologi.close()
    assert session.closed
