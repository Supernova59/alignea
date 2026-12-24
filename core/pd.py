"""Programmation dynamique avec pénalité d'indel linéaire (comme dans le cours). Sans Qt.

Convention : colonnes = séquence A, lignes = séquence B, cases (ligne, colonne).
- global (Needleman-Wunsch) : de la dernière case à (0, 0) ;
- semi-global : comme global, mais les gaps aux extrémités sont gratuits. Première ligne et
  première colonne à 0 ; on part du maximum de la dernière ligne et de la dernière colonne, on
  s'arrête à la première ligne ou colonne ;
- local (Smith-Waterman) : aucun score sous 0 ; on part du maximum de la matrice, on s'arrête
  au premier 0."""
from collections import namedtuple
from dataclasses import dataclass
from functools import cached_property

GLOBAL, SEMI, LOCAL = MODES = ("global", "semi-global", "local")
DIAGONALE, HAUT, GAUCHE, ZERO = "diagonale", "haut", "gauche", "zéro"
PAS = {DIAGONALE: (1, 1), HAUT: (1, 0), GAUCHE: (0, 1)}      # à égalité, préférés dans cet ordre
LIMITE_CHEMINS = 200

Chemins = namedtuple("Chemins", "liste total")               # total : nombre exact, même coupé


@dataclass(frozen=True)
class Probleme:
    a: str
    b: str
    mode: str = GLOBAL
    match: int = 1
    mismatch: int = -1
    indel: int = -1

    @cached_property
    def matrice(self):
        n, m = len(self.b), len(self.a)
        S = [[0] * (m + 1) for _ in range(n + 1)]
        if self.mode == GLOBAL:
            for j in range(1, m + 1):
                S[0][j] = j * self.indel
            for i in range(1, n + 1):
                S[i][0] = i * self.indel
        for i in range(1, n + 1):
            for j in range(1, m + 1):
                val = max(S[i - 1][j - 1] + self.substitution(i, j),
                          S[i][j - 1] + self.indel, S[i - 1][j] + self.indel)
                S[i][j] = max(0, val) if self.mode == LOCAL else val
        return S

    @cached_property
    def resultat(self):
        """Voir matrice_pd."""
        chemin = next(self.chemins())
        la, lb = self.alignement(chemin)
        i, j = chemin[-1]
        return {"matrice": self.matrice, "chemin": chemin, "score": self.matrice[i][j],
                "ligne_a": la, "ligne_b": lb}

    def cases(self):
        """Cases à remplir, dans l'ordre de lecture ; (0, 0) est toujours donnée."""
        return [(i, j) for i in range(len(self.b) + 1) for j in range(len(self.a) + 1) if i or j]

    def lettres(self, i, j):
        return self.a[j - 1], self.b[i - 1]

    def substitution(self, i, j):
        a, b = self.lettres(i, j)
        return self.match if a == b else self.mismatch

    def candidats(self, i, j, valeurs=None):
        """{déplacement: (valeur de la case de départ, coût ajouté, total)} pour la case (i, j).
        `valeurs` : cases remplies par l'étudiant, préférées à la vraie matrice."""
        def lire(*case):
            return (valeurs or {}).get(case, self.matrice[case[0]][case[1]])
        if not (i and j) and (self.mode != GLOBAL or i == j):
            return {ZERO: (0, 0, 0)}
        c = {}
        for nom, (di, dj) in PAS.items():
            if i >= di and j >= dj:
                depart = lire(i - di, j - dj)
                cout = self.substitution(i, j) if nom == DIAGONALE else self.indel
                c[nom] = (depart, cout, depart + cout)
        if self.mode == LOCAL:
            c[ZERO] = (0, 0, 0)
        return c

    def origines(self, i, j):
        """Déplacements qui donnent la valeur de la case (plusieurs en cas d'égalité)."""
        return [d for d, (_, _, total) in self.candidats(i, j).items()
                if total == self.matrice[i][j]]

    # ------------------------------------------------ retour arrière
    @cached_property
    def departs(self):
        """Cases d'où peut partir le retour arrière, la dernière d'abord."""
        n, m = len(self.b), len(self.a)
        if self.mode == GLOBAL:
            return [(n, m)]
        cases = [(i, j) for i in range(n, -1, -1) for j in range(m, -1, -1)
                 if self.mode == LOCAL or i == n or j == m]
        meilleur = max(self.matrice[i][j] for i, j in cases)
        return [(i, j) for i, j in cases if self.matrice[i][j] == meilleur]

    def arrivee(self, i, j):
        """Le retour arrière s'arrête-t-il à cette case ?"""
        if self.mode == GLOBAL:
            return not (i or j)
        return not (i and j) or (self.mode == LOCAL and self.matrice[i][j] == 0)

    def _precedentes(self, i, j):
        return [(i - PAS[d][0], j - PAS[d][1]) for d in self.origines(i, j) if d != ZERO]

    def chemins(self):
        """Tous les chemins optimaux, un par un, du début à la fin de l'alignement."""
        pile = [(case, None) for case in reversed(self.departs)]
        while pile:
            noeud = pile.pop()
            if not self.arrivee(*noeud[0]):
                pile += [(c, noeud) for c in reversed(self._precedentes(*noeud[0]))]
                continue
            chemin = []
            while noeud:
                chemin.append(noeud[0])
                noeud = noeud[1]
            yield chemin

    @cached_property
    def nombre_chemins(self):
        """Nombre exact de chemins optimaux, compté sans les parcourir. En local, 0 si aucun
        score n'est positif."""
        if self.mode == LOCAL and self.resultat["score"] == 0:
            return 0
        nombre = {}
        for i in range(len(self.b) + 1):
            for j in range(len(self.a) + 1):
                nombre[i, j] = 1 if self.arrivee(i, j) else sum(
                    nombre[c] for c in self._precedentes(i, j))
        return sum(nombre[c] for c in self.departs)

    def chemins_optimaux(self, limite=LIMITE_CHEMINS):
        """Chemins(liste, total) : au plus `limite` chemins ; le premier est celui de matrice_pd."""
        if not self.nombre_chemins:
            return Chemins([], 0)
        return Chemins([c for _, c in zip(range(limite), self.chemins())], self.nombre_chemins)

    def alignement(self, chemin):
        """(ligne A, ligne B) du chemin ; en semi-global, avec les extrémités libres."""
        la, lb = [], []
        (i, j) = chemin[0]
        if self.mode == SEMI:
            la.append(self.a[:j] + "-" * i)
            lb.append("-" * j + self.b[:i])
        for k, l in chemin[1:]:
            la.append(self.a[j] if l > j else "-")
            lb.append(self.b[i] if k > i else "-")
            i, j = k, l
        if self.mode == SEMI:
            la.append(self.a[j:] + "-" * (len(self.b) - i))
            lb.append("-" * (len(self.a) - j) + self.b[i:])
        return "".join(la), "".join(lb)

    def noter(self, la, lb):
        """Score d'un alignement écrit en deux lignes de même longueur ; en semi-global, le gap
        qui commence et celui qui termine l'alignement sont gratuits."""
        debut, fin = 0, len(la)
        if self.mode == SEMI:
            debut = _gap_initial(la, lb)
            fin -= _gap_initial(la[::-1], lb[::-1])
        return sum(self.indel if "-" in (x, y) else self.match if x == y else self.mismatch
                   for x, y in zip(la[debut:fin], lb[debut:fin]))


def _gap_initial(la, lb):
    return max(len(ligne) - len(ligne.lstrip("-")) for ligne in (la, lb))


def matrice_pd(seq_a, seq_b, mode=GLOBAL, match=1, mismatch=-1, indel=-1):
    """Retourne un dict : matrice, chemin (liste de (ligne, colonne), du début à la fin de
    l'alignement), ligne_a, ligne_b, score. S'il y a plusieurs chemins optimaux, un seul est
    donné : voir Probleme.chemins_optimaux."""
    if mode not in MODES:
        raise ValueError("mode doit être 'global', 'semi-global' ou 'local'")
    return Probleme(seq_a.upper(), seq_b.upper(), mode, match, mismatch, indel).resultat
