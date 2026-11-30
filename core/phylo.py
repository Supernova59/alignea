"""Phylogénie par méthodes de distances : p-distance (± Jukes-Cantor), UPGMA, neighbor-joining.

Un arbre est un dict simple :
    feuille : {"nom": "A", "enfants": []}
    nœud    : {"nom": None, "enfants": [(sous_arbre, longueur_de_branche), ...]}
UPGMA renvoie un arbre raciné (binaire, ultramétrique) ; NJ un arbre non raciné,
représenté depuis son dernier nœud interne (trois enfants). Un nœud interne peut porter
"support" (pourcentage de bootstrap), écrit dans le Newick comme étiquette du nœud.
"""
import math
from itertools import combinations

import numpy as np

from core.alignement import aligner_complet, type_sequence
from core.comparaison import choisir_bareme


# ---------------------------------------------------------------- distances
def p_distance(ligne_a, ligne_b):
    """Proportion de sites différents entre deux séquences alignées (colonnes avec gap ignorées)."""
    if len(ligne_a) != len(ligne_b):
        raise ValueError("séquences alignées de longueurs différentes")
    sites = [(x, y) for x, y in zip(ligne_a.upper(), ligne_b.upper()) if x != "-" and y != "-"]
    if not sites:
        raise ValueError("aucune colonne comparable (sans gap) entre les deux séquences")
    return sum(1 for x, y in sites if x != y) / len(sites)


def jukes_cantor(p):
    """Distance corrigée de Jukes-Cantor : d = -3/4 ln(1 - 4p/3) (ADN)."""
    if not 0 <= p < 0.75:
        raise ValueError(f"p-distance {p:.3f} ≥ 0,75 : saturation, Jukes-Cantor non défini")
    return -0.75 * math.log(1 - 4 * p / 3)


def matrice_distances(sequences, jukes_cantor_adn=False, alignees=False):
    """Matrice des distances deux à deux.
    sequences : dict {nom: séquence} ou liste de (nom, séquence), au moins 2, noms uniques.
    alignees=False : chaque paire est alignée en global (barème de core.comparaison) ;
    alignees=True : les séquences sont déjà alignées (même longueur, gaps « - »).
    jukes_cantor_adn : applique la correction de Jukes-Cantor (ADN uniquement).
    Retourne (noms, matrice numpy n×n symétrique, diagonale nulle)."""
    paires = list(sequences.items()) if isinstance(sequences, dict) else list(sequences)
    noms = [nom for nom, _ in paires]
    seqs = ["".join(s.split()).upper() for _, s in paires]
    if len(noms) < 2:
        raise ValueError("il faut au moins 2 séquences")
    if len(set(noms)) != len(noms):
        raise ValueError("noms de séquences en double")
    if any(not s for s in seqs):
        raise ValueError("séquence vide")
    if alignees and len({len(s) for s in seqs}) != 1:
        raise ValueError("séquences « alignées » de longueurs différentes")
    if jukes_cantor_adn and any(type_sequence(s.replace("-", "")) != "nucleotide" for s in seqs):
        raise ValueError("la correction de Jukes-Cantor ne s'applique qu'à l'ADN")
    if alignees:
        tableau = np.array([np.frombuffer(s.encode(), dtype=np.uint8) for s in seqs])
        return noms, _distances_tableau(noms, tableau, jukes_cantor_adn)
    n = len(seqs)
    matrice = np.zeros((n, n))
    for i, j in combinations(range(n), 2):
        a, b = seqs[i].replace("-", ""), seqs[j].replace("-", "")
        params, _ = choisir_bareme(a, b)
        _, a, b, _, _ = aligner_complet(a, b, "global", **params)
        try:
            d = p_distance(a, b)
            if jukes_cantor_adn:
                d = jukes_cantor(d)
        except ValueError as e:
            raise ValueError(f"{noms[i]} / {noms[j]} : {e}")
        matrice[i, j] = matrice[j, i] = d
    return noms, matrice


_GAP = ord("-")


def _distances_tableau(noms, tableau, jukes_cantor_adn=False):
    """p-distances (± Jukes-Cantor) d'un alignement codé en octets (n séquences × colonnes),
    même règle que p_distance (colonnes avec gap ignorées), calculées avec numpy."""
    n = len(noms)
    sans_gap = tableau != _GAP
    matrice = np.zeros((n, n))
    for i in range(n - 1):
        comparables = sans_gap[i] & sans_gap[i + 1:]                 # (n-i-1) × colonnes
        sites = comparables.sum(axis=1)
        differences = ((tableau[i] != tableau[i + 1:]) & comparables).sum(axis=1)
        for k, j in enumerate(range(i + 1, n)):
            if sites[k] == 0:
                raise ValueError(f"{noms[i]} / {noms[j]} : aucune colonne comparable "
                                 "(sans gap) entre les deux séquences")
            d = differences[k] / sites[k]
            if jukes_cantor_adn:
                try:
                    d = jukes_cantor(d)
                except ValueError as e:
                    raise ValueError(f"{noms[i]} / {noms[j]} : {e}")
            matrice[i, j] = matrice[j, i] = d
    return matrice


def _verifier(noms, matrice):
    m = np.asarray(matrice, dtype=float)
    n = len(noms)
    if n < 2:
        raise ValueError("il faut au moins 2 taxons")
    if m.shape != (n, n):
        raise ValueError(f"matrice {m.shape} incompatible avec {n} noms")
    if not np.allclose(m, m.T) or np.any(np.diag(m) != 0) or np.any(m < 0):
        raise ValueError("matrice non symétrique, diagonale non nulle ou distance négative")
    if len(set(noms)) != n:
        raise ValueError("noms de taxons en double")
    return m.copy()


def _feuille(nom):
    return {"nom": nom, "enfants": []}


# ---------------------------------------------------------------- UPGMA
def upgma(noms, matrice):
    """Arbre UPGMA (raciné, ultramétrique). À chaque étape, la plus petite distance
    (première rencontrée en lecture ligne par ligne) est regroupée ; le nouveau groupe
    est placé en fin de liste ; distance au groupe = moyenne pondérée par les tailles."""
    d = _verifier(noms, matrice)
    groupes = [(_feuille(nom), 1, 0.0) for nom in noms]       # (nœud, taille, hauteur)
    while len(groupes) > 1:
        n = len(groupes)
        i, j = min(((i, j) for i in range(n) for j in range(i + 1, n)), key=lambda p: d[p])
        (ni, ti, hi), (nj, tj, hj) = groupes[i], groupes[j]
        h = d[i, j] / 2
        noeud = {"nom": None, "enfants": [(ni, h - hi), (nj, h - hj)]}
        nouvelle = (d[i] * ti + d[j] * tj) / (ti + tj)
        garder = [k for k in range(n) if k not in (i, j)]
        d = np.vstack([np.hstack([d[np.ix_(garder, garder)], nouvelle[garder][:, None]]),
                       np.append(nouvelle[garder], 0.0)])
        groupes = [groupes[k] for k in garder] + [(noeud, ti + tj, h)]
    return groupes[0][0]


# ---------------------------------------------------------------- neighbor-joining
def neighbor_joining(noms, matrice):
    """Arbre neighbor-joining (Saitou & Nei), non raciné : le dernier nœud a trois enfants
    (deux pour 2 taxons). Q(i,j) = (n-2)·d(i,j) - r(i) - r(j) ; la paire de Q minimal
    (première en lecture ligne par ligne) est regroupée et placée en fin de liste.
    Les longueurs sont celles de l'algorithme (elles peuvent être négatives)."""
    d = _verifier(noms, matrice)
    noeuds = [_feuille(nom) for nom in noms]
    if len(noeuds) == 2:
        return {"nom": None, "enfants": [(noeuds[0], d[0, 1] / 2), (noeuds[1], d[0, 1] / 2)]}
    while len(noeuds) > 3:
        n = len(noeuds)
        r = d.sum(axis=1)
        i, j = min(((i, j) for i in range(n) for j in range(i + 1, n)),
                   key=lambda p: (n - 2) * d[p] - r[p[0]] - r[p[1]])
        li = d[i, j] / 2 + (r[i] - r[j]) / (2 * (n - 2))
        lj = d[i, j] - li
        noeud = {"nom": None, "enfants": [(noeuds[i], li), (noeuds[j], lj)]}
        nouvelle = (d[i] + d[j] - d[i, j]) / 2
        garder = [k for k in range(n) if k not in (i, j)]
        d = np.vstack([np.hstack([d[np.ix_(garder, garder)], nouvelle[garder][:, None]]),
                       np.append(nouvelle[garder], 0.0)])
        noeuds = [noeuds[k] for k in garder] + [noeud]
    (a, b, c), (dab, dac, dbc) = noeuds, (d[0, 1], d[0, 2], d[1, 2])
    return {"nom": None, "enfants": [(a, (dab + dac - dbc) / 2), (b, (dab + dbc - dac) / 2),
                                     (c, (dac + dbc - dab) / 2)]}


# ---------------------------------------------------------------- utilitaires
def _nom_newick(nom):
    if any(c in nom for c in "()[]':;, \t"):
        return "'" + nom.replace("'", "''") + "'"
    return nom


def _longueur(x):
    texte = f"{x:.6g}"
    return "0" if texte == "-0" else texte


def vers_newick(arbre):
    """Chaîne Newick, ex. « ((A:1,B:1)95:0.5,C:1.5); » (95 = support de bootstrap)."""
    def ecrire(noeud):
        if not noeud["enfants"]:
            return _nom_newick(noeud["nom"])
        dedans = ",".join(f"{ecrire(enfant)}:{_longueur(l)}" for enfant, l in noeud["enfants"])
        if noeud.get("nom"):
            return f"({dedans})" + _nom_newick(noeud["nom"])
        if noeud.get("support") is not None:
            return f"({dedans}){noeud['support']:.0f}"
        return f"({dedans})"
    return ecrire(arbre) + ";"


def feuilles(arbre):
    """Noms des feuilles, de gauche à droite."""
    if not arbre["enfants"]:
        return [arbre["nom"]]
    return [nom for enfant, _ in arbre["enfants"] for nom in feuilles(enfant)]


def distances_arbre(arbre):
    """Distances patristiques {(nom1, nom2): somme des branches sur le chemin}."""
    def profondeurs(noeud, base):          # {feuille: distance depuis ce nœud}
        if not noeud["enfants"]:
            return {noeud["nom"]: base}
        res = {}
        for enfant, l in noeud["enfants"]:
            res.update(profondeurs(enfant, base + l))
        return res

    resultat = {}

    def parcourir(noeud):
        if not noeud["enfants"]:
            return
        groupes = [profondeurs(enfant, l) for enfant, l in noeud["enfants"]]
        for g1, g2 in combinations(groupes, 2):
            for a, da in g1.items():
                for b, db in g2.items():
                    resultat[(a, b)] = resultat[(b, a)] = da + db
        for enfant, _ in noeud["enfants"]:
            parcourir(enfant)

    parcourir(arbre)
    return resultat


# ---------------------------------------------------------------- bootstrap
METHODES = {"upgma": upgma, "nj": neighbor_joining, "neighbor_joining": neighbor_joining}


def _fonction_methode(methode):
    if callable(methode):
        return methode
    try:
        return METHODES[methode.lower()]
    except (KeyError, AttributeError):
        raise ValueError("méthode : 'upgma' ou 'nj'")


def _noeuds_internes(arbre):
    """Nœuds internes sauf la racine."""
    for enfant, _ in arbre["enfants"]:
        if enfant["enfants"]:
            yield enfant
            yield from _noeuds_internes(enfant)


def _cle_clade(clade, tous, raciné):
    """Clé de comparaison d'un clade : l'ensemble lui-même (arbre raciné), sinon la
    bipartition, notée par le côté qui ne contient pas le premier taxon. None si triviale."""
    if raciné:
        return clade if 1 < len(clade) < len(tous) else None
    cote = clade if min(tous) not in clade else tous - clade
    return cote if 1 < len(cote) < len(tous) - 1 else None


def clades(arbre, raciné=True):
    """Clés des clades non triviaux d'un arbre (voir _cle_clade)."""
    tous = frozenset(feuilles(arbre))
    cles = (_cle_clade(frozenset(feuilles(n)), tous, raciné) for n in _noeuds_internes(arbre))
    return {c for c in cles if c is not None}


def bootstrap(sequences_alignees, methode, repetitions=100, graine=None, jukes_cantor_adn=False):
    """Bootstrap non paramétrique (Felsenstein) : les colonnes de l'alignement sont
    rééchantillonnées avec remise, l'arbre est reconstruit à chaque répétition.
    sequences_alignees : dict {nom: séquence} ou liste de (nom, séquence), même longueur.
    methode : 'upgma', 'nj' ou la fonction (upgma / neighbor_joining).
    UPGMA est raciné : on compte les clades ; NJ ne l'est pas : on compte les bipartitions.
    Retourne {frozenset des feuilles d'un nœud de l'arbre de référence : % de répétitions
    où ce clade apparaît} pour chaque nœud interne non trivial (racine exclue).
    Une répétition sans colonne comparable pour une paire (ou saturée en Jukes-Cantor)
    lève ValueError plutôt que de fausser les pourcentages."""
    fonction = _fonction_methode(methode)
    raciné = fonction is upgma
    if repetitions < 1:
        raise ValueError("au moins 1 répétition")
    noms, matrice = matrice_distances(sequences_alignees, jukes_cantor_adn, alignees=True)
    reference = fonction(noms, matrice)
    paires = (list(sequences_alignees.items()) if isinstance(sequences_alignees, dict)
              else list(sequences_alignees))
    tableau = np.array([np.frombuffer("".join(s.split()).upper().encode(), dtype=np.uint8)
                        for _, s in paires])
    tous = frozenset(noms)
    a_compter = {}
    for noeud in _noeuds_internes(reference):
        clade = frozenset(feuilles(noeud))
        cle = _cle_clade(clade, tous, raciné)
        if cle is not None:
            a_compter[clade] = cle
    comptes = dict.fromkeys(set(a_compter.values()), 0)
    rng = np.random.default_rng(graine)
    colonnes = tableau.shape[1]
    for r in range(repetitions):
        echantillon = tableau[:, rng.integers(0, colonnes, colonnes)]
        try:
            d = _distances_tableau(noms, echantillon, jukes_cantor_adn)
        except ValueError as e:
            raise ValueError(f"répétition {r + 1} : {e}")
        trouves = clades(fonction(noms, d), raciné)
        for cle in comptes:
            if cle in trouves:
                comptes[cle] += 1
    return {clade: 100.0 * comptes[cle] / repetitions for clade, cle in a_compter.items()}


def annoter(arbre, supports):
    """Copie de l'arbre où chaque nœud interne dont le clade est dans `supports`
    porte "support" (pourcentage), écrit par vers_newick."""
    if not arbre["enfants"]:
        return dict(arbre)
    copie = {"nom": arbre["nom"],
             "enfants": [(annoter(enfant, supports), l) for enfant, l in arbre["enfants"]]}
    clade = frozenset(feuilles(arbre))
    if clade in supports:
        copie["support"] = supports[clade]
    return copie
