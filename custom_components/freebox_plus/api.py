"""Client minimal de l'API Freebox OS (accès local)."""

from __future__ import annotations

import asyncio
import hashlib
import hmac
import logging
from pathlib import Path
import ssl
from typing import Any

import aiohttp

from .const import APP_ID, APP_NAME, APP_VERSION, DEVICE_NAME

TIMEOUT = aiohttp.ClientTimeout(total=10)
CA_FILE = Path(__file__).with_name("freebox_ca.pem")
_LOGGER = logging.getLogger(__name__)


def _ssl_context() -> ssl.SSLContext:
    """Contexte TLS acceptant les certificats racine de Free."""
    context = ssl.create_default_context()
    context.load_verify_locations(cafile=CA_FILE)
    # Les certificats Freebox ne passent pas le mode strict de Python 3.13
    context.verify_flags &= ~ssl.VERIFY_X509_STRICT
    return context


class FreeboxError(Exception):
    """Erreur de communication ou réponse en échec."""

    def __init__(self, message: str, code: str | None = None) -> None:
        super().__init__(message)
        self.code = code


class FreeboxClient:
    def __init__(
        self,
        session: aiohttp.ClientSession,
        host: str,
        app_token: str | None = None,
    ) -> None:
        self._http = session
        self._host = host
        self._app_token = app_token
        self._base: str | None = None
        self._session_token: str | None = None
        self._lock = asyncio.Lock()
        self._ssl: ssl.SSLContext | None = None
        self.secure = False

    async def _raw(self, method: str, url: str, **kwargs: Any) -> dict:
        if url.startswith("https://"):
            kwargs["ssl"] = self._ssl
        try:
            async with self._http.request(
                method, url, timeout=TIMEOUT, **kwargs
            ) as resp:
                return await resp.json(content_type=None)
        except (aiohttp.ClientError, TimeoutError, ValueError) as err:
            raise FreeboxError(f"Freebox injoignable : {err}") from err

    async def discover(self) -> dict:
        """Lit la version d'API réellement exposée par la box."""
        info = await self._raw("GET", f"http://{self._host}/api_version")
        try:
            major = info["api_version"].split(".")[0]
            path = f"{info['api_base_url']}v{major}/"
        except (KeyError, TypeError, AttributeError) as err:
            raise FreeboxError("Réponse /api_version inattendue") from err
        origin = await self._secure_origin(info)
        self.secure = origin is not None
        if not self.secure:
            _LOGGER.warning("HTTPS indisponible, liaison en HTTP avec la Freebox")
        self._base = f"{origin or f'http://{self._host}'}{path}"
        return info

    async def _secure_origin(self, info: dict) -> str | None:
        """Première adresse HTTPS au certificat valide pour cette box."""
        if self._ssl is None:
            self._ssl = await asyncio.to_thread(_ssl_context)
        origins = [f"https://{self._host}"]
        if info.get("https_available") and info.get("api_domain"):
            origins.append(f"https://{info['api_domain']}:{info.get('https_port')}")
        for origin in origins:
            try:
                answer = await self._raw("GET", f"{origin}/api_version")
            except FreeboxError as err:
                _LOGGER.debug("%s refusé : %s", origin, err)
                continue
            if isinstance(answer, dict) and answer.get("uid") == info.get("uid"):
                return origin
        return None

    async def _send(
        self, method: str, path: str, body: Any = None, token: str | None = None
    ) -> dict:
        if self._base is None:
            await self.discover()
        headers = {"X-Fbx-App-Auth": token} if token else {}
        data = await self._raw(
            method, f"{self._base}{path}", json=body, headers=headers
        )
        if not isinstance(data, dict):
            raise FreeboxError("Réponse inattendue")
        return data

    @staticmethod
    def _result(data: dict) -> Any:
        if not data.get("success"):
            raise FreeboxError(
                data.get("msg", "Échec de la requête"), data.get("error_code")
            )
        return data.get("result")

    async def request_authorization(self) -> tuple[str, int]:
        result = self._result(
            await self._send(
                "POST",
                "login/authorize/",
                {
                    "app_id": APP_ID,
                    "app_name": APP_NAME,
                    "app_version": APP_VERSION,
                    "device_name": DEVICE_NAME,
                },
            )
        )
        self._app_token = result["app_token"]
        return result["app_token"], result["track_id"]

    async def authorization_status(self, track_id: int) -> str:
        data = await self._send("GET", f"login/authorize/{track_id}")
        return self._result(data)["status"]

    async def _open_session(self) -> None:
        challenge = self._result(await self._send("GET", "login/"))["challenge"]
        password = hmac.new(
            self._app_token.encode(), challenge.encode(), hashlib.sha1
        ).hexdigest()
        result = self._result(
            await self._send(
                "POST",
                "login/session/",
                {"app_id": APP_ID, "password": password},
            )
        )
        self._session_token = result["session_token"]

    async def call(self, method: str, path: str, body: Any = None) -> Any:
        """Appel authentifié ; rouvre la session si elle a expiré."""
        async with self._lock:
            if self._session_token is None:
                await self._open_session()
            data = await self._send(method, path, body, self._session_token)
            if data.get("error_code") in ("auth_required", "invalid_session"):
                await self._open_session()
                data = await self._send(method, path, body, self._session_token)
        return self._result(data)
