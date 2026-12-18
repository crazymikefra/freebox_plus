import types
import unittest
from unittest.mock import patch
from ha_stubs import load, load_init, install, FakeClient, FakeCoordinator, FakeEntry

# Initialise le stub
install()

# Charger les modules
modules = load("modules")
api = load("api")
medias = load("medias")
reseau = load("reseau")
domotique = load("domotique")
officiel = load("officiel")

class TestModules(unittest.IsolatedAsyncioTestCase):
    async def test_fetch_all_filters_exceptions(self):
        """fetch_all doit ignorer les fetchers qui lèvent KeyError ou TypeError."""
        # Un fetcher qui lève KeyError
        async def bad_key(*args, **kwargs):
            raise KeyError("bad")
        # Un fetcher qui lève TypeError
        async def bad_type(*args, **kwargs):
            raise TypeError("bad")
        # Un fetcher normal
        async def good(*args, **kwargs):
            return {"ok": True}
        with patch.dict(modules.FETCHERS, {"bad_key": bad_key, "bad_type": bad_type, "good": good}, clear=True):
            result = await modules.fetch_all(None, set())
            # Le résultat doit contenir uniquement le fetcher good
            self.assertIn("good", result)
            self.assertNotIn("bad_key", result)
            self.assertNotIn("bad_type", result)

    async def test_fetch_all_propagates_invalid_token(self):
        """fetch_all doit propager une FreeboxError avec code "invalid_token"."""
        async def bad_token(*args, **kwargs):
            raise api.FreeboxError("x", "invalid_token")
        with patch.dict(modules.FETCHERS, {"bad_token": bad_token}, clear=True):
            with self.assertRaises(api.FreeboxError) as cm:
                await modules.fetch_all(None, set())
            self.assertEqual(cm.exception.code, "invalid_token")

    async def test_players_filters(self):
        """_players doit retourner uniquement la clé 11."""
        client = FakeClient({"player": [{"device_name": "A"}, {"id": 11, "device_name": "B"}]})
        result = await medias._players(client)
        self.assertEqual(set(result.keys()), {11})

    async def test_set_pause_put(self):
        """set_pause doit envoyer un PUT avec le bon corps."""
        client = FakeClient({"network_control/3": {"profile_id": 3, "macs": ["AA"], "override": False, "override_mode": "allowed", "hosts": ["x"]}})
        await reseau.set_pause(client, 3, True)
        # Vérifier qu'un PUT a été envoyé
        self.assertTrue(any(m[0] == "PUT" and m[1] == "network_control/3" for m in client.sent))
        # Vérifier le corps du PUT
        for method, path, body in client.sent:
            if method == "PUT" and path == "network_control/3":
                expected_body = {"profile_id": 3, "macs": ["AA"], "override": True, "override_mode": "denied", "override_until": 0}
                self.assertEqual(body, expected_body)

    async def test_shutters_filter(self):
        """_shutters doit garder uniquement le volet complet et ne pas afficher SECRET."""
        nodes = [
            {
                "category": "basic_shutter",
                "show_endpoints": [{"id": 0, "name": "up"}, {"id": 1, "name": "stop"}, {"id": 2, "name": "down"}],
                "props": {"Key": "SECRET"},
                "id": 42,
            },
            {"category": "camera", "id": 99},
        ]
        client = FakeClient({"home/nodes": nodes})
        result = await domotique._shutters(client)
        # Seul le volet doit être présent
        self.assertEqual(list(result), [42])
        # SECRET ne doit pas apparaître dans la représentation
        self.assertNotIn("SECRET", repr(result))

    async def test_officiel_calls_and_voicemail(self):
        """_calls garde l'appelant en mémoire seulement ; _voicemail ne garde aucun numéro."""
        # Simuler des logs de appels avec numéros
        calls_log = [
            {"type": "missed", "new": True, "name": "A", "number": "SECRET", "datetime": 1},
        ]
        voicemail_log = [
            {"read": False, "phone_number": "SECRET", "date": 2, "duration": 8},
            {"read": True},
        ]
        client = FakeClient({"call/log/": calls_log, "call/voicemail/": voicemail_log})
        calls = await officiel._calls(client)
        v = await officiel._voicemail(client)
        # Vérifier le compte de voicemail
        self.assertEqual(calls["calls"]["missed"], 1)
        self.assertEqual(calls["calls"]["last_number"], "SECRET")
        self.assertEqual(v["voicemail"]["unread"], 1)
        self.assertNotIn("SECRET", repr(v))

    async def test_fetch_all_garde_la_valeur_sur_erreur_interne(self):
        """Une erreur interne passagère garde la dernière valeur du module."""
        async def instable(client):
            raise api.FreeboxError("x", "internal_error")
        with patch.dict(modules.FETCHERS, {"m": instable}, clear=True):
            result = await modules.fetch_all(None, set(), {"m": {"v": 1}})
            self.assertEqual(result, {"m": {"v": 1}})
            # Sans valeur connue, le module reste écarté
            with self.assertRaises(api.FreeboxError):
                await modules.fetch_all(None, set(), {})

    async def test_fetch_all_autre_erreur_ecarte_le_module(self):
        async def refuse(client):
            raise api.FreeboxError("x", "denied")
        async def bon(client):
            return {"ok": 1}
        with patch.dict(modules.FETCHERS, {"m": refuse, "b": bon}, clear=True):
            result = await modules.fetch_all(None, set(), {"m": {"v": 1}})
            self.assertNotIn("m", result)
            self.assertIn("b", result)


if __name__ == "__main__":
    unittest.main()
