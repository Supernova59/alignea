"""Régions communes à trois séquences A, B et C, par mots identiques. Logique pure, sans Qt.

Critère (L : longueur minimale choisie par l'utilisateur) :
- région commune aux trois : segment identique dans A, B et C, d'au moins L lettres et aussi long
  que possible ;
- région commune à deux, segment absent de la troisième, par exemple A et B : segment identique dans A et B, d'au moins
  L lettres et aussi long que possible, dont aucun mot de L lettres n'existe dans C.

« Aussi long que possible » : dans au moins une des séquences, à un endroit au moins, ce segment ne
fait pas partie d'un segment plus long de la même catégorie. Toutes les positions du segment sont
données. Une position peut être dans une région des trois et dans une région de deux séquences :
c'est le segment entier qui est absent de la troisième. L'ordre des régions n'a pas besoin d'être
le même dans les trois séquences. Les lettres ambiguës (N en ADN, X en protéine) ne sont identiques
à rien."""
import math
from bisect import bisect_left

import numpy as np

from core.alignement import type_sequence
from core.limites import CELLULES_REFUS, pire_paire

CLES = ("A", "B", "C")
CATEGORIES = ("ABC", "AB", "AC", "BC")
NOMS = {"ABC": "A, B et C", "AB": "A et B, segment absent de C", "AC": "A et C, segment absent de B",
        "BC": "B et C, segment absent de A"}
LONGUEUR_ADN, LONGUEUR_PROTEINE = 10, 4
EXPLICATION = (
    "Une région est un segment identique, lettre pour lettre, d'au moins {n} lettres et aussi long que possible.\n"
    "• Commune aux trois : elle existe dans A, B et C.\n"
    "• A et B, segment absent de C (de même pour les autres paires) : elle existe dans A et dans B, et aucun de "
    "ses mots de {n} lettres n'existe dans C.\n"
    "Une seule différence coupe une région en deux : pour des séquences éloignées, l'alignement en dit plus. "
    "Plus la longueur minimale est petite, plus il y a de ressemblances dues au hasard.")


LETTRES_MAX = 3_000_000         # total des trois séquences ; mesuré : 4 s et 530 Mo
POSITIONS_MAX = 1_000_000       # au-delà, le résultat est illisible et sature la mémoire


def longueur_par_defaut(sequences):
    """10 lettres en ADN, 4 en protéine. Au-delà de la taille alignable, assez pour qu'un mot commun ne
    soit presque jamais dû au hasard (n × m / alphabet^L, bien inférieur à 1)."""
    adn = all(type_sequence(s) == "nucleotide" for s in sequences)
    n, m = pire_paire(len(s) for s in sequences)
    if n * m > CELLULES_REFUS:
        return math.ceil(math.log(n * m, 4 if adn else 20)) + 2
    return LONGUEUR_ADN if adn else LONGUEUR_PROTEINE


class _Suffixes:
    """Tableau des suffixes de plusieurs séquences, par doublement : niveaux[k][p] est le rang du mot de
    2^k lettres qui commence en p (rangs égaux : mots identiques). Temps en n·log²(n), tout en NumPy."""

    def __init__(self, sequences):
        morceaux, self.bornes, debut = [], [], 0
        for k, s in enumerate(sequences):
            # un séparateur différent après chaque séquence : aucun mot commun ne le traverse
            morceaux += [np.frombuffer(s.encode("utf-32-le"), dtype=np.uint32) + len(sequences), [k]]
            self.bornes.append((debut, debut + len(s)))
            debut += len(s) + 1
        self.n = n = debut
        self.niveaux = []
        rangs = np.unique(np.concatenate(morceaux), return_inverse=True)[1]
        while True:
            # rang 0 : au-delà de la fin
            rangs = np.append(rangs + 1, 0).astype(np.int32)
            if rangs.max() == n:            # tous les mots de cette longueur sont différents
                break
            self.niveaux.append(rangs)
            suite = np.minimum(np.arange(n) + (1 << len(self.niveaux) - 1), n)
            cles = rangs[:n].astype(np.int64) * (n + 1) + rangs[suite]
            ordre = np.argsort(cles, kind="stable")
            tries = cles[ordre]
            rangs = np.empty(n, dtype=np.int64)
            rangs[ordre] = np.cumsum(np.append(False, tries[1:] != tries[:-1]))
        self.rangs = rangs[:n] - 1
        self.ordre = np.argsort(self.rangs)

    def _communes(self, p, q):
        """Nombre de lettres identiques à partir de p et de q (tableaux de positions différentes)."""
        n = np.zeros(len(p), dtype=np.int64)
        for k in range(len(self.niveaux) - 1, -1, -1):
            n += (self.niveaux[k][p + n] == self.niveaux[k][q + n]).astype(np.int64) << k
        return n

    def plus_longs(self, x, y):
        """Pour chaque position de la séquence x, longueur du plus long mot commençant là et présent dans y."""
        dans_y = (self.ordre >= self.bornes[y][0]) & (self.ordre < self.bornes[y][1])
        indices, p = np.arange(self.n), np.arange(*self.bornes[x])
        # dans l'ordre alphabétique, le meilleur suffixe de y est l'un des deux voisins
        avant = np.maximum.accumulate(np.where(dans_y, indices, -1))[self.rangs[p]]
        apres = np.minimum.accumulate(np.where(dans_y, indices, self.n)[::-1])[::-1][self.rangs[p]]
        sortie = np.zeros(len(p), dtype=np.int64)
        for voisins, valides in ((avant, avant >= 0), (apres, apres < self.n)):
            sortie[valides] = np.maximum(sortie[valides], self._communes(p[valides], self.ordre[voisins[valides]]))
        return sortie

    def intervalles(self, p, longueurs):
        """(début, fin) dans `ordre` des suffixes qui commencent par le mot de cette longueur placé en p. Le
        mot doit exister au moins deux fois."""
        k = np.frexp(longueurs)[1] - 1              # plus grande puissance de 2 contenue dans la longueur
        decalage = longueurs - (1 << k)

        def rang_du_mot(q):
            """Un mot est défini par ses 2^k premières et ses 2^k dernières lettres."""
            premier, dernier = np.empty(len(q), dtype=np.int64), np.empty(len(q), dtype=np.int64)
            for niveau in np.unique(k):
                m = k == niveau
                premier[m] = self.niveaux[niveau][q[m]]
                dernier[m] = self.niveaux[niveau][np.minimum(q[m] + decalage[m], self.n)]
            return premier * (self.n + 1) + dernier

        mot, bords = rang_du_mot(p), []
        for sens in (-1, 1):                        # par dichotomie : `dedans` commence par le mot, pas `dehors`
            dedans, dehors = self.rangs[p].copy(), np.full(len(p), -1 if sens < 0 else self.n)
            while (np.abs(dehors - dedans) > 1).any():
                milieu = (dedans + dehors) // 2
                pareil = rang_du_mot(self.ordre[milieu]) == mot
                dedans, dehors = np.where(pareil, milieu, dedans), np.where(pareil, dehors, milieu)
            bords.append(dedans)
        return bords[0], bords[1] + 1


def positions(mot, sequence):
    """Toutes les positions (début, fin) du mot, en base 1, fin incluse, chevauchements compris."""
    sortie, p = [], sequence.find(mot)
    while p >= 0:
        sortie.append((p + 1, p + len(mot)))
        p = sequence.find(mot, p + 1)
    return sortie


def regions_communes(a, b, c, longueur_min):
    """Liste de dicts, les plus longues d'abord dans chaque catégorie : categorie ('ABC', 'AB', 'AC',
    'BC'), mot, longueur, positions {'A': [(début, fin), …], …} (vide si absente)."""
    if longueur_min < 2:
        raise ValueError("la longueur minimale est de 2 lettres")
    sequences = dict(zip(CLES, (a.upper(), b.upper(), c.upper())))
    if not all(sequences.values()):
        raise ValueError("il faut trois séquences")
    if sum(map(len, sequences.values())) > LETTRES_MAX:
        raise ValueError(f"séquences trop longues : {LETTRES_MAX:,} lettres au plus pour les trois réunies".replace(",", " "))
    ambigue = "N" if all(type_sequence(s) == "nucleotide" for s in sequences.values()) else "X"
    # un caractère différent par séquence : une lettre ambiguë n'est identique à aucune autre
    s = [seq.replace(ambigue, cle.lower()) for cle, seq in sequences.items()]
    index = _Suffixes(s)
    communs = {(x, y): index.plus_longs(x, y) for x in range(3) for y in range(3) if x != y}

    regions, total = [], 0
    for categorie in CATEGORIES:
        presentes = [CLES.index(k) for k in categorie]
        absente = next((k for k in range(3) if k not in presentes), None)
        debuts, longueurs = [], []
        for x in presentes:
            n = len(s[x])
            p = np.arange(n)
            fins = p + np.min([communs[x, y] for y in presentes if y != x], axis=0)
            if absente is not None:
                # avant la fin du premier mot de L lettres, à partir de p, qui existe dans l'absente
                interdits = np.where(communs[x, absente] >= longueur_min, p + longueur_min - 1, n)
                fins = np.minimum(fins, np.minimum.accumulate(interdits[::-1])[::-1])
            # ni trop court, ni contenu dans un segment commencé plus tôt
            precedentes = np.append(0, np.maximum.accumulate(fins)[:-1])
            retenus = (fins > precedentes) & (fins - p >= longueur_min)
            debuts.append(p[retenus] + index.bornes[x][0])
            longueurs.append((fins - p)[retenus])
        debuts, longueurs = np.concatenate(debuts), np.concatenate(longueurs)
        if not len(debuts):
            continue
        premiers, derniers = index.intervalles(debuts, longueurs)
        # un même mot trouvé à plusieurs endroits : même intervalle et même longueur
        uniques = np.unique(premiers * (index.n + 1) + longueurs, return_index=True)[1]
        total += int((derniers[uniques] - premiers[uniques]).sum())
        if total > POSITIONS_MAX:
            raise ValueError("trop de ressemblances : augmente la longueur minimale d'une région")
        groupe = []
        for i, j, longueur in zip(premiers[uniques].tolist(), derniers[uniques].tolist(), longueurs[uniques].tolist()):
            endroits, places = np.sort(index.ordre[i:j]), {}
            for k, (debut, fin) in enumerate(index.bornes):
                x, y = np.searchsorted(endroits, (debut, fin))
                places[CLES[k]] = [(q + 1, q + longueur) for q in (endroits[x:y] - debut).tolist()]
            q = places[categorie[0]][0][0] - 1
            groupe.append({"categorie": categorie, "mot": s[presentes[0]][q:q + longueur], "longueur": longueur,
                           "positions": places})
        regions += sorted(groupe, key=lambda r: (-r["longueur"], r["positions"][categorie[0]]))
    return regions


def fusionner(intervalles):
    """Intervalles (début, fin) qui se chevauchent ou se touchent, réunis."""
    sortie = []
    for debut, fin in sorted(intervalles):
        if sortie and debut <= sortie[-1][1] + 1:
            sortie[-1] = (sortie[-1][0], max(fin, sortie[-1][1]))
        else:
            sortie.append((debut, fin))
    return sortie


def couverture(regions, cle):
    """Nombre de positions de la séquence `cle` couvertes par une région commune aux trois, et par une
    région commune à deux seulement (une position peut compter dans les deux)."""
    return tuple(sum(f - d + 1 for d, f in fusionner(
        x for r in regions if (r["categorie"] == "ABC") == trois for x in r["positions"][cle]))
        for trois in (True, False))


def _communs(intervalles, fusionnes):
    """Parties des `intervalles` qui sont dans les intervalles `fusionnes` (triés et disjoints)."""
    sortie = []
    for debut, fin in intervalles:
        k = bisect_left(fusionnes, debut, key=lambda x: x[1])
        while k < len(fusionnes) and fusionnes[k][0] <= fin:
            sortie.append((max(debut, fusionnes[k][0]), min(fin, fusionnes[k][1])))
            k += 1
    return fusionner(sortie)


def des_trois(regions):
    """{séquence: positions, réunies, des régions communes aux trois}."""
    return {k: fusionner(x for r in regions if r["categorie"] == "ABC" for x in r["positions"][k]) for k in CLES}


def remarque(region, trois):
    """Phrase sur les positions d'une région de deux séquences qui sont aussi dans une région des trois
    (`trois` : des_trois(regions)) ; vide s'il n'y en a pas."""
    if region["categorie"] == "ABC":
        return ""
    morceaux = [(k, _communs(region["positions"][k], trois[k])) for k in region["categorie"]]
    texte = " et ".join(f"{texte_positions(x, 5)} en {k}" for k, x in morceaux if x)
    absente = next(k for k in CLES if k not in region["categorie"])
    return texte and (f"Positions {texte} : aussi dans une région commune aux trois. Seul le segment entier "
                      f"est absent de {absente}.")


def chevauchement(regions):
    """Phrase donnant, pour chaque séquence, les positions qui sont dans les deux sortes de régions."""
    trois = des_trois(regions)
    morceaux = [(k, _communs(fusionner(x for r in regions if r["categorie"] != "ABC" for x in r["positions"][k]),
                             trois[k])) for k in CLES]
    texte = ", ".join(f"{k} {texte_positions(x, 3)}" for k, x in morceaux if x)
    return texte and (f"Positions dans les deux sortes de régions : {texte}. Ce n'est pas une contradiction : "
                      "les régions se chevauchent, et c'est le segment entier de la région à deux qui est absent "
                      "de la troisième séquence.")


def texte_positions(liste, maximum=20):
    """Au plus `maximum` positions, puis le nombre de celles qui manquent."""
    texte = ", ".join(f"{d}–{f}" for d, f in liste[:maximum]) or "—"
    return texte + (f" et {len(liste) - maximum} autres" if len(liste) > maximum else "")


def table_regions(regions, identifiants):
    """(en-têtes, lignes) pour core.rapport.vers_csv ; plusieurs positions sont séparées par « ; »."""
    noms = {cle: identifiants.get(cle, cle) for cle in CLES}
    trois = des_trois(regions)
    return (["commune_a", "sequences", "longueur", "positions_a", "positions_b", "positions_c", "segment", "remarque"],
            [[NOMS[r["categorie"]],
              " + ".join(noms[k] for k in r["categorie"]), r["longueur"],
              *("; ".join(f"{d}-{f}" for d, f in r["positions"][k]) for k in CLES), r["mot"], remarque(r, trois)]
             for r in regions])
