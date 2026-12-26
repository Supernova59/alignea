import numpy as np
import pytest

from core.vue_dotplot import Vue, graduations


def test_vue_entiere():
    v = Vue(1000, 500, 400, 400)            # 2,5 positions par pixel, dictées par A
    assert v.entiere and v.echelle == 2.5 and v.etendue == (0.5, 1000.5, 0.5, 500.5)
    assert v.boite == (0, 100, 400, 200)    # centrée en hauteur
    assert v.case(0, 100) == (1, 1) and v.case(399.9, 299.9) == (1000, 500)
    assert v.case(200, 99) is None and v.case(200, 301) is None


def test_zoom_sur_le_pointeur():
    v = Vue(1000, 1000, 500, 500)
    x, y = v.vers_positions(120, 330)
    v.zoomer(4, 120, 330)
    assert v.echelle == 0.5 and np.allclose(v.vers_positions(120, 330), (x, y))
    assert np.allclose(v.vers_pixels(x, y), (120, 330))
    v.zoomer(1 / 100)
    assert v.entiere and v.etendue == (0.5, 1000.5, 0.5, 1000.5)


@pytest.mark.parametrize("graine", range(20))
def test_toujours_dans_les_bornes_et_a_la_meme_echelle(graine):
    r = np.random.default_rng(graine)
    n, m = (int(x) for x in r.integers(1, 20_000, 2))
    v = Vue(n, m, *r.integers(1, 900, 2))
    for _ in range(200):
        px, py = r.uniform(-50, 950, 2)
        action = r.integers(5)
        if action == 0:
            v.zoomer(r.choice([0.3, 0.8, 1.25, 3]), px, py)
        elif action == 1:
            v.deplacer(*r.uniform(-900, 900, 2))
        elif action == 2:
            v.redimensionner(*r.integers(1, 900, 2))
        elif action == 3:
            v.montrer(*r.integers(1, n + 1, 2), *r.integers(1, m + 1, 2))
        else:
            v.suivre(int(r.integers(1, n + 1)), int(r.integers(1, m + 1)))
        x0, x1, y0, y1 = v.etendue
        assert 0.5 - 1e-6 <= x0 < x1 <= n + 0.5 + 1e-6 and 0.5 - 1e-6 <= y0 < y1 <= m + 0.5 + 1e-6
        b = v.boite
        assert np.isclose((x1 - x0) / b.largeur, (y1 - y0) / b.hauteur)
        assert b.largeur <= v.largeur + 1e-6 and b.hauteur <= v.hauteur + 1e-6


def test_montrer_une_zone_et_suivre():
    v = Vue(1000, 1000, 400, 400)
    v.montrer(301, 400, 500, 451)           # 100 × 50, donnée dans n'importe quel sens
    x0, x1, y0, y1 = v.etendue
    assert (x0, x1) == (300.5, 400.5) and y0 <= 450.5 and y1 >= 500.5 and v.echelle == 0.25
    v.suivre(410, 480)                      # juste assez vers la droite
    assert v.etendue[:2] == (310.5, 410.5) and v.etendue[2:] == (y0, y1)


def test_zoom_maximal():
    v = Vue(1000, 1000, 400, 400)
    v.zoomer(1e9)
    assert v.echelle == 1 / 40              # 40 pixels par case
    petite = Vue(4, 2, 400, 400)            # déjà plus grossie que cela : la vue entière reste possible
    petite.zoomer(10)
    assert petite.entiere and petite.etendue == (0.5, 4.5, 0.5, 2.5)


def test_redimensionner_garde_le_centre():
    v = Vue(1000, 1000, 400, 400)
    v.montrer(451, 550, 451, 550)
    v.redimensionner(200, 300)
    x0, x1, y0, y1 = v.etendue
    assert v.echelle == 0.25 and np.allclose([(x0 + x1) / 2, (y0 + y1) / 2], 500.5)


def test_graduations():
    assert graduations(0.5, 1000.5, 2.5, 60) == [(p, p) for p in (200, 400, 600, 800, 1000)]
    assert graduations(0.5, 4.5, 0.01, 60) == [(1, 1), (2, 2), (3, 3), (4, 4)]
    # complément inverse d'une séquence de 10 lettres : la première case est la position 10 d'origine
    assert graduations(0.5, 8.5, 0.01, 60, 10) == [(1, 10), (2, 9), (3, 8), (4, 7), (5, 6), (6, 5), (7, 4), (8, 3)]
    assert graduations(0.5, 993.5, 2.5, 60, 1000) == [(1, 1000), (201, 800), (401, 600), (601, 400), (801, 200)]
