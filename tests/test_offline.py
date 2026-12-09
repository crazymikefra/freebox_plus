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
modules = importlib.import_module("fp.modules")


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
        self.https = True

    def request(self, method, url, json=None, headers=None, **kw):
        if url.startswith("https") and not self.https:
            raise fake.ClientError("TLS refusé")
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
    failed = set()

    # La fausse box ne connaît que les redirections : les autres modules
    # échouent sans bloquer l'ensemble.
    data = await modules.fetch_all(client, failed)
    assert list(data) == ["redir"] and "vm" in failed

    await modules.SWITCHES["redir"].set(client, 1, False)
    assert box.rule["enabled"] is False
    box.token = "expired"
    await modules.fetch_all(client, failed)
    assert box.logins == 2

    # Chemins et corps envoyés par chaque commande
    sent = []

    class Recorder:
        async def call(self, *args):
            sent.append(args)

    for key in ("dmz", "vpn", "vm"):
        await modules.SWITCHES[key].set(Recorder(), 3, False)
    assert sent == [
        ("PUT", "fw/dmz/", {"enabled": False}),
        ("PUT", "vpn/3/config/", {"enabled": False}),
        ("POST", "vm/3/powerbutton"),
    ]

    # Radio : la commande vise le point d'accès (phy_id) et non le réseau
    sent.clear()

    class RadioRecorder:
        async def call(self, *args):
            sent.append(args)
            return {"phy_id": 10} if args[0] == "GET" else None

    await modules.SWITCHES["wifi"].set(RadioRecorder(), "AA:BB", False)
    assert sent == [
        ("GET", "wifi/bss/AA:BB"),
        ("PUT", "wifi/ap/10", {"config": {"enabled": False}}),
    ]

    # État d'une radio : celui du point d'accès, sinon celui du réseau
    wifi_on = modules.SWITCHES["wifi"].is_on
    assert wifi_on({"ap_enabled": False, "config": {"enabled": True}}) is False
    assert wifi_on({"config": {"enabled": True}}) is True

    class AccesClient:
        async def call(self, method, path, body=None):
            if path == "wifi/bss/":
                return [{"id": "AA", "phy_id": 0, "config": {"enabled": True}},
                        {"id": "BB", "phy_id": 30, "config": {"enabled": True}}]
            return [{"id": 0, "config": {"enabled": False}, "status": {"state": "disabled"}}]

    radios = await modules._wifi(AccesClient())
    assert radios["AA"]["ap_enabled"] is False
    assert "ap_enabled" not in radios["BB"]
    assert "status" not in repr(radios)
    assert client.secure
    plain = Box()
    plain.https = False
    fallback = api.FreeboxClient(plain, "box", "tok")
    await fallback.discover()
    assert not fallback.secure

    status = {"sfp_has_power_report": True, "sfp_pwr_rx": -1850}
    assert modules.optical_power(status, "sfp_pwr_rx") == -18.5
    assert modules.optical_power({}, "sfp_pwr_rx") is None
    print("OK")


asyncio.run(main())
