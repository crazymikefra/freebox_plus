import types
import unittest
from ha_stubs import load, load_init, install, FakeClient, FakeCoordinator, FakeEntry

# Initialise le stub
install()
from homeassistant.exceptions import Unauthorized

# Charger les modules nécessaires
modules = load("modules")
api = load("api")

# Crée une exception FreeboxError pour les tests
api.FreeboxError("x", "code")

class TestEntities(unittest.IsolatedAsyncioTestCase):
    async def test_groupes_et_modules(self):
        """Vérifie que les groupes et modules sont cohérents."""
        groupes = load("groupes")
        modules = load("modules")
        # Les fetchers non présents dans les groupes doivent être uniquement connection, ftth, rate
        self.assertEqual(set(modules.FETCHERS) - set(groupes.MODULE_GROUPS), {"connection", "ftth", "rate"})
        # Tous les groupes doivent être dans GROUPS
        self.assertTrue(set(groupes.MODULE_GROUPS.values()).issubset(set(groupes.GROUPS)))

    async def test_platforms_load(self):
        """Chaque plateforme doit se charger sans erreur."""
        for name in ("button", "cover", "device_tracker", "media_player", "number", "select", "sensor", "switch"):
            load(name)

    async def test_cover_entity(self):
        """Test du module cover et de ses actions."""
        cover = load("cover")
        data = {"shutter": {12: {"name": "V", "up": 0, "stop": 1, "down": 2, "closed": False}}}
        client = FakeClient()
        coord = FakeCoordinator(data, client)
        added = []
        await cover.async_setup_entry(None, FakeEntry(coord), lambda e: added.extend(e))
        v = added[0]
        # Vérifie les attributs initiaux
        self.assertEqual((v.name, v.is_closed, v.available), ("V", False, True))
        self.assertEqual(v._attr_device_info["name"], "Freebox Domotique")
        # Actions
        await v.async_open_cover()
        await v.async_stop_cover()
        await v.async_close_cover()
        # Vérifie les requêtes envoyées
        expected = [
            ("PUT", "home/endpoints/12/0", {"value": None}),
            ("PUT", "home/endpoints/12/1", {"value": None}),
            ("PUT", "home/endpoints/12/2", {"value": None}),
        ]
        for exp in expected:
            self.assertIn(exp, client.sent)

    async def test_switch_entity(self):
        """Test du module switch et de la mise à jour du nom."""
        switch = load("switch")
        data = {"redir": {1: {"id": 1, "comment": "ancien", "enabled": True}}}
        client = FakeClient()
        coord = FakeCoordinator(data, client)
        added = []
        await switch.async_setup_entry(None, FakeEntry(coord), lambda e: added.extend(e))
        entity = added[0]
        self.assertEqual(entity.name, "Redirection ancien")
        # Modifier le commentaire et vérifier le changement de nom
        data["redir"][1]["comment"] = "nouveau"
        self.assertEqual(entity.name, "Redirection nouveau")

    async def test_actions_guest_access(self):
        """Test du module actions pour la création d'accès invité."""
        actions = load("actions")
        # Préparer un hass fictif
        reg = {}
        client = FakeClient({("PUT_RESULT", "wifi/custom_key/"): {"id": 9}})
        coord = FakeCoordinator({}, client)
        async def get_user(uid):
            return types.SimpleNamespace(is_admin=uid == "admin")
        hass = types.SimpleNamespace(
            services=types.SimpleNamespace(
                async_register=lambda d, n, f, **k: reg.__setitem__(n, (f, k))
            ),
            config_entries=types.SimpleNamespace(async_loaded_entries=lambda d: [types.SimpleNamespace(runtime_data=coord)]),
            auth=types.SimpleNamespace(async_get_user=get_user)
        )
        # Enregistrer les services
        actions.async_register_actions(hass)
        self.assertIn("create_guest_access", reg)
        # Créer un client fictif
        # Appel sans user_id (guest)
        guest = {"description": "t", "hours": 2, "max_users": 1, "full_access": False}
        call = lambda data, user=None: types.SimpleNamespace(data=data, context=types.SimpleNamespace(user_id=user))
        result = await reg["create_guest_access"][0](call(guest))
        self.assertEqual(len(result["key"]), 16)
        self.assertEqual(result["id"], 9)
        # Vérifier que l'accès est net_only lorsqu'aucun user_id
        body = client.sent[-1][2]
        self.assertIn("access_type", body)
        self.assertEqual(body["access_type"], "net_only")
        # Appel avec un utilisateur non admin doit lever Unauthorized
        with self.assertRaises(Unauthorized):
            await reg["create_guest_access"][0](call(guest, "autre"))
        # Aucun appel supplémentaire doit être effectué
        self.assertEqual(len(client.sent), 1)

if __name__ == "__main__":
    unittest.main()
