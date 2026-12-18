"""Retour du 17/12/2026, tâche A : test anti-fuite du réglage multi-versions (etape6.py).

1. Aucun pli ne contient la version de test, ni en entraînement ni en validation, et chaque pli n'entraîne que sur
   des versions antérieures à sa version de validation (huit projets).
2. etape6.load() ne lit jamais le fichier PROMISE de la version de test (espion sur pandas.read_csv) et la table
   renvoyée ne contient aucune ligne de la version de test.
3. Les masques d'entraînement et de validation des plis sont disjoints et ne couvrent que des versions de validation.
"""
import sys, unittest
from pathlib import Path
from unittest import mock

KIT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KIT))


class TestEtape6Folds(unittest.TestCase):
    def test_folds_exclude_test_release(self):
        import etape6 as E
        for p, V in E.RE.VERS_OF.items():
            F = E.folds(p)
            self.assertTrue(F, p)
            for tr, va in F:
                self.assertNotIn(V[-1], tr, p); self.assertNotEqual(va, V[-1], p)
                self.assertTrue(all(V.index(v) < V.index(va) for v in tr), p)
            self.assertTrue(E.check_no_leak(p))

    def test_two_folds_on_development_projects(self):
        import etape6 as E
        self.assertEqual(E.folds('ant'), [(['1.3', '1.4'], '1.5'), (['1.3', '1.4', '1.5'], '1.6')])
        self.assertEqual(E.folds('camel'), [(['1.0'], '1.2'), (['1.0', '1.2'], '1.4')])


class TestEtape6NeverReadsTest(unittest.TestCase):
    def test_load_never_opens_test_release(self):
        import pandas as pd
        import etape6 as E
        for p in ('ant', 'camel'):
            test = E.RE.VERS_OF[p][-1]; opened = []; real = pd.read_csv

            def spy(path, *a, **k):
                opened.append(str(path)); return real(path, *a, **k)
            with mock.patch.object(pd, 'read_csv', spy), mock.patch.object(E.pd, 'read_csv', spy), \
                    mock.patch.object(E.RE.pd, 'read_csv', spy):
                d = E.load(p)
            self.assertFalse([o for o in opened if o.endswith(f'{p}-{test}.csv')], f'{p}: test CSV opened')
            self.assertNotIn(test, set(d.version), p)
            self.assertEqual(E.RE.VERS_OF[p][-1], test, 'VERS_OF must be restored')
            for tr, va, v in E.fold_masks(p, d):
                self.assertFalse((tr & va).any(), p)
                self.assertTrue(set(d.version[tr | va]) <= set(E.RE.VERS_OF[p][:-1]), p)


if __name__ == '__main__':
    unittest.main()
