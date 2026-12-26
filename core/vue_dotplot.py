"""Partie visible d'un dotplot : zoom, déplacement, cadrage, graduations. Logique pure, sans Qt.

Les positions sont en base 1, et la case p va de p - 0,5 à p + 0,5. Une seule échelle (positions par pixel) sert aux deux
axes : une diagonale à 45° signifie donc « sans gap » à tous les niveaux de zoom."""
from collections import namedtuple

PIXELS_PAR_CASE = 40        # zoom maximal

Boite = namedtuple("Boite", "gauche haut largeur hauteur")      # en pixels, dans la place disponible


class Vue:
    def __init__(self, colonnes, lignes, largeur=1, hauteur=1):
        self.colonnes, self.lignes = colonnes, lignes
        self.largeur, self.hauteur = max(1, largeur), max(1, hauteur)
        self.montrer_tout()

    # ------------------------------------------------ état
    @property
    def _echelle_entiere(self):
        return max(self.colonnes / self.largeur, self.lignes / self.hauteur)

    @property
    def _taille(self):
        """Positions visibles (en A, en B)."""
        return tuple(total if pixels * self.echelle >= total * (1 - 1e-9) else pixels * self.echelle    # arrondis
                     for total, pixels in ((self.colonnes, self.largeur), (self.lignes, self.hauteur)))

    @property
    def entiere(self):
        return self.echelle >= self._echelle_entiere * (1 - 1e-9)

    @property
    def etendue(self):
        """(x0, x1, y0, y1) : bords visibles, en A puis en B."""
        w, h = self._taille
        return self.x0, self.x0 + w, self.y0, self.y0 + h

    @property
    def boite(self):
        """Rectangle occupé par le dessin, centré dans la place disponible."""
        w, h = (t / self.echelle for t in self._taille)
        return Boite((self.largeur - w) / 2, (self.hauteur - h) / 2, w, h)

    def vers_positions(self, px, py):
        """Pixel de la place disponible → coordonnées (x en A, y en B), non arrondies."""
        b = self.boite
        return self.x0 + (px - b.gauche) * self.echelle, self.y0 + (py - b.haut) * self.echelle

    def vers_pixels(self, x, y):
        b = self.boite
        return b.gauche + (x - self.x0) / self.echelle, b.haut + (y - self.y0) / self.echelle

    def case(self, px, py):
        """(position en A, position en B) sous ce pixel, None hors du dessin."""
        x, y = self.vers_positions(px, py)
        x0, x1, y0, y1 = self.etendue
        if not (x0 <= x < x1 and y0 <= y < y1):
            return None
        return min(int(x + 0.5), self.colonnes), min(int(y + 0.5), self.lignes)

    # ------------------------------------------------ changements
    def _placer(self, x0, y0):
        """Coin haut gauche, ramené au bord si la vue sortait du dotplot."""
        w, h = self._taille
        self.x0 = min(max(x0, 0.5), self.colonnes + 0.5 - w)
        self.y0 = min(max(y0, 0.5), self.lignes + 0.5 - h)

    def _changer_echelle(self, echelle):
        entiere = self._echelle_entiere
        self.echelle = min(max(echelle, min(1 / PIXELS_PAR_CASE, entiere)), entiere)

    def montrer_tout(self):
        self.echelle = self._echelle_entiere
        self._placer(0.5, 0.5)

    def zoomer(self, facteur, px=None, py=None):
        """Facteur > 1 : grossir. La position sous le pixel (px, py) ne bouge pas, sauf si un bord l'impose ;
        sans pixel, c'est le centre."""
        px = self.largeur / 2 if px is None else px
        py = self.hauteur / 2 if py is None else py
        x, y = self.vers_positions(px, py)
        self._changer_echelle(self.echelle / facteur)
        b = self.boite
        self._placer(x - (px - b.gauche) * self.echelle, y - (py - b.haut) * self.echelle)

    def deplacer(self, dx, dy):
        """Le dessin suit la souris de (dx, dy) pixels."""
        self._placer(self.x0 - dx * self.echelle, self.y0 - dy * self.echelle)

    def montrer(self, xa, xb, ya, yb):
        """Cadre la zone des positions xa à xb et ya à yb, bornes comprises, le plus grand possible."""
        w, h = abs(xb - xa) + 1, abs(yb - ya) + 1
        self._changer_echelle(max(w / self.largeur, h / self.hauteur))
        self._centrer((xa + xb) / 2, (ya + yb) / 2)

    def _centrer(self, x, y):
        w, h = self._taille
        self._placer(x - w / 2, y - h / 2)

    def suivre(self, x, y):
        """Déplace la vue juste assez pour que la case (x, y) soit entièrement visible."""
        x0, x1, y0, y1 = self.etendue
        self._placer(min(max(x0, x + 0.5 - (x1 - x0)), x - 0.5), min(max(y0, y + 0.5 - (y1 - y0)), y - 0.5))

    def redimensionner(self, largeur, hauteur):
        """La vue entière le reste ; un zoom garde son échelle et son centre."""
        entiere, (x0, x1, y0, y1) = self.entiere, self.etendue
        self.largeur, self.hauteur = max(1, largeur), max(1, hauteur)
        if entiere:
            self.montrer_tout()
        else:
            self._changer_echelle(self.echelle)
            self._centrer((x0 + x1) / 2, (y0 + y1) / 2)


def graduations(debut, fin, echelle, ecart, longueur_inverse=None):
    """[(position sur l'axe, position à écrire)] pour des nombres ronds espacés d'au moins `ecart` pixels.
    longueur_inverse : longueur de la séquence si l'axe montre son complément inverse. On écrit alors les positions de
    la séquence d'origine, qui décroissent le long de l'axe."""
    pas, k = 1, 0
    while pas / echelle < ecart:
        k += 1
        pas = (1, 2, 5)[k % 3] * 10 ** (k // 3)
    premiere, derniere = int(debut + 0.5), int(fin + 0.5)
    visibles = range(max(premiere, 1), derniere + 1)
    if longueur_inverse is not None:
        haut, bas = longueur_inverse + 1 - visibles.start, longueur_inverse + 2 - visibles.stop
        return [(longueur_inverse + 1 - p, p) for p in range(haut // pas * pas, bas - 1, -pas)
                if p >= 1 and debut <= longueur_inverse + 1 - p <= fin]
    return [(p, p) for p in range(-(-visibles.start // pas) * pas, visibles.stop, pas) if debut <= p <= fin]
