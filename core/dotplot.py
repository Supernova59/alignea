"""Dotplot : calcul, recherche d'une diagonale et dessin. Logique pure : ni Qt, ni import de matplotlib.

Le calcul avance ligne par ligne (une lettre de B contre toute la séquence A) : le nombre de lettres identiques d'une
fenêtre se déduit de celui de la fenêtre précédente sur la même diagonale. La durée ne dépend donc pas de la fenêtre,
et le résultat est gardé à raison d'un bit par case : 50 Mo pour 20 000 × 20 000."""
from collections import namedtuple

import numpy as np

LIGNES_PAR_BLOC = 256       # une demande d'annulation est lue entre deux blocs

# Diagonale choisie : colonnes et lignes en base 1, bornes comprises, lettres de la dernière fenêtre incluses
Diagonale = namedtuple("Diagonale", "debut_a fin_a debut_b fin_b")


class Points:
    """Cases vraies d'un dotplot, dessinées comme la matrice d'alignement : A en colonnes, B en lignes.
    La case (colonne i, ligne j), en base 0, compare la fenêtre de A qui commence en i à celle de B qui commence en j."""

    def __init__(self, bits, colonnes, fenetre=1):
        self.bits = bits                    # (lignes, colonnes / 8), huit cases par octet
        self.colonnes, self.lignes = colonnes, bits.shape[0]
        self.fenetre = fenetre

    @classmethod
    def depuis_matrice(cls, matrice, fenetre=1):
        """matrice[ligne, colonne] : booléens."""
        return cls(np.packbits(matrice, axis=1), matrice.shape[1], fenetre)

    def zone(self, c0, c1, l0, l1):
        """Cases des colonnes c0 à c1 et des lignes l0 à l1 (fins exclues) : tableau [ligne, colonne] de booléens."""
        debut = c0 // 8
        morceau = np.unpackbits(self.bits[l0:l1, debut:-(-c1 // 8)], axis=1)
        return morceau[:, c0 - 8 * debut:c1 - 8 * debut].astype(bool)

    def image(self, c0, c1, l0, l1, bloc=1):
        """La zone réduite par carrés de `bloc` cases : un carré est vrai si une de ses cases l'est, pour qu'une
        diagonale d'une case de large reste visible."""
        if bloc == 1:
            return self.zone(c0, c1, l0, l1)
        debut = c0 // 8
        reunies = np.array([np.bitwise_or.reduce(self.bits[ligne:min(ligne + bloc, l1), debut:-(-c1 // 8)], axis=0)
                            for ligne in range(l0, l1, bloc)])
        cases = np.zeros((len(reunies), -(-(c1 - c0) // bloc) * bloc), dtype=bool)
        cases[:, :c1 - c0] = np.unpackbits(reunies, axis=1)[:, c0 - 8 * debut:c1 - 8 * debut]
        return cases.reshape(len(reunies), -1, bloc).any(axis=2)

    def _sur_la_diagonale(self, colonne, ligne):
        """(première colonne, première ligne, cases) de toute la diagonale qui passe par cette case."""
        recul = min(colonne, ligne)
        c, l0 = colonne - recul, ligne - recul
        pas = np.arange(min(self.colonnes - c, self.lignes - l0))
        colonnes = c + pas
        return c, l0, (self.bits[l0 + pas, colonnes >> 3] >> (7 - (colonnes & 7)) & 1).astype(bool)

    def diagonale(self, colonne, ligne, saut=0):
        """Diagonale qui contient cette case vraie. Une interruption est enjambée si elle laisse moins d'une fenêtre de
        lettres (ou moins de `saut` lettres, s'il est plus grand) hors de toute fenêtre retenue : une seule différence ne
        coupe donc pas la diagonale en deux."""
        c, l0, cases = self._sur_la_diagonale(colonne, ligne)
        vraies = np.flatnonzero(cases)
        coupures = np.flatnonzero(np.diff(vraies) >= self.fenetre + max(self.fenetre, saut))
        rang = np.searchsorted(vraies, colonne - c)
        morceau = np.searchsorted(coupures, rang)       # nombre de coupures avant cette case
        premiere = vraies[coupures[morceau - 1] + 1] if morceau else vraies[0]
        derniere = vraies[coupures[morceau]] if morceau < len(coupures) else vraies[-1]
        premiere, fin = int(premiere), int(derniere) + self.fenetre
        return Diagonale(c + premiere + 1, c + fin, l0 + premiere + 1, l0 + fin)

    def chercher(self, colonne, ligne, rayon, saut=0):
        """La plus longue Diagonale dont une case est à `rayon` cases ou moins de (colonne, ligne) ; None s'il n'y en a
        pas. Sur une vue d'ensemble, un point isolé voisin ne cache pas une vraie diagonale. saut : voir diagonale()."""
        c0, c1 = max(0, colonne - rayon), min(self.colonnes, colonne + rayon + 1)
        l0, l1 = max(0, ligne - rayon), min(self.lignes, ligne + rayon + 1)
        if c0 >= c1 or l0 >= l1:
            return None
        lignes, colonnes = np.nonzero(self.zone(c0, c1, l0, l1))
        if not len(lignes):
            return None
        lignes, colonnes = lignes + l0, colonnes + c0
        ordre = np.argsort((lignes - ligne) ** 2 + (colonnes - colonne) ** 2, kind="stable")
        lignes, colonnes = lignes[ordre], colonnes[ordre]
        # la case la plus proche de chacune des 200 diagonales les plus proches
        _, premieres = np.unique(colonnes - lignes, return_index=True)
        trouvees = [self.diagonale(int(colonnes[i]), int(lignes[i]), saut) for i in np.sort(premieres)[:200]]
        return max(trouvees, key=lambda d: d.fin_a - d.debut_a)


def positions_d_origine(debut, fin, longueur):
    """Positions sur une séquence d'un morceau repéré sur son complément inverse, et réciproquement."""
    return longueur + 1 - fin, longueur + 1 - debut


def _lettres(seq):
    return np.frombuffer(seq.upper().encode(), dtype=np.uint8)


def _bits(a, b, fenetre, seuil, annule):
    """Cases vraies, une ligne par position de b, huit colonnes (positions de a) par octet ; None si annulé."""
    n, m = len(a) - fenetre + 1, len(b) - fenetre + 1
    entier = np.uint8 if fenetre < 256 else np.uint16
    egales = {lettre: (a == lettre).astype(entier) for lettre in np.unique(b)}      # A comparée à chaque lettre de B
    lignes_egales = [egales[lettre] for lettre in b]
    bits = np.empty((m, (n + 7) // 8), dtype=np.uint8)
    score = np.zeros(n, dtype=entier)
    for k in range(fenetre):
        score += lignes_egales[k][k:k + n]
    suivant = np.empty_like(score)
    for j in range(m):
        if j % LIGNES_PAR_BLOC == 0 and annule():
            return None
        if j:
            # une case plus loin sur la diagonale : la première lettre de la fenêtre sort, une nouvelle entre
            np.subtract(score[:-1], lignes_egales[j - 1][:n - 1], out=suivant[1:])
            suivant[1:] += lignes_egales[j + fenetre - 1][fenetre:fenetre + n - 1]
            suivant[0] = np.count_nonzero(a[:fenetre] == b[j:j + fenetre])
            score, suivant = suivant, score
        bits[j] = np.packbits(score >= seuil)
    return bits


def _transposer(bits, colonnes):
    """Échange lignes et colonnes, par carreaux pour ne jamais décompacter toute la matrice."""
    lignes, cote = bits.shape[0], 1024
    sortie = np.empty((colonnes, (lignes + 7) // 8), dtype=np.uint8)
    for l0 in range(0, lignes, cote):
        for c0 in range(0, colonnes, cote):
            carreau = np.unpackbits(bits[l0:l0 + cote, c0 // 8:(c0 + cote) // 8], axis=1)[:, :colonnes - c0]
            sortie[c0:c0 + cote, l0 // 8:(l0 + cote) // 8] = np.packbits(np.ascontiguousarray(carreau.T), axis=1)
    return sortie


def calculer(seq_a, seq_b, fenetre=1, seuil=None, annule=lambda: False):
    """Points du dotplot de A (colonnes) contre B (lignes). Une case est vraie si au moins `seuil` positions sur
    `fenetre` sont identiques (seuil = fenetre par défaut : correspondance exacte).
    annule() : appelée régulièrement ; dès qu'elle répond vrai, le calcul s'arrête et renvoie None."""
    if fenetre < 1:
        raise ValueError("fenetre doit être >= 1")
    seuil = fenetre if seuil is None else seuil
    a, b = _lettres(seq_a), _lettres(seq_b)
    n, m = len(a) - fenetre + 1, len(b) - fenetre + 1
    if n <= 0 or m <= 0:
        raise ValueError("fenetre plus grande qu'une des séquences")
    if m > 16 * n:          # beaucoup de lignes très courtes : bien plus rapide dans l'autre sens
        bits = _bits(b, a, fenetre, seuil, annule)
        bits = bits if bits is None else _transposer(bits, m)
    else:
        bits = _bits(a, b, fenetre, seuil, annule)
    return None if bits is None else Points(bits, n, fenetre)


def dotplot(seq_a, seq_b, fenetre=1, seuil=None):
    """Matrice booléenne (len(a)-fenetre+1, len(b)-fenetre+1), A en lignes ; voir calculer()."""
    points = calculer(seq_a, seq_b, fenetre, seuil)
    return points.zone(0, points.colonnes, 0, points.lignes).T


def reduire(matrice, lignes_max, colonnes_max):
    """Réduit une matrice booléenne à au plus lignes_max × colonnes_max cases par blocs :
    un bloc est vrai si au moins une de ses cases l'est (une diagonale d'une case de large
    reste visible). Retourne la matrice telle quelle si elle tient déjà."""
    n, m = matrice.shape
    return _par_blocs(matrice, max(1, -(-n // max(1, int(lignes_max)))), max(1, -(-m // max(1, int(colonnes_max)))))


def _par_blocs(matrice, fy, fx):
    if fy == 1 and fx == 1:
        return matrice
    n, m = matrice.shape
    plein = np.zeros((-(-n // fy) * fy, -(-m // fx) * fx), dtype=bool)
    plein[:n, :m] = matrice
    return plein.reshape(plein.shape[0] // fy, fy, plein.shape[1] // fx, fx).any(axis=(1, 3))


def dessiner_points(points, ax, x0, x1, y0, y1, bloc):
    """Dessine la zone des positions x0 à x1 (A) et y0 à y1 (B), en base 1 : la position p va de p - 0,5 à p + 0,5.
    Une lettre a la même taille sur les deux axes. Les carrés de `bloc` cases partent toujours de la position 1 : le
    dessin ne scintille pas quand la vue se déplace. Renvoie l'image matplotlib."""
    def bornes(debut, fin, total):
        premiere = max(0, int(np.floor(debut - 0.5))) // bloc * bloc
        return premiere, max(min(total, int(np.ceil(fin - 0.5))), premiere + 1)
    c0, c1 = bornes(x0, x1, points.colonnes)
    l0, l1 = bornes(y0, y1, points.lignes)
    image = points.image(c0, c1, l0, l1, bloc)
    # niveaux de gris fixés à [0, 1] : sinon une zone sans case vraie s'afficherait toute noire
    dessin = ax.imshow(image.astype(np.uint8), cmap="gray_r", vmin=0, vmax=1, aspect="equal",
                       interpolation="nearest", origin="upper",
                       extent=(c0 + 0.5, c0 + image.shape[1] * bloc + 0.5,
                               l0 + image.shape[0] * bloc + 0.5, l0 + 0.5))
    ax.set_xlim(x0, x1)
    ax.set_ylim(y1, y0)
    ax.xaxis.tick_top()
    ax.xaxis.set_label_position("top")
    return dessin


def taille_axe(ax, defaut=800):
    """(largeur, hauteur) de l'axe en pixels."""
    try:
        boite = ax.get_window_extent()
        return boite.width, boite.height
    except Exception:
        return defaut, defaut


def bloc_pour(colonnes, lignes, largeur, hauteur):
    """Côté des carrés pour que la zone tienne dans ces pixels sans perdre de case."""
    return max(1, int(np.ceil(lignes / max(1, int(hauteur)))), int(np.ceil(colonnes / max(1, int(largeur)))))


def tracer_dotplot(points, ax, nom_a="séquence A", nom_b="séquence B"):
    """Dessine tout le dotplot (Points, ou matrice de dotplot(a, b)) sur un axe matplotlib, comme la matrice
    d'alignement : A en colonnes, B en lignes, position 1 en haut à gauche, cases vraies en noir, réduit à la taille de
    l'axe en pixels (sinon l'affichage saute des lignes et efface les diagonales)."""
    if not isinstance(points, Points):
        points = Points.depuis_matrice(points.T)
    n, m = points.colonnes, points.lignes
    dessiner_points(points, ax, 0.5, n + 0.5, 0.5, m + 0.5, bloc_pour(n, m, *taille_axe(ax)))
    ax.set_xlabel(nom_a)
    ax.set_ylabel(nom_b)
