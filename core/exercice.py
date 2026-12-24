"""Exercice de programmation dynamique : tirage reproductible, copie de l'étudiant (matrice,
chemin, score, alignement), correction, indices progressifs et bilan. Logique pure, sans Qt.

Principe : dire où est l'erreur et pourquoi, sans donner la réponse tant qu'elle n'est pas
demandée. Tout chemin et tout alignement optimal est accepté, pas seulement celui d'Alignea."""
import random
from collections import namedtuple

from core import pedagogie as pg
from core.pd import DIAGONALE, GAUCHE, GLOBAL, HAUT, LOCAL, MODES, PAS, SEMI, Probleme
from core.pedagogie import FAUX, JUSTE, REPORT, nombre, nom_case

Niveau = namedtuple("Niveau", "longueurs modes baremes")
NIVEAUX = {
    "débutant": Niveau((3, 4), (GLOBAL,), ((1, -1, -1),)),
    "intermédiaire": Niveau((4, 5, 6), (GLOBAL, LOCAL), ((1, -1, -1), (1, -1, -2), (2, -1, -2))),
    "avancé": Niveau((6, 7, 8), MODES, ((2, -1, -2), (3, -2, -3), (1, -2, -1), (2, -3, -2))),
}
GRAINE_MAX = 9999
MATRICE, CHEMIN, REPONSE = PARTIES = ("matrice", "chemin", "réponse")

Correction = namedtuple("Correction", "juste texte case", defaults=(None,))


def generer(niveau, graine):
    """Problème du niveau donné ; même niveau et même graine : même exercice, sur toute machine
    (seul random.random() est garanti d'une version de Python à l'autre)."""
    n = NIVEAUX[niveau]
    hasard = random.Random(f"{niveau}/{graine}")

    def choisir(choix):
        return choix[int(hasard.random() * len(choix))]
    longueur, mode, bareme = choisir(n.longueurs), choisir(n.modes), choisir(n.baremes)
    a = [choisir("ACGT") for _ in range(longueur)]
    b = list(a)                                   # B : A avec une substitution et une délétion
    i = choisir(range(longueur))
    b[i] = choisir([c for c in "ACGT" if c != a[i]])
    del b[choisir([k for k in range(longueur) if k != i])]
    if mode == SEMI:                              # et décalée, pour que les bouts dépassent
        b = b[1:] + [choisir("ACGT"), choisir("ACGT")]
    return Probleme("".join(a), "".join(b), mode, *bareme)


# ------------------------------------------------ chemin
_DU = {DIAGONALE: "de la diagonale", HAUT: "du haut", GAUCHE: "de la gauche"}
_DEPART = {
    GLOBAL: "en global, le retour arrière part toujours de la dernière case, en bas à droite",
    SEMI: "en semi-global, il part du plus grand score de la dernière ligne et de la dernière colonne",
    LOCAL: "en local, il part du plus grand score de toute la matrice",
}


def _sans_bords_gratuits(p, cases):
    """En semi-global, longer le bord ne coûte rien : ces cases sont acceptées et ignorées."""
    n, m = len(p.b), len(p.a)
    cases = list(cases)
    while len(cases) > 1 and cases[0] not in p.departs and (
            cases[0][0] == cases[1][0] == n or cases[0][1] == cases[1][1] == m):
        cases.pop(0)
    while len(cases) > 1 and (cases[-1][0] == cases[-2][0] == 0 or cases[-1][1] == cases[-2][1] == 0):
        cases.pop()
    return cases


def corriger_chemin(p, cases):
    """Correction d'un chemin tracé, donné dans n'importe quel ordre."""
    if not p.nombre_chemins:
        return Correction(not cases, "Aucun score n'est positif : en local, il n'y a donc aucun chemin à "
                          "tracer." + (" Efface-le." if cases else ""), next(iter(cases), None))
    if not cases:
        return Correction(False, "Aucune case n'est marquée. Commence par la case de départ : "
                          + _DEPART[p.mode] + ".")
    cases = sorted(cases, key=lambda c: (-c[0] - c[1], c))
    if p.mode == SEMI:
        cases = _sans_bords_gratuits(p, cases)
    if cases[0] not in p.departs:
        return Correction(False, f"Le chemin ne part pas de la bonne case. Tu pars de {nom_case(p, *cases[0])}, "
                          f"mais {_DEPART[p.mode]}.", cases[0])
    for (i, j), suivante in zip(cases, cases[1:]):
        d = next((nom for nom, pas in PAS.items() if pas == (i - suivante[0], j - suivante[1])), None)
        if d is None:
            return Correction(False, f"Le chemin est coupé entre {nom_case(p, i, j)} et {nom_case(p, *suivante)}. "
                              "Chaque pas va vers une case voisine : en diagonale, en haut ou à gauche.",
                              suivante)
        if d not in p.origines(i, j):
            if p.mode == LOCAL and p.matrice[i][j] == 0:
                return Correction(False, f"Le chemin continue après la case {nom_case(p, i, j)}, qui vaut 0. "
                                  "En local, il s'arrête au premier 0.", suivante)
            depart, cout, total = p.candidats(i, j)[d]
            return Correction(False, f"La valeur de la case {nom_case(p, i, j)} ({nombre(p.matrice[i][j])}) ne vient "
                              f"pas {_DU[d]} : {nombre(depart)} {pg.signe(cout)} = {nombre(total)}. "
                              "Cherche la voisine dont le calcul redonne cette valeur.", suivante)
    i, j = cases[-1]
    if p.arrivee(i, j):
        return Correction(True, "Chemin juste. " + _autres_chemins(p))
    if p.mode == LOCAL:
        # beaucoup d'étudiants n'entourent pas le 0 final : les lettres alignées sont les mêmes
        if any(p.matrice[k][l] == 0 for k, l in pg._voisines(p, i, j, p.origines(i, j))):
            return Correction(True, "Chemin juste. Il s'arrête à la case qui vaut 0, juste avant ta "
                              "dernière case. " + _autres_chemins(p))
        fin = "En local, on remonte jusqu'à une case qui vaut 0."
    elif p.mode == SEMI:
        fin = "En semi-global, on remonte jusqu'à la première ligne ou la première colonne."
    else:
        fin = "En global, on remonte jusqu'à la case en haut à gauche : toutes les lettres sont alignées."
    return Correction(False, f"Le début est juste, mais le chemin s'arrête trop tôt. {fin}", (i, j))


def _autres_chemins(p):
    n = p.nombre_chemins
    return ("C'est le seul chemin optimal." if n == 1 else
            f"Il existe {n} chemins optimaux de même score : le tien est l'un d'eux.")


# ------------------------------------------------ score et alignement
def corriger_score(p, score):
    vrai = p.resultat["score"]
    if score == vrai:
        return Correction(True, f"Score juste : {nombre(vrai)}.")
    texte = f"Le score {nombre(score)} n'est pas le bon. "
    derniere, plus_grand = p.matrice[-1][-1], max(map(max, p.matrice))
    if p.mode == GLOBAL and score == plus_grand:
        texte += "Tu as pris le plus grand score de la matrice, comme en local. "
    elif p.mode != GLOBAL and score == derniere:
        texte += "Tu as pris la dernière case, comme en global. "
    elif p.mode == SEMI and score == plus_grand:
        texte += "Tu as cherché dans toute la matrice, comme en local. "
    return Correction(False, texte + "Le score se lit dans la case de départ du retour arrière : "
                      + _DEPART[p.mode] + ".")


def lire_ligne(texte):
    """Ligne d'alignement saisie : espaces retirés, tirets de toute sorte lus comme des gaps."""
    return "".join("-" if c in "–—−_." else c for c in texte.upper() if not c.isspace())


def corriger_alignement(p, la, lb):
    la, lb = lire_ligne(la), lire_ligne(lb)
    if not p.nombre_chemins:
        return Correction(not (la or lb), "Aucun alignement local n'a un score positif : les deux lignes "
                          "restent vides.")
    if not (la and lb):
        return Correction(False, "Écris les deux lignes de l'alignement, avec un tiret pour chaque gap.")
    if len(la) != len(lb):
        return Correction(False, f"Les deux lignes n'ont pas la même longueur ({len(la)} et {len(lb)}). Chaque "
                          "lettre doit être en face d'une lettre ou d'un tiret.")
    if any(x == y == "-" for x, y in zip(la, lb)):
        return Correction(False, "Une colonne contient deux tirets : un gap est toujours en face d'une lettre.")
    for nom, ligne, seq in (("A", la, p.a), ("B", lb, p.b)):
        lettres = ligne.replace("-", "")
        if p.mode == LOCAL and lettres not in seq:
            return Correction(False, f"Ligne {nom} : « {lettres} » n'est pas un morceau de la séquence {nom} "
                              f"({seq}).")
        if p.mode != LOCAL and lettres != seq:
            detail = (" En semi-global, écris aussi les lettres qui dépassent, en face de tirets."
                      if p.mode == SEMI and lettres in seq else "")
            return Correction(False, f"Ligne {nom} : sans les tirets, on doit retrouver toute la séquence "
                              f"{nom} ({seq}).{detail}")
    score = p.noter(la, lb)
    if score == p.resultat["score"]:
        return Correction(True, "Alignement juste : son score est le meilleur possible.")
    return Correction(False, f"Cet alignement est possible, mais il vaut {nombre(score)} : un autre fait mieux. "
                      "Relis ton chemin : diagonale = deux lettres face à face, haut = gap dans A, "
                      "gauche = gap dans B.")


# ------------------------------------------------ copie de l'étudiant
class Exercice:
    """Tout ce que l'étudiant a fait sur un problème."""

    def __init__(self, probleme, niveau=None, graine=None):
        self.probleme, self.niveau, self.graine = probleme, niveau, graine
        self.effacer()

    def effacer(self):
        self.valeurs = {}           # {case: valeur écrite}
        self.verifiees = set()      # cases dont la correction est affichée
        self.premieres = {}         # {case: état à sa première vérification}
        self.donnees = set()        # cases révélées (correction ou solution)
        self.indices = {}           # {case: niveau d'indice atteint}
        self.chemin = []
        self.score = None
        self.ligne_a = self.ligne_b = ""
        self.essais = dict.fromkeys(PARTIES, 0)
        self.reussies = set()       # parties justes
        self.solutions = set()      # parties dont la solution a été demandée

    @property
    def commence(self):
        return bool(self.valeurs or self.chemin or self.score is not None or self.ligne_a or self.ligne_b)

    # matrice
    def ecrire(self, case, valeur):
        """valeur : entier, ou None pour effacer."""
        if valeur is None:
            self.valeurs.pop(case, None)
        else:
            self.valeurs[case] = valeur
        self.verifiees.discard(case)
        self.donnees.discard(case)
        self.reussies.discard(MATRICE)

    def etats(self):
        """États des cases dont la correction est affichée."""
        return {c: e for c, e in pg.corriger(self.probleme, self.valeurs).items() if c in self.verifiees}

    def verifier_matrice(self):
        """États de toutes les cases remplies."""
        self.verifiees = set(self.valeurs)
        etats = self.etats()
        self.essais[MATRICE] += 1
        for case, etat in etats.items():
            if case not in self.donnees:
                self.premieres.setdefault(case, etat)
        if len(etats) == len(self.probleme.cases()) and set(etats.values()) == {JUSTE}:
            self.reussies.add(MATRICE)
        return etats

    def indice(self, case):
        """Aide de plus en plus précise : la règle, les calculs à faire, puis leurs résultats."""
        p, (i, j) = self.probleme, case
        if case == (0, 0):
            return pg.indice(p, 0, 0, self.valeurs)
        titre = f"Indice {{}} sur {3 if i and j else 2}, case {nom_case(p, i, j)}"
        niveau = self.indices.get(case, 0) + 1
        if niveau == 1:
            self.indices[case] = 1
            if i and j:
                regle = ("Compare trois calculs : la case en diagonale plus le match ou le mismatch, la case du "
                         "haut plus l'indel, la case de gauche plus l'indel. Garde le plus grand"
                         + (", ou 0 si tous sont négatifs." if p.mode == LOCAL else "."))
            else:
                regle = "Cette case est au bord : une seule des deux séquences a déjà des lettres. " + (
                    "Demande-toi si ces lettres, en face de gaps, coûtent quelque chose dans ce mode.")
            return f"{titre.format(1)}\n{regle}\nBesoin de plus ? Clique encore sur Indice."
        donnees = {(0, 0): 0, **self.valeurs}
        if i and j and any(c not in donnees for c in ((i - 1, j - 1), (i - 1, j), (i, j - 1))):
            return pg.indice(p, i, j, self.valeurs)          # voisines à remplir d'abord
        niveau = min(niveau, 3 if i and j else 2)
        self.indices[case] = niveau
        if niveau == 2:
            texte = pg.indice(p, i, j, self.valeurs)
            return titre.format(2) + texte[texte.index(nom_case(p, i, j)) + len(nom_case(p, i, j)):]
        return "\n".join([titre.format(3) + ". À partir de tes valeurs :",
                          *pg.calculs(p, i, j, donnees), "Il ne reste qu'à garder le plus grand."])

    def corriger_case(self, case):
        """Révèle une case : explication complète, comptée dans le bilan."""
        if case != (0, 0):
            self.donnees.add(case)
            self.valeurs[case] = self.probleme.matrice[case[0]][case[1]]
            self.verifiees.add(case)
        return pg.expliquer_case(self.probleme, *case)

    # chemin, score et alignement
    def marquer(self, case):
        """Ajoute la case au chemin, ou l'en retire."""
        if case in self.chemin:
            self.chemin.remove(case)
        else:
            self.chemin.append(case)
        self.reussies.discard(CHEMIN)

    def verifier_chemin(self):
        self.essais[CHEMIN] += 1
        r = corriger_chemin(self.probleme, self.chemin)
        if r.juste:
            self.reussies.add(CHEMIN)
        return r

    def repondre(self, score=None, ligne_a="", ligne_b=""):
        if (score, ligne_a, ligne_b) != (self.score, self.ligne_a, self.ligne_b):
            self.score, self.ligne_a, self.ligne_b = score, ligne_a, ligne_b
            self.reussies.discard(REPONSE)

    def verifier_reponse(self):
        """(correction du score, correction de l'alignement)."""
        self.essais[REPONSE] += 1
        s = (corriger_score(self.probleme, self.score) if self.score is not None else
             Correction(False, "Écris aussi le score de l'alignement."))
        a = corriger_alignement(self.probleme, self.ligne_a, self.ligne_b)
        if s.juste and a.juste:
            self.reussies.add(REPONSE)
        return s, a

    def montrer_solution(self, partie):
        """Complète la partie avec la solution. En matrice, les cases déjà justes restent à l'étudiant."""
        p = self.probleme
        if partie not in self.reussies:
            self.solutions.add(partie)
        if partie == MATRICE:
            for i, j in p.cases():
                if self.valeurs.get((i, j)) != p.matrice[i][j]:
                    self.valeurs[i, j] = p.matrice[i][j]
                    self.donnees.add((i, j))
            self.verifiees = set(self.valeurs)
        elif partie == CHEMIN:
            self.chemin = list(p.resultat["chemin"]) if p.nombre_chemins else []
        else:
            r = p.resultat
            self.score, self.ligne_a, self.ligne_b = r["score"], r["ligne_a"], r["ligne_b"]
        self.reussies.add(partie)

    # bilan
    @property
    def termine(self):
        return self.reussies == set(PARTIES)

    def bilan(self):
        """Lignes de texte : résultats, aides utilisées, points à revoir."""
        p, total = self.probleme, len(self.probleme.cases())
        compte = {e: sum(x == e for x in self.premieres.values()) for e in (JUSTE, FAUX, REPORT)}

        def s(n, mot):
            return f"{n} {mot}{'s' * (n > 1)}"

        lignes = [f"Matrice : {s(compte[JUSTE], 'case')} sur {total} juste{'s' * (compte[JUSTE] > 1)} à la "
                  "première vérification."]
        if compte[FAUX]:
            lignes.append(f"   {s(compte[FAUX], 'erreur')} de calcul"
                          + (f", {s(compte[REPORT], 'report')} (calcul bon, mais à partir d'une case fausse)"
                             if compte[REPORT] else "") + ".")
        for partie, nom in ((CHEMIN, "Chemin"), (REPONSE, "Score et alignement")):
            n = self.essais[partie]
            lignes.append(f"{nom} : " + (
                "solution affichée." if partie in self.solutions else
                "pas encore réussi." if partie not in self.reussies else
                "réussi du premier coup." if n <= 1 else f"réussi au {n}e essai."))
        aides = [s(sum(self.indices.values()), "indice")] if self.indices else []
        if self.donnees:
            aides.append(s(len(self.donnees), "case") + " donnée" + "s" * (len(self.donnees) > 1))
        lignes.append("Aide utilisée : " + (", ".join(aides) if aides else "aucune") + ".")

        fausses = [c for c, e in self.premieres.items() if e == FAUX]
        revoir = []
        if any(not (i and j) for i, j in fausses):
            revoir.append("l'initialisation de la première ligne et de la première colonne en " + p.mode)
        if any(i and j for i, j in fausses):
            revoir.append("le calcul d'une case : trois candidats, on garde le plus grand"
                          + (", jamais sous 0" if p.mode == LOCAL else ""))
        if CHEMIN in self.solutions or self.essais[CHEMIN] > 1:
            revoir.append("le retour arrière : " + _DEPART[p.mode])
        if REPONSE in self.solutions or self.essais[REPONSE] > 1:
            revoir.append("la lecture du chemin : diagonale = deux lettres, haut = gap dans A, "
                          "gauche = gap dans B")
        if revoir:
            lignes += ["À revoir :"] + [f"   • {x}" for x in revoir]
        elif self.termine and not self.indices and not self.donnees and not self.solutions:
            lignes.append("Rien à revoir : tu peux monter d'un niveau ou changer de mode.")
        return lignes

    # enregistrement (session)
    def vers_dict(self):
        return {**probleme_vers_dict(self.probleme), "niveau": self.niveau, "graine": self.graine,
                "valeurs": [[*c, v] for c, v in sorted(self.valeurs.items())],
                "verifiees": sorted(map(list, self.verifiees)), "donnees": sorted(map(list, self.donnees)),
                "premieres": [[*c, e] for c, e in sorted(self.premieres.items())],
                "indices": [[*c, n] for c, n in sorted(self.indices.items())],
                "chemin": [list(c) for c in self.chemin], "score": self.score,
                "ligne_a": self.ligne_a, "ligne_b": self.ligne_b, "essais": dict(self.essais),
                "reussies": sorted(self.reussies), "solutions": sorted(self.solutions)}

    @classmethod
    def depuis_dict(cls, d):
        """ValueError si le contenu n'est pas celui d'un exercice valide."""
        def exiger(condition):
            if not condition:
                raise ValueError("exercice illisible")

        def entier(v, mini=-10 ** 6, maxi=10 ** 6):
            return isinstance(v, int) and not isinstance(v, bool) and mini <= v <= maxi

        exiger(isinstance(d, dict))
        p = probleme_depuis_dict(d)
        pg.verifier_sequences(p.a, p.b, pg.LONGUEUR_MAX_EXERCICE)
        e = cls(p, d.get("niveau"), d.get("graine"))
        exiger(e.niveau is None or (isinstance(e.niveau, str) and e.niveau in NIVEAUX))
        exiger(e.graine is None or entier(e.graine, 0))
        cases = {(0, 0), *p.cases()}

        def lire(cle, suite=None):
            """[[i, j, …]] → {case: suite} ou liste de cases."""
            brut = d.get(cle, [])
            taille = 2 if suite is None else 3
            exiger(isinstance(brut, list) and all(
                isinstance(x, list) and len(x) == taille and entier(x[0]) and entier(x[1])
                and (x[0], x[1]) in cases and (suite is None or suite(x[2])) for x in brut))
            return [tuple(x) for x in brut] if suite is None else {(i, j): v for i, j, v in brut}

        e.valeurs = lire("valeurs", entier)
        e.premieres = lire("premieres", lambda v: v in (JUSTE, FAUX, REPORT))
        e.indices = lire("indices", lambda v: entier(v, 1, 3))
        exiger((0, 0) not in e.valeurs)
        e.verifiees = set(lire("verifiees")) & set(e.valeurs)
        e.donnees = set(lire("donnees")) & set(e.valeurs)
        e.chemin = list(dict.fromkeys(lire("chemin")))
        e.score = d.get("score")
        exiger(e.score is None or entier(e.score))
        e.ligne_a, e.ligne_b = d.get("ligne_a", ""), d.get("ligne_b", "")
        exiger(all(isinstance(x, str) and len(x) <= 200 for x in (e.ligne_a, e.ligne_b)))
        essais, reussies, solutions = d.get("essais", {}), d.get("reussies", []), d.get("solutions", [])
        exiger(isinstance(essais, dict) and all(entier(v, 0) for v in essais.values()))
        e.essais.update({k: v for k, v in essais.items() if k in PARTIES})
        exiger(all(isinstance(x, list) and all(y in PARTIES for y in x) for x in (reussies, solutions)))
        e.reussies, e.solutions = set(reussies), set(solutions)
        return e


VUES = ("comprendre", "exercice")


def etat(probleme, vue, partie=MATRICE, exercice=None):
    """Écran « Programmation dynamique » à enregistrer dans une session."""
    return {"probleme": probleme_vers_dict(probleme), "vue": vue, "partie": partie,
            "exercice": exercice.vers_dict() if exercice else None}


def lire_etat(d):
    """(problème, vue, partie, Exercice ou None) ; ValueError si le contenu est invalide."""
    if not isinstance(d, dict) or d.get("vue") not in VUES or not isinstance(d.get("partie", MATRICE), str):
        raise ValueError("état illisible")
    p, exercice = probleme_depuis_dict(d.get("probleme")), d.get("exercice")
    return p, d["vue"], d.get("partie", MATRICE), Exercice.depuis_dict(exercice) if exercice else None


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
        raise ValueError("exercice illisible")
    pg.verifier_sequences(d["a"], d["b"])
    return Probleme(d["a"], d["b"], d["mode"], *nombres)
