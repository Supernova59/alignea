"""Programmation dynamique pas à pas : d'où vient chaque case, remplissage et retour arrière
(traceback) commentés.
Logique pure, sans Qt. Le calcul lui-même est dans core/pd.py (mêmes conventions)."""
from core.pd import DIAGONALE, GAUCHE, GLOBAL, HAUT, LOCAL, MODES, PAS, SEMI, ZERO, Probleme

PAR = {DIAGONALE: "la diagonale", HAUT: "le haut", GAUCHE: "la gauche"}
LONGUEUR_MAX = 40            # au-delà, la matrice devient illisible


def nettoyer(texte):
    return "".join(texte.split()).upper()


def verifier_sequences(a, b):
    """Lève ValueError, avec un message lisible, si une séquence ne convient pas."""
    for nom, seq in (("A", a), ("B", b)):
        if not seq:
            raise ValueError(f"Écris la séquence {nom} pour commencer.")
        intrus = next((c for c in seq if not ("A" <= c <= "Z")), None)
        if intrus:
            raise ValueError(f"Séquence {nom} : « {intrus} » n'est pas une lettre de séquence.")
        if len(seq) > LONGUEUR_MAX:
            raise ValueError(f"Séquence {nom} : {len(seq)} lettres, le maximum est {LONGUEUR_MAX} ici.")


def probleme_vers_dict(p):
    return {"a": p.a, "b": p.b, "mode": p.mode, "match": p.match, "mismatch": p.mismatch, "indel": p.indel}


def probleme_depuis_dict(d):
    """Problème enregistré dans une session ; ValueError s'il est invalide."""
    try:
        nombres = [d[c] for c in ("match", "mismatch", "indel")]
        valide = (isinstance(d["a"], str) and isinstance(d["b"], str) and d["mode"] in MODES and all(
            isinstance(v, int) and not isinstance(v, bool) and -20 <= v <= 20 for v in nombres))
    except (KeyError, TypeError):
        valide = False
    if not valide or nombres[0] < 0 or nombres[1] > 0 or nombres[2] > 0:
        raise ValueError("séquences ou barème illisibles")
    verifier_sequences(d["a"], d["b"])
    return Probleme(d["a"], d["b"], d["mode"], *nombres)


def signe(n):
    return f"+ {n}" if n >= 0 else f"− {-n}"


def nombre(n):
    return str(n).replace("-", "−")


def titre_colonne(p, j):
    return f"{p.a[j - 1]}{j}" if j else "–"


def titre_ligne(p, i):
    return f"{p.b[i - 1]}{i}" if i else "–"


def nom_case(p, i, j):
    return f"ligne {titre_ligne(p, i)}, colonne {titre_colonne(p, j)}"


def calculs(p, i, j):
    """Une ligne de texte par calcul possible pour la case (i, j)."""
    lignes = []
    for d, (depart, cout, total) in p.candidats(i, j).items():
        if d == ZERO:
            continue
        if d == DIAGONALE:
            a, b = p.lettres(i, j)
            raison = f"{a} = {b} : match" if a == b else f"{a} ≠ {b} : mismatch"
        else:
            raison = "indel"
        lignes.append(f"{d} : {nombre(depart)} {signe(cout)} = {nombre(total)}   ({raison})")
    if p.mode == LOCAL and i and j:
        lignes.append("plancher : 0   (en local, un score ne descend jamais sous 0)")
    return lignes


def expliquer_case(p, i, j):
    """Pourquoi la case (i, j) a cette valeur."""
    v = p.matrice[i][j]
    titre = f"Case {nom_case(p, i, j)} : {nombre(v)}"
    if not i and not j:
        return f"{titre}\nPoint de départ : rien n'est encore aligné, le score vaut 0."
    if not (i and j):
        if p.mode == LOCAL:
            return (f"{titre}\nInitialisation en local : la première ligne et la première colonne "
                    "valent 0, l'alignement peut commencer n'importe où.")
        if p.mode == SEMI:
            return (f"{titre}\nInitialisation en semi-global : la première ligne et la première "
                    "colonne valent 0, car les gaps placés aux extrémités sont gratuits.")
        k = i or j
        gaps = "1 gap" if k == 1 else f"{k} gaps"
        return (f"{titre}\nInitialisation en global : aligner les {k} premières lettres avec rien "
                f"coûte {gaps}, soit {k} × ({nombre(p.indel)}).").replace(
                    "les 1 premières lettres", "la première lettre")
    ou = p.origines(i, j)
    fin = f"On garde le plus grand : {nombre(v)}, " + (
        "le plancher." if ou == [ZERO] else "par " + " ou ".join(PAR[d] for d in ou if d != ZERO) + ".")
    return "\n".join([titre, *calculs(p, i, j), fin])


# ------------------------------------------------------------------ pas à pas
# Une étape est un dict : phase, case (la case du moment), sources (cases lues par le calcul),
# retenues (celles qui donnent le maximum), ligne_a et ligne_b (alignement déjà reconstruit), texte.
LIGNE, COLONNE, CASE, RETOUR = "première ligne", "première colonne", "case", "retour"


def _voisines(p, i, j, deplacements):
    return [(i - PAS[d][0], j - PAS[d][1]) for d in deplacements if d != ZERO]


def _etape(phase, case, texte, sources=(), retenues=(), ligne_a="", ligne_b=""):
    return {"phase": phase, "case": case, "sources": list(sources), "retenues": list(retenues),
            "ligne_a": ligne_a, "ligne_b": ligne_b, "texte": texte}


def est_remplie(etape, i, j):
    """La case (i, j) est-elle déjà calculée à cette étape ?"""
    if etape["phase"] == LIGNE:
        return i == 0
    if etape["phase"] == COLONNE:
        return not (i and j)
    return etape["phase"] == RETOUR or not (i and j) or (i, j) <= etape["case"]


def etapes_remplissage(p):
    """Première ligne, première colonne, puis chaque case dans l'ordre de lecture."""
    if p.mode == GLOBAL:
        regle = (f"chaque lettre placée en face d'un gap coûte {nombre(p.indel)}, et le coût se cumule "
                 "de case en case")
    elif p.mode == SEMI:
        regle = "elle vaut 0 partout, car en semi-global les gaps placés aux extrémités sont gratuits"
    else:
        regle = "elle vaut 0 partout, car en local l'alignement peut commencer n'importe où"
    etapes = [
        _etape(LIGNE, (0, 0), "Première ligne (aucune lettre de B n'est encore utilisée) : " + regle + "."),
        _etape(COLONNE, (0, 0), "Première colonne (aucune lettre de A n'est encore utilisée) : "
               + regle + ".")]
    for i, j in p.cases():
        if i and j:
            etapes.append(_etape(CASE, (i, j), expliquer_case(p, i, j),
                                 _voisines(p, i, j, p.candidats(i, j)),
                                 _voisines(p, i, j, p.origines(i, j))))
    return etapes


def _texte_depart(p, i, j):
    score = nombre(p.matrice[i][j])
    if p.mode == GLOBAL:
        return ("Départ : en global, on part toujours de la dernière case, en bas à droite. "
                f"Son score, {score}, est celui de l'alignement complet.")
    if p.mode == LOCAL:
        texte = f"Départ : en local, on part du plus grand score de la matrice, {score}."
    else:
        texte = (f"Départ : en semi-global, on part du plus grand score de la dernière ligne et de la "
                 f"dernière colonne, {score}.")
        reste = p.a[j:] or p.b[i:]
        if reste:
            texte += (f" Les lettres qui restent après cette case ({reste}, séquence "
                      f"{'A' if p.a[j:] else 'B'}) sont en face de gaps gratuits.")
    autres = len(p.departs) - 1
    if autres:
        s = "s" * (autres > 1)
        texte += (f" {autres} autre{s} case{s} {'ont' if autres > 1 else 'a'} le même score : "
                  "choisis un autre chemin pour partir de là.")
    return texte


def _texte_arrivee(p, i, j):
    if p.mode == GLOBAL:
        return " Arrivée en haut à gauche : l'alignement est complet."
    if p.mode == LOCAL:
        return " Cette case vaut 0 : l'alignement local s'arrête ici."
    debut = p.a[:j] or p.b[:i]
    return " On a atteint le bord : l'alignement est complet." + (
        f" Les premières lettres ({debut}, séquence {'A' if j else 'B'}) sont en face de gaps gratuits."
        if debut else "")


def etapes_traceback(p, chemin=None):
    """Étapes du retour arrière le long d'un chemin optimal (par défaut, celui de matrice_pd)."""
    chemin = chemin or p.resultat["chemin"]
    i, j = chemin[-1]
    if p.mode == LOCAL and p.matrice[i][j] == 0:
        return [_etape(RETOUR, (i, j), "Aucune case ne dépasse 0 : ces deux séquences n'ont aucun "
                       "alignement local de score positif avec ce barème.")]

    def lignes(k):
        """Alignement déjà reconstruit : les colonnes de chemin[k:]."""
        if p.mode == SEMI and k:            # le début libre n'est connu qu'à l'arrivée
            (i0, j0), (la, lb) = chemin[k], p.alignement(chemin[k:])
            return la[i0 + j0:], lb[i0 + j0:]
        return p.alignement(chemin[k:])

    fin = len(chemin) - 1
    etapes = [_etape(RETOUR, (i, j), _texte_depart(p, i, j), (), (), *lignes(fin))]
    for k in range(fin - 1, -1, -1):
        suivante = chemin[k]
        d = next(nom for nom, pas in PAS.items() if pas == (i - suivante[0], j - suivante[1]))
        depart, cout, total = p.candidats(i, j)[d]
        x = p.a[j - 1] if d != HAUT else "-"
        y = p.b[i - 1] if d != GAUCHE else "-"
        fait = {DIAGONALE: f"{x} et {y} sont l'un en face de l'autre "
                           f"({'match' if x == y else 'mismatch'})",
                HAUT: f"{y} (séquence B) est en face d'un gap dans A",
                GAUCHE: f"{x} (séquence A) est en face d'un gap dans B"}[d]
        texte = (f"Depuis {nom_case(p, i, j)} : {nombre(total)} = {nombre(depart)} {signe(cout)}, "
                 f"obtenu par {PAR[d]}. Donc {fait}. On passe à la case marquée ●.")
        egaux = [o for o in p.origines(i, j) if o not in (d, ZERO)]
        if egaux:
            texte += (f" À égalité avec {' et '.join(PAR[o] for o in egaux)} : il existe un autre "
                      "alignement de même score.")
        sources = _voisines(p, i, j, p.candidats(i, j))
        retenues = _voisines(p, i, j, p.origines(i, j))
        i, j = suivante
        etapes.append(_etape(RETOUR, (i, j), texte, sources, retenues, *lignes(k)))
    etapes[-1]["texte"] += _texte_arrivee(p, i, j)
    return etapes
