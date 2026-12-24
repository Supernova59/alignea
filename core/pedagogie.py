"""Mode pédagogique de la programmation dynamique : d'où vient chaque case, remplissage et
retour arrière (traceback) commentés pas à pas, correction d'une matrice remplie à la main.
Logique pure, sans Qt. Le calcul lui-même est dans core/pd.py (mêmes conventions)."""
import random

from core.pd import DIAGONALE, GAUCHE, GLOBAL, HAUT, LOCAL, PAS, SEMI, ZERO, Probleme

PAR = {DIAGONALE: "la diagonale", HAUT: "le haut", GAUCHE: "la gauche"}
JUSTE, FAUX, REPORT = "juste", "faux", "report"
LONGUEUR_MAX = 40            # au-delà, la matrice devient illisible
LONGUEUR_MAX_EXERCICE = 12   # au-delà, la remplir à la main n'apprend plus rien


def nettoyer(texte):
    return "".join(texte.split()).upper()


def verifier_sequences(a, b, maximum=LONGUEUR_MAX):
    """Lève ValueError, avec un message destiné à l'étudiant, si une séquence ne convient pas."""
    for nom, seq in (("A", a), ("B", b)):
        if not seq:
            raise ValueError(f"Écris la séquence {nom} pour commencer.")
        intrus = next((c for c in seq if not ("A" <= c <= "Z")), None)
        if intrus:
            raise ValueError(f"Séquence {nom} : « {intrus} » n'est pas une lettre de séquence.")
        if len(seq) > maximum:
            raise ValueError(f"Séquence {nom} : {len(seq)} lettres, le maximum est {maximum} ici.")


def exercice_aleatoire(hasard=None, longueur=5):
    """Deux courtes séquences d'ADN apparentées : B est A avec une substitution et une délétion."""
    hasard = hasard or random.Random()
    a = [hasard.choice("ACGT") for _ in range(longueur)]
    b = list(a)
    i = hasard.randrange(longueur)
    b[i] = hasard.choice([c for c in "ACGT" if c != b[i]])
    del b[hasard.choice([k for k in range(longueur) if k != i])]
    return "".join(a), "".join(b)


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


def candidats(p, i, j, valeurs=None):
    return p.candidats(i, j, valeurs)


def origines(p, i, j):
    return p.origines(i, j)


def calculs(p, i, j, valeurs=None, avec_total=True):
    """Une ligne de texte par calcul possible pour la case (i, j)."""
    lignes = []
    for d, (depart, cout, total) in candidats(p, i, j, valeurs).items():
        if d == ZERO:
            continue
        if d == DIAGONALE:
            a, b = p.lettres(i, j)
            raison = f"{a} = {b} : match" if a == b else f"{a} ≠ {b} : mismatch"
        else:
            raison = "indel"
        fin = f" = {nombre(total)}" if avec_total else " = ?"
        lignes.append(f"{d} : {nombre(depart)} {signe(cout)}{fin}   ({raison})")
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
    ou = origines(p, i, j)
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


# ------------------------------------------------------------------ exercice
def _attendu(p, i, j, valeurs):
    """Valeur de la case si l'on part des cases voisines de l'étudiant."""
    return max(total for _, _, total in candidats(p, i, j, valeurs).values())


def corriger(p, valeurs):
    """{case: JUSTE, FAUX ou REPORT} pour les cases remplies. REPORT : calcul correct, mais
    à partir d'une case voisine fausse."""
    etats = {}
    for (i, j), v in valeurs.items():
        if v == p.matrice[i][j]:
            etats[i, j] = JUSTE
        else:
            etats[i, j] = REPORT if v == _attendu(p, i, j, valeurs) else FAUX
    return etats


def _voisines_fausses(p, i, j, valeurs):
    voisines = [(i - 1, j - 1), (i - 1, j), (i, j - 1)]
    return [c for c in voisines if c in valeurs and valeurs[c] != p.matrice[c[0]][c[1]]]


def _causes_bord(p, i, j, v):
    k = i or j
    vrai = p.matrice[i][j]
    if p.mode != GLOBAL:
        if v == k * p.indel:
            yield (f"tu as cumulé les indels comme en global. En {p.mode}, la première ligne et la "
                   "première colonne valent 0")
        return
    if v == 0:
        yield ("tu as mis 0 comme en local. En global, commencer par des gaps se paie dès le bord")
    if v == p.indel:
        yield (f"tu as compté un seul indel. Ici {k} lettres sont en face de gaps, le coût se "
               "cumule de case en case")
    if v == -vrai:
        yield "la valeur est bonne, mais pas le signe"


def _causes_interieur(p, i, j, v, valeurs):
    c = candidats(p, i, j, valeurs)
    attendu = max(t for _, _, t in c.values())
    d, s, diagonale = c[DIAGONALE]
    sans_plancher = max(t for nom, (_, _, t) in c.items() if nom != ZERO)
    a, b = p.lettres(i, j)
    if p.mode == LOCAL and v == sans_plancher:
        yield "tu as oublié le plancher : en local, un score négatif est remplacé par 0"
    for nom, (_, _, total) in c.items():
        if v == total and nom != ZERO:
            yield (f"tu as gardé le calcul par {PAR[nom]} ({nombre(total)}), mais un autre déplacement "
                   "donne plus. On garde toujours le maximum")
    if v == 0 and p.mode != LOCAL and attendu < 0:
        yield "tu as remplacé un score négatif par 0. Ce plancher n'existe qu'en local"
    if v == 0 and p.mode == LOCAL:
        yield "tu as mis 0, mais au moins un déplacement donne un score positif"
    autre = p.mismatch if a == b else p.match
    if v == max(d + autre, *(t for nom, (_, _, t) in c.items() if nom != DIAGONALE)):
        yield (f"tu as compté un mismatch, mais les deux lettres sont identiques ({a} = {b})"
               if a == b else f"tu as compté un match, mais les lettres diffèrent ({a} ≠ {b})")
    if v == d and s:
        yield (f"tu as recopié la case en diagonale sans ajouter le "
               f"{'match' if a == b else 'mismatch'} ({nombre(s)})")
    if p.indel and v in (c[HAUT][0], c[GAUCHE][0]):
        d2 = "du haut" if v == c[HAUT][0] else "de gauche"
        yield f"tu as recopié la case {d2} sans ajouter l'indel ({nombre(p.indel)})"
    if v == -attendu:
        yield "la valeur est bonne, mais pas le signe"


def diagnostiquer(p, i, j, valeurs):
    """Explique la valeur écrite en (i, j), sans donner la bonne réponse si elle est fausse.
    Les causes sont des hypothèses : au plus deux sont proposées."""
    v = valeurs[i, j]
    titre = f"Case {nom_case(p, i, j)}, tu as écrit {nombre(v)} : "
    etat = corriger(p, valeurs)[i, j]
    if etat == JUSTE:
        return titre + "c'est juste."
    fausses = _voisines_fausses(p, i, j, valeurs)
    if etat == REPORT:
        ou = " ; ".join(nom_case(p, *c) for c in fausses)
        return (titre + "ton calcul est bon, mais il part d'une case fausse.\n"
                f"Corrige d'abord : {ou}. Puis refais cette case.")
    causes = list(dict.fromkeys(
        _causes_interieur(p, i, j, v, valeurs) if i and j else _causes_bord(p, i, j, v)))[:2]
    if not causes:
        texte = "ce n'est pas la bonne valeur, et je ne reconnais pas d'erreur fréquente.\n" + (
            "Refais les calculs un par un et garde le plus grand (bouton Indice)." if i and j
            else "Relis la règle de la première ligne et de la première colonne (bouton Indice).")
    elif len(causes) == 1:
        texte = f"ce n'est pas la bonne valeur.\nErreur probable : {causes[0]}."
    else:
        texte = (f"ce n'est pas la bonne valeur.\nErreur probable : {causes[0]}.\n"
                 f"Autre possibilité : {causes[1]}.")
    if fausses:
        texte += "\nAttention, une case voisine est fausse aussi : " + " ; ".join(
            nom_case(p, *c) for c in fausses) + "."
    return titre + texte


def indice(p, i, j, valeurs):
    """Aide pour la case (i, j), sans la réponse."""
    titre = f"Indice, case {nom_case(p, i, j)}"
    if not i and not j:
        return f"{titre} : elle est donnée, le score de départ vaut 0."
    if not (i and j):
        if p.mode == LOCAL:
            return (f"{titre} : en local, l'alignement peut commencer n'importe où. "
                    "Commencer plus loin ne coûte donc rien.")
        if p.mode == SEMI:
            return (f"{titre} : en semi-global, les gaps placés avant le début d'une séquence sont "
                    "gratuits.")
        return (f"{titre} : en global, chaque lettre en face d'un gap coûte {nombre(p.indel)}. "
                "Pars de la case précédente et ajoute ce coût.")
    donnees = {(0, 0): 0, **valeurs}
    vides = [c for c in ((i - 1, j - 1), (i - 1, j), (i, j - 1)) if c not in donnees]
    if vides:
        return (f"{titre} : remplis d'abord ses voisines. Il manque "
                + " ; ".join(nom_case(p, *c) for c in vides) + ".")
    return "\n".join([f"{titre}. À partir de tes valeurs :",
                      *calculs(p, i, j, donnees, avec_total=False),
                      "Fais ces calculs et garde le plus grand résultat."])
