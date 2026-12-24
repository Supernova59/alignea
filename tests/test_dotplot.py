from types import SimpleNamespace
from unittest.mock import MagicMock

import numpy as np
import pytest
from core.dotplot import dotplot, reduire, tracer_dotplot


def test_identique_donne_diagonale():
    assert np.array_equal(dotplot("ACGT", "ACGT"), np.eye(4, dtype=bool))


def test_forme_avec_fenetre():
    assert dotplot("ACGTAC", "ACGT", fenetre=3).shape == (4, 2)


def test_fenetre_filtre_le_bruit():
    m = dotplot("ACGT", "ACGT", fenetre=2)
    assert np.array_equal(m, np.eye(3, dtype=bool))


def test_fenetre_trop_grande():
    with pytest.raises(ValueError):
        dotplot("AC", "ACGT", fenetre=3)


# ---------------------------------------------------------------- bruit aléatoire
def _aleatoire(alphabet, n, graine):
    rng = np.random.default_rng(graine)
    return "".join(rng.choice(list(alphabet), n))


def test_sequences_aleatoires_peu_de_cellules_noires():
    # ADN indépendant, fenêtre 8 exacte : attendu (1/4)^8 ≈ 0,0015 % de cases vraies
    a, b = _aleatoire("ACGT", 3000, 1), _aleatoire("ACGT", 3000, 2)
    assert dotplot(a, b, fenetre=8).mean() < 0.0001          # < 0,01 %
    # protéines indépendantes, fenêtre 3 exacte : attendu (1/20)^3 ≈ 0,0125 %
    p, q = _aleatoire("ACDEFGHIKLMNPQRSTVWY", 1000, 3), _aleatoire("ACDEFGHIKLMNPQRSTVWY", 1000, 4)
    assert dotplot(p, q, fenetre=3).mean() < 0.0005          # < 0,05 %


def test_seuil_inferieur_a_la_fenetre():
    m = dotplot("ACGTACGT", "ACCTACGT", fenetre=4, seuil=3)   # 1 mismatch toléré
    assert m.diagonal().all()
    assert not dotplot("ACGTACGT", "ACCTACGT", fenetre=4).diagonal().all()


# ---------------------------------------------------------------- affichage
def test_reduire_garde_les_diagonales():
    m = np.eye(2500, dtype=bool)
    r = reduire(m, 400, 400)
    assert r.shape == (358, 358) and r.diagonal().all()     # blocs de 7 : trait continu
    assert reduire(m[:10, :10], 400, 400).shape == (10, 10)  # déjà assez petite : inchangée
    r = reduire(np.zeros((7, 5), dtype=bool), 2, 2)
    assert r.shape == (2, 2) and not r.any()


class _FauxAxe(MagicMock):
    """Imite l'axe matplotlib (la CI n'installe pas matplotlib)."""
    def get_window_extent(self):
        return SimpleNamespace(width=400, height=300)

    def image(self):
        (image,), options = self.imshow.call_args
        return image, options


def test_tracer_matrice_vide_reste_blanche():
    # bug corrigé : sans vmin/vmax, une matrice sans case vraie s'affichait toute noire
    ax = _FauxAxe()
    tracer_dotplot(np.zeros((50, 40), dtype=bool), ax, "a", "b")
    image, options = ax.image()
    assert options["vmin"] == 0 and options["vmax"] == 1 and options["cmap"] == "gray_r"
    assert not image.any()                                   # 0 = blanc


def test_tracer_a_en_colonnes_b_en_lignes():
    ax = _FauxAxe()
    # fenêtre 3 : un seul mot commun, ACG, en position 4 de A et 1 de B
    tracer_dotplot(dotplot("TTTACG", "ACGT", fenetre=3), ax, "a", "b")
    image, options = ax.image()
    assert image.tolist() == [[0, 0, 0, 1], [0, 0, 0, 0]]
    assert options["origin"] == "upper" and options["aspect"] == "equal"
    assert options["extent"] == (0.5, 4.5, 2.5, 0.5)         # positions à partir de 1, 1 en haut à gauche
    ax.set_xlabel.assert_called_once_with("a")
    ax.set_ylabel.assert_called_once_with("b")


def test_tracer_reduit_a_la_taille_de_l_axe():
    ax = _FauxAxe()
    # A 2500, B 2001 dans 400 × 300 pixels : 2001 / 300 = 6,67, donc des blocs de 7 dans les deux sens
    tracer_dotplot(np.eye(2500, 2001, dtype=bool), ax)
    image, options = ax.image()
    assert image.shape == (286, 358) and image.diagonal().all()     # 2001 / 7 et 2500 / 7, sans trou
    assert options["extent"] == (0.5, 358 * 7 + 0.5, 286 * 7 + 0.5, 0.5)
    ax.set_xlim.assert_called_once_with(0.5, 2500.5)                # sans la fin vide du dernier bloc
    ax.set_ylim.assert_called_once_with(2001.5, 0.5)
