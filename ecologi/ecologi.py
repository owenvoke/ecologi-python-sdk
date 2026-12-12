from __future__ import annotations

import json
from types import TracebackType
from typing import Any, Self, cast

import aiohttp

from .types import Impact

# Seconds to wait for a connection, and between bytes of the response
TIMEOUT = 10
API_BASE_URI = "https://public.ecologi.com"


class EcologiException(RuntimeError):
    """Unknown error"""


class NotFoundException(EcologiException):
    """Not Found"""


class Ecologi:
    def __init__(
        self,
        base_uri: str = API_BASE_URI,
        timeout: float = TIMEOUT,
        session: aiohttp.ClientSession | None = None,
    ) -> None:
        self.base_uri: str = base_uri
        self.timeout: float = timeout
        self.headers: dict = {}
        self._session: aiohttp.ClientSession | None = session
        self._close_session: bool = False

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        await self.close()

    async def close(self) -> None:
        """Close the session, if this client created it."""
        if self._session is not None and self._close_session:
            await self._session.close()
            self._session = None
            self._close_session = False

    async def user_exists(self, username: str) -> bool:
        try:
            return (await self.impact(username)).get("trees") is not None
        except NotFoundException:
            return False

    async def impact(self, username: str) -> Impact:
        return cast(Impact, await self.get(f"/users/{username}/impact"))

    async def get(self, url: str) -> Any:
        return await self.__request("GET", url)

    def __get_session(self) -> aiohttp.ClientSession:
        if self._session is None:
            self._session = aiohttp.ClientSession()
            self._close_session = True
        return self._session

    async def __request(self, method: str, url: str, params: dict | None = None) -> Any:
        if method != "GET":
            raise RuntimeError("Invalid request method provided")

        timeout = aiohttp.ClientTimeout(
            sock_connect=self.timeout, sock_read=self.timeout
        )

        try:
            async with self.__get_session().request(
                method,
                self.base_uri + url,
                params=params or {},
                headers=self.headers,
                timeout=timeout,
            ) as response:
                body = await response.read()
        except (aiohttp.ClientError, TimeoutError) as error:
            raise EcologiException(str(error) or "Unknown error") from error

        try:
            data = json.loads(body)
        except ValueError as error:
            # Empty or non-JSON body, e.g. an HTML error page from a proxy
            if response.status < 400:
                raise EcologiException(
                    f"Invalid JSON response (HTTP {response.status})"
                ) from error
            data = None

        if not isinstance(data, dict):
            if response.status < 400:
                raise EcologiException(
                    f"Unexpected response body (HTTP {response.status})"
                )
            data = {}

        if response.status == 404:
            raise NotFoundException(data.get("responseCode") or "Not Found")
        if response.status >= 400:
            raise EcologiException(data.get("responseCode") or "Unknown error")
        return data
