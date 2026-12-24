"""Mode pédagogique de la programmation dynamique : d'où vient chaque case, retour arrière
(traceback) commenté, correction d'une matrice remplie à la main. Logique pure, sans Qt.

Convention de core.pd : colonnes = séquence A, lignes = séquence B, cases (ligne, colonne)."""
import random
from dataclasses import dataclass
from functools import cached_property

from core.pd import matrice_pd

DIAGONALE, HAUT, GAUCHE, ZERO = "diagonale", "haut", "gauche", "zéro"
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


@dataclass(frozen=True)
class Probleme:
    a: str
    b: str
    mode: str = "global"
    match: int = 1
    mismatch: int = -1
    indel: int = -1

    @cached_property
    def resultat(self):
        return matrice_pd(self.a, self.b, self.mode, self.match, self.mismatch, self.indel)

    @property
    def matrice(self):
        return self.resultat["matrice"]

    def cases(self):
        """Cases à remplir, dans l'ordre de lecture ; (0, 0) est toujours donnée."""
        return [(i, j) for i in range(len(self.b) + 1) for j in range(len(self.a) + 1) if i or j]

    def lettres(self, i, j):
        return self.a[j - 1], self.b[i - 1]

    def substitution(self, i, j):
        a, b = self.lettres(i, j)
        return self.match if a == b else self.mismatch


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
    """{déplacement: (valeur de la case de départ, coût ajouté, total)} pour la case (i, j).
    `valeurs` : cases remplies par l'étudiant, préférées à la vraie matrice."""
    def lire(case):
        return (valeurs or {}).get(case, p.matrice[case[0]][case[1]])
    c = {}
    if p.mode == "local" and not (i and j):
        return {ZERO: (0, 0, 0)}
    if i and j:
        d, s = lire((i - 1, j - 1)), p.substitution(i, j)
        c[DIAGONALE] = (d, s, d + s)
    if i:
        h = lire((i - 1, j))
        c[HAUT] = (h, p.indel, h + p.indel)
    if j:
        g = lire((i, j - 1))
        c[GAUCHE] = (g, p.indel, g + p.indel)
    if p.mode == "local" or not c:
        c[ZERO] = (0, 0, 0)
    return c


def origines(p, i, j):
    """Déplacements qui donnent la valeur de la case (plusieurs en cas d'égalité)."""
    c = candidats(p, i, j)
    return [d for d, (_, _, total) in c.items() if total == p.matrice[i][j]]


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
    if p.mode == "local" and i and j:
        lignes.append("plancher : 0   (en local, un score ne descend jamais sous 0)")
    return lignes


def expliquer_case(p, i, j):
    """Pourquoi la case (i, j) a cette valeur."""
    v = p.matrice[i][j]
    titre = f"Case {nom_case(p, i, j)} : {nombre(v)}"
    if not i and not j:
        return f"{titre}\nPoint de départ : rien n'est encore aligné, le score vaut 0."
    if not (i and j):
        if p.mode == "local":
            return (f"{titre}\nInitialisation en local : la première ligne et la première colonne "
                    "valent 0, l'alignement peut commencer n'importe où.")
        k = i or j
        gaps = "1 gap" if k == 1 else f"{k} gaps"
        return (f"{titre}\nInitialisation en global : aligner les {k} premières lettres avec rien "
                f"coûte {gaps}, soit {k} × ({nombre(p.indel)}).").replace(
                    "les 1 premières lettres", "la première lettre")
    ou = origines(p, i, j)
    fin = f"On garde le plus grand : {nombre(v)}, " + (
        "le plancher." if ou == [ZERO] else "par " + " ou ".join(PAR[d] for d in ou if d != ZERO) + ".")
    return "\n".join([titre, *calculs(p, i, j), fin])


# ------------------------------------------------------------------ retour arrière
def etapes_traceback(p):
    """Étapes du retour arrière, de la case de départ à la fin. Chaque étape est un dict :
    case, ligne_a, ligne_b (alignement déjà reconstruit) et texte."""
    chemin = p.resultat["chemin"][::-1]
    i, j = chemin[0]
    score = p.matrice[i][j]
    if p.mode == "global":
        texte = (f"Départ : en global, on part toujours de la dernière case, en bas à droite. "
                 f"Son score, {nombre(score)}, est celui de l'alignement complet.")
    elif score == 0:
        return [{"case": (i, j), "ligne_a": "", "ligne_b": "",
                 "texte": "Aucune case ne dépasse 0 : ces deux séquences n'ont aucun alignement "
                          "local de score positif avec ce barème."}]
    else:
        texte = f"Départ : en local, on part du plus grand score de la matrice, {nombre(score)}."
        autres = sum(ligne.count(score) for ligne in p.matrice) - 1
        if autres:
            texte += (f" {autres} autre{'s' * (autres > 1)} case{'s' * (autres > 1)} "
                      f"{'ont' if autres > 1 else 'a'} le même score : on n'en suit qu'une ici.")
    etapes = [{"case": (i, j), "ligne_a": "", "ligne_b": "", "texte": texte}]
    la = lb = ""
    for suivante in chemin[1:]:
        d = {(1, 1): DIAGONALE, (1, 0): HAUT, (0, 1): GAUCHE}[(i - suivante[0], j - suivante[1])]
        depart, cout, total = candidats(p, i, j)[d]
        x = p.a[j - 1] if d != HAUT else "-"
        y = p.b[i - 1] if d != GAUCHE else "-"
        la, lb = x + la, y + lb
        fait = {DIAGONALE: f"{x} et {y} sont l'un en face de l'autre "
                           f"({'match' if x == y else 'mismatch'})",
                HAUT: f"{y} (séquence B) est en face d'un gap dans A",
                GAUCHE: f"{x} (séquence A) est en face d'un gap dans B"}[d]
        texte = (f"Depuis {nom_case(p, i, j)} : {nombre(total)} = {nombre(depart)} {signe(cout)}, "
                 f"obtenu par {PAR[d]}. Donc {fait}. On remonte à la case orange.")
        egaux = [o for o in origines(p, i, j) if o not in (d, ZERO)]
        if egaux:
            texte += (f" À égalité avec {' et '.join(PAR[o] for o in egaux)} : il existe un autre alignement "
                      "de même score.")
        i, j = suivante
        etapes.append({"case": (i, j), "ligne_a": la, "ligne_b": lb, "texte": texte})
    etapes[-1]["texte"] += (" Arrivée en haut à gauche : l'alignement est complet."
                            if p.mode == "global" else
                            " Cette case vaut 0 : l'alignement local s'arrête ici.")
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
    if p.mode == "local":
        if v == k * p.indel:
            yield ("tu as cumulé les indels comme en global. En local, la première ligne et la "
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
    if p.mode == "local" and v == sans_plancher:
        yield "tu as oublié le plancher : en local, un score négatif est remplacé par 0"
    for nom, (_, _, total) in c.items():
        if v == total and nom != ZERO:
            yield (f"tu as gardé le calcul par {PAR[nom]} ({nombre(total)}), mais un autre déplacement "
                   "donne plus. On garde toujours le maximum")
    if v == 0 and p.mode == "global" and attendu < 0:
        yield "tu as remplacé un score négatif par 0. Ce plancher n'existe qu'en local"
    if v == 0 and p.mode == "local":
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
        if p.mode == "local":
            return (f"{titre} : en local, l'alignement peut commencer n'importe où. "
                    "Commencer plus loin ne coûte donc rien.")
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
