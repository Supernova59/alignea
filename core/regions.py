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
from bisect import bisect_left

from core.alignement import type_sequence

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


def longueur_par_defaut(sequences):
    return LONGUEUR_ADN if all(type_sequence(s) == "nucleotide" for s in sequences) else LONGUEUR_PROTEINE


def _plus_longs(x, y):
    """Pour chaque position de x, longueur du plus long mot commençant là et présent dans y."""
    sortie, n = [], 0
    for p in range(len(x)):
        n = max(n - 1, 0)           # le mot précédent, privé de sa première lettre, est dans y
        while p + n < len(x) and x[p:p + n + 1] in y:
            n += 1
        sortie.append(n)
    return sortie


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
    ambigue = "N" if all(type_sequence(s) == "nucleotide" for s in sequences.values()) else "X"
    # un caractère différent par séquence : une lettre ambiguë n'est identique à aucune autre
    s = {cle: seq.replace(ambigue, cle.lower()) for cle, seq in sequences.items()}
    communs = {(x, y): _plus_longs(s[x], s[y]) for x in CLES for y in CLES if x != y}

    regions = []
    for categorie in CATEGORIES:
        absente = next((k for k in CLES if k not in categorie), None)
        mots = set()
        for x in categorie:
            autres = [communs[x, y] for y in categorie if y != x]
            fin_precedente = 0
            # limite[p] : fin du plus long segment partant de p sans mot de L lettres de l'absente
            limite = len(s[x])
            limites = [0] * len(s[x])
            for p in range(len(s[x]) - 1, -1, -1):
                if absente and communs[x, absente][p] >= longueur_min:
                    limite = p + longueur_min - 1
                limites[p] = limite
            for p in range(len(s[x])):
                fin = min(p + min(n[p] for n in autres), limites[p])
                if fin > fin_precedente and fin - p >= longueur_min:
                    mots.add(s[x][p:fin])
                fin_precedente = max(fin_precedente, fin)
        regions += sorted(({"categorie": categorie, "mot": mot, "longueur": len(mot),
                            "positions": {k: positions(mot, s[k]) if k in categorie else [] for k in CLES}}
                           for mot in mots),
                          key=lambda r: (-r["longueur"], r["positions"][categorie[0]]))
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
