import types
import unittest
from unittest.mock import patch
from ha_stubs import load, load_init, install, FakeClient, FakeCoordinator, FakeEntry, AbortFlow

# Initialise le stub
install()

# Charger les modules
modules = load("modules")
api = load("api")

# Importer les exceptions Home Assistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import UpdateFailed

# Charger init et config_flow
init = load_init()
flow = load("config_flow")

class TestAuth(unittest.IsolatedAsyncioTestCase):
    async def test_coordinator_errors(self):
        """Test que le coordinateur lève les bonnes erreurs."""
        class ErrorClient(FakeClient):
            def __init__(self, code):
                self.code = code
            async def call(self, method, path, body=None):
                raise api.FreeboxError("x", self.code)

        for code, expected in (
            ("invalid_token", ConfigEntryAuthFailed),
            ("insufficient_rights", UpdateFailed),
            (None, UpdateFailed),
        ):
            c = init.FreeboxCoordinator.__new__(init.FreeboxCoordinator)
            c._failed = set()
            c.data = None
            c.client = ErrorClient(code)
            with self.assertRaises(expected):
                await c._async_update_data()

    async def test_reauth_flow(self):
        """Test le parcours de ré-authentification."""
        class Box:
            uid = "box1"
            status = "granted"

            def __init__(self, *a):
                pass

            async def discover(self):
                return {"uid": Box.uid}

            async def request_authorization(self):
                return ("NEW", 1)

            async def authorization_status(self, t):
                return Box.status

        with patch.object(flow, "FreeboxClient", Box):
            f = flow.FreeboxPlusConfigFlow()
            f.source = "reauth"
            self.assertEqual(await f.async_step_reauth({"host": "h"}), ("form", "reauth_confirm", {}))
            self.assertEqual(await f.async_step_reauth_confirm({}), ("form", "link", {}))
            Box.status = "pending"
            self.assertEqual((await f.async_step_link({}))[2], {"base": "pending"})
            Box.status = "granted"
            self.assertEqual(await f.async_step_link({}), ("reauth", "entry", {"app_token": "NEW"}))
            Box.uid = "autre"
            with self.assertRaises(AbortFlow) as cm:
                await f.async_step_reauth_confirm({})
            self.assertEqual(str(cm.exception), "wrong_device")
            Box.uid = "box1"
            g = flow.FreeboxPlusConfigFlow()
            await g.async_step_user({"host": "h"})
            self.assertEqual((await g.async_step_link({}))[0], "create")

if __name__ == "__main__":
    unittest.main()
