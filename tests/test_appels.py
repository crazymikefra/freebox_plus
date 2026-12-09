import unittest
from ha_stubs import load, install

install()
appels = load("appels")


class TestAppels(unittest.TestCase):
    def test_premier_passage_fixe_la_base(self):
        neufs, dernier = appels.nouveaux_appels([{"id": 5}, {"id": 9}], None)
        self.assertEqual(neufs, [])
        self.assertEqual(dernier, 9)

    def test_nouvel_appel_signale_une_fois(self):
        log = [{"id": 9}, {"id": 12, "type": "missed"}]
        neufs, dernier = appels.nouveaux_appels(log, 9)
        self.assertEqual([c["id"] for c in neufs], [12])
        self.assertEqual(dernier, 12)
        neufs, dernier = appels.nouveaux_appels(log, dernier)
        self.assertEqual(neufs, [])

    def test_journal_vide(self):
        self.assertEqual(appels.nouveaux_appels([], None), ([], None))
        self.assertEqual(appels.nouveaux_appels([], 7), ([], 7))
