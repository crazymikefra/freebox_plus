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
        for name in ("binary_sensor", "button", "cover", "media_player", "number", "select", "sensor", "switch"):
            load(name)

    async def test_presence(self):
        """Un capteur par appareil, tous dans le sous-appareil Présence."""
        binary_sensor = load("binary_sensor")
        data = {"lanhost": {"h1": {"mac": "AA", "name": "PC", "active": True}}}
        coord = FakeCoordinator(data)
        added = []
        await binary_sensor.async_setup_entry(None, FakeEntry(coord), lambda e: added.extend(e))
        self.assertEqual(len(added), 1)
        sensor = added[0]
        self.assertEqual((sensor.name, sensor.is_on), ("PC", True))
        self.assertEqual(sensor._attr_device_info["name"], "Freebox Présence")
        self.assertFalse(sensor._attr_entity_registry_enabled_default)
        data["lanhost"]["h1"].update(name="Bureau", active=False)
        self.assertEqual((sensor.name, sensor.is_on), ("Bureau", False))

    async def test_noms_des_appareils(self):
        """Repli : nom principal, autre nom, fabricant, puis adresse MAC."""
        reseau = load("reseau")
        mac = "AA:BB:CC:DD:EE:FF"
        ident = {"type": "mac_address", "id": mac}
        hosts = [
            {"id": "1", "l2ident": ident, "primary_name": "PC", "vendor_name": "V"},
            {"id": "2", "l2ident": ident, "primary_name": "",
             "names": [{"name": ""}, {"name": "nas", "source": "mdns"}]},
            {"id": "3", "l2ident": ident, "names": [], "vendor_name": "Fabricant"},
            {"id": "4", "l2ident": ident, "vendor_name": ""},
        ]
        result = await reseau.RESEAU_FETCHERS["lanhost"](FakeClient({"lan/browser/pub/": hosts}))
        self.assertEqual(
            [result[key]["name"] for key in "1234"],
            ["PC", "nas", "Fabricant (EE:FF)", mac],
        )

    async def test_noms_en_double(self):
        """Seuls les noms en double reçoivent la fin de l'adresse MAC."""
        reseau = load("reseau")
        hosts = [
            {"id": key, "primary_name": name,
             "l2ident": {"type": "mac_address", "id": mac}}
            for key, name, mac in (
                ("1", "Debian", "AA:AA:AA:AA:11:11"),
                ("2", "Debian", "AA:AA:AA:AA:22:22"),
                ("3", "PC", "AA:AA:AA:AA:33:33"),
            )
        ]
        result = await reseau.RESEAU_FETCHERS["lanhost"](FakeClient({"lan/browser/pub/": hosts}))
        self.assertEqual(
            [result[key]["name"] for key in "123"],
            ["Debian (11:11)", "Debian (22:22)", "PC"],
        )

    async def test_nettoyage(self):
        """Seuls les traqueurs et les appareils qui ne sont pas à nous sont retirés."""
        nettoyage = load("nettoyage")
        removed, detached = [], []
        ns = types.SimpleNamespace
        entities = [
            ns(domain="device_tracker", entity_id="device_tracker.a"),
            ns(domain="switch", entity_id="switch.b"),
        ]
        devices = [
            ns(id="main", identifiers={("freebox_plus", "u")}),
            ns(id="mac", identifiers=set()),
            ns(id="autre", identifiers={("hue", "1")}),
        ]
        nettoyage.er.async_get = lambda hass: ns(async_remove=removed.append)
        nettoyage.er.async_entries_for_config_entry = lambda reg, entry_id: entities
        nettoyage.dr.async_get = lambda hass: ns(
            async_update_device=lambda device_id, **kw: detached.append((device_id, kw))
        )
        nettoyage.dr.async_entries_for_config_entry = lambda reg, entry_id: devices
        nettoyage.async_remove_trackers(None, ns(entry_id="e"))
        self.assertEqual(removed, ["device_tracker.a"])
        self.assertEqual(
            detached,
            [("mac", {"remove_config_entry_id": "e"}), ("autre", {"remove_config_entry_id": "e"})],
        )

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


    async def test_appelant_derriere_option(self):
        """Nom et numéro du dernier appel manqué : exposés seulement si l'option est active."""
        sensor = load("sensor")
        data = {"calls": {"calls": {"missed": 1, "last_name": "Alice", "last_number": "0102", "last_time": 5}}}
        for options, attendu in (
            ({}, {"last_time": 5}),
            ({"show_caller": True}, {"last_time": 5, "last_name": "Alice", "last_number": "0102"}),
        ):
            added = []
            coord = FakeCoordinator(data, FakeClient())
            await sensor.async_setup_entry(None, FakeEntry(coord, options), lambda e: added.extend(e))
            calls = [e for e in added if getattr(e, "_module", "") == "calls"][0]
            self.assertEqual(calls.extra_state_attributes, attendu)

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
