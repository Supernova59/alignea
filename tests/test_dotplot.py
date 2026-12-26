from types import SimpleNamespace
from unittest.mock import MagicMock

import numpy as np
import pytest
from core.dotplot import (Points, calculer, dessiner_points, dotplot, positions_d_origine, reduire,
                          tracer_dotplot)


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


# ---------------------------------------------------------------- moteur compact : même résultat qu'avant la v0.4
def _reference(seq_a, seq_b, fenetre, seuil):
    """Calcul de la v0.3, recopié tel quel : toute la matrice, une addition par position de la fenêtre."""
    a = np.frombuffer(seq_a.upper().encode(), dtype=np.uint8)
    b = np.frombuffer(seq_b.upper().encode(), dtype=np.uint8)
    n, m = len(a) - fenetre + 1, len(b) - fenetre + 1
    egal = a[:, None] == b[None, :]
    score = np.zeros((n, m), dtype=np.int16)
    for k in range(fenetre):
        score += egal[k:k + n, k:k + m]
    return score >= seuil


def _reduction_reference(matrice, bloc):
    n, m = matrice.shape
    return np.array([[matrice[y:y + bloc, x:x + bloc].any() for x in range(0, m, bloc)] for y in range(0, n, bloc)])


@pytest.mark.parametrize("graine", range(4))
def test_identique_a_la_v0_3_sur_des_milliers_de_cas(graine):
    rng = np.random.default_rng(graine)
    for _ in range(1500):
        lettres = list(("ACGT", "ACGTNacgt", "ACDEFGHIKLMNPQRSTVWYX*-")[rng.integers(3)])[:rng.integers(1, 24)]
        # une fois sur dix, B est bien plus longue que A : le calcul se fait alors dans l'autre sens
        n, m = rng.integers(1, 70), rng.integers(1, 70)
        if rng.integers(10) == 0:
            n, m = rng.integers(1, 12), rng.integers(300, 1500)
        a, b = ("".join(rng.choice(lettres, t)) for t in (n, m))
        fenetre = int(rng.integers(1, min(n, m) + 1))
        seuil = int(rng.integers(1, fenetre + 1))
        attendu = _reference(a, b, fenetre, seuil)
        assert np.array_equal(dotplot(a, b, fenetre, seuil), attendu), (a, b, fenetre, seuil)
        # une zone au hasard, réduite ou non
        points, vue = calculer(a, b, fenetre, seuil), attendu.T
        (l0, l1), (c0, c1) = (sorted(rng.choice(t + 1, 2, replace=False)) for t in vue.shape)
        bloc = int(rng.integers(1, 9))
        assert np.array_equal(points.image(c0, c1, l0, l1, bloc), _reduction_reference(vue[l0:l1, c0:c1], bloc))


def test_grandes_fenetres():
    a, b = _aleatoire("ACG", 900, 5), _aleatoire("ACG", 700, 6)
    for fenetre, seuil in ((200, 70), (255, 88), (256, 89), (400, 137)):       # autour de la limite d'un octet
        attendu = _reference(a, b, fenetre, seuil)
        assert 0 < attendu.mean() < 1 and np.array_equal(dotplot(a, b, fenetre, seuil), attendu)


def test_annulation():
    appels = []
    assert calculer("ACGT" * 1000, "ACGT" * 1000, 8, annule=lambda: appels.append(1) or len(appels) == 3) is None
    assert len(appels) == 3
    assert calculer("ACGT", "ACGT" * 1000, 2, annule=lambda: True) is None      # calcul dans l'autre sens


def test_memoire_d_un_grand_dotplot():
    import tracemalloc
    a, b = _aleatoire("ACGT", 6000, 1), _aleatoire("ACGT", 6000, 2)
    tracemalloc.start()
    points = calculer(a, b, 8)
    _, pic = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    assert points.bits.nbytes == 5993 * 750 and pic < 2 * points.bits.nbytes    # 36 millions de cases, 4,5 Mo


# ---------------------------------------------------------------- diagonale choisie (positions comptées à la main)
A, B = "CCCGATTACAGG", "TGATTACAT"          # GATTACA : 4 à 10 dans A, 2 à 8 dans B


@pytest.mark.parametrize("fenetre", [1, 3, 7])
def test_diagonale(fenetre):
    points = calculer(A, B, fenetre)
    assert points.diagonale(3, 1) == (4, 10, 2, 8)                              # la case du début
    assert points.diagonale(3 + 7 - fenetre, 1 + 7 - fenetre) == (4, 10, 2, 8)  # celle de la fin


@pytest.mark.parametrize("b, attendu", [
    ("GATTTCAGGCT", (1, 11, 1, 11)),        # une différence, en 5
    ("GATTGTAGGCT", (1, 11, 1, 11)),        # deux de suite, en 5 et 6
    ("GATTGTCGGCT", (1, 4, 1, 4)),          # trois de suite, autant que la fenêtre : deux diagonales
])
def test_diagonale_interrompue(b, attendu):
    points = calculer("GATTACAGGCT", b, 3)
    assert points.diagonale(0, 0) == attendu
    assert points.diagonale(0, 0, saut=4) == (1, 11, 1, 11)      # interruption trop petite pour être vue
    if attendu[1] == 4:
        assert points.diagonale(8, 8) == (8, 11, 8, 11)


def test_chercher_prefere_la_vraie_diagonale_au_point_isole():
    m = np.zeros((60, 80), dtype=bool)
    for i in range(20):
        m[30 + i, 40 + i] = True            # ligne 31, colonne 41, sur 20 cases
    m[35, 41] = True                        # point isolé, plus près du clic
    points = Points.depuis_matrice(m)
    assert points.chercher(42, 35, 4) == (41, 60, 31, 50)
    assert points.chercher(41, 35, 0) == (42, 42, 36, 36)
    assert points.chercher(5, 5, 4) is None and points.chercher(-20, 500, 3) is None


def test_complement_inverse_ramene_a_la_sequence_d_origine():
    # complément inverse de AATGTAATCA : TGATTACATT, où GATTACA va de 2 à 8 ; dans l'original, TGTAATC va de 3 à 9
    origine = "AATGTAATCA"
    points = calculer(A, "TGATTACATT", 3)
    d = points.diagonale(3, 1)
    assert d == (4, 10, 2, 8)
    debut, fin = positions_d_origine(d.debut_b, d.fin_b, len(origine))
    assert (debut, fin) == (3, 9) and origine[debut - 1:fin] == "TGTAATC"
    assert positions_d_origine(debut, fin, len(origine)) == (2, 8)


def test_dessiner_une_zone():
    ax = _FauxAxe()
    # positions 5 à 8 de A et 3 à 5 de B : la diagonale 4-10 / 2-8 passe par (5, 3), (6, 4) et (7, 5)
    dessiner_points(calculer(A, B, 1), ax, 4.5, 8.5, 2.5, 5.5, 1)
    image, options = ax.image()
    assert options["extent"] == (4.5, 8.5, 5.5, 2.5) and image.shape == (3, 4)
    assert [image[0, 0], image[1, 1], image[2, 2]] == [1, 1, 1]
    ax.set_xlim.assert_called_once_with(4.5, 8.5)
    ax.set_ylim.assert_called_once_with(5.5, 2.5)
    # par carrés de 4, la zone est élargie jusqu'au bord des carrés, comptés depuis la position 1
    dessiner_points(calculer(A, B, 1), ax, 5.5, 8.5, 5.5, 8.5, 4)
    assert ax.image()[1]["extent"] == (4.5, 8.5, 8.5, 4.5)
