"""Teste la logique du client sans aiohttp (fausse session HTTP)."""

import asyncio
import hashlib
import hmac
import importlib
import sys
import types
from pathlib import Path

fake = types.ModuleType("aiohttp")
fake.ClientTimeout = lambda **kw: None
fake.ClientError = type("ClientError", (Exception,), {})
fake.ClientSession = object
sys.modules["aiohttp"] = fake

pkg = types.ModuleType("fp")
pkg.__path__ = [str(Path(__file__).parents[1] / "custom_components" / "freebox_plus")]
sys.modules["fp"] = pkg
api = importlib.import_module("fp.api")


class Response:
    def __init__(self, data):
        self.data = data

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return False

    async def json(self, **kw):
        return self.data


class Box:
    def __init__(self):
        self.rule = {"id": 1, "enabled": True}
        self.token = None
        self.logins = 0

    def request(self, method, url, json=None, headers=None, **kw):
        path = url.split("box", 1)[1]
        ok = lambda r: Response({"success": True, "result": r})
        if path == "/api_version":
            return Response({"api_version": "15.0", "api_base_url": "/api/"})
        if path == "/api/v15/login/":
            return ok({"challenge": "abc"})
        if path == "/api/v15/login/session/":
            expected = hmac.new(b"tok", b"abc", hashlib.sha1).hexdigest()
            assert json["password"] == expected
            self.logins += 1
            self.token = f"s{self.logins}"
            return ok({"session_token": self.token})
        if headers.get("X-Fbx-App-Auth") != self.token:
            return Response({"success": False, "error_code": "auth_required"})
        if path == "/api/v15/fw/redir/":
            return ok([self.rule])
        if path == "/api/v15/fw/redir/1" and method == "PUT":
            self.rule.update(json)
            return ok(self.rule)
        return Response({"success": False, "error_code": "noent"})


async def main():
    box = Box()
    client = api.FreeboxClient(box, "box", "tok")
    assert (await client.port_forwardings())[0]["enabled"] is True
    await client.set_port_forwarding(1, False)
    assert box.rule["enabled"] is False
    box.token = "expired"
    await client.port_forwardings()
    assert box.logins == 2
    try:
        await client.call("GET", "nope")
    except api.FreeboxError as err:
        assert err.code == "noent"
    else:
        raise AssertionError("erreur attendue")
    print("OK")


asyncio.run(main())
