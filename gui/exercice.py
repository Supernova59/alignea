"""« M'exercer » : l'étudiant remplit la matrice, trace le chemin, donne le score et l'alignement.
Corrections, indices et bilan viennent de core/exercice.py."""
import random

from PySide6.QtCore import QRegularExpression
from PySide6.QtGui import QRegularExpressionValidator
from PySide6.QtWidgets import (QButtonGroup, QComboBox, QGridLayout, QLabel, QLineEdit, QSpinBox,
                               QVBoxLayout, QWidget)

from core import pedagogie as pg
from core.exercice import CHEMIN, GRAINE_MAX, MATRICE, NIVEAUX, PARTIES, REPONSE, Exercice, generer
from gui.matrice import CHEMIN as MARQUE_CHEMIN
from gui.matrice import CHOISIE, CORRECTIONS, DONNEE, Pile, bouton, rangee
from gui.theme import police_mono

BILAN = "bilan"
ONGLETS = {MATRICE: "1. Matrice", CHEMIN: "2. Chemin", REPONSE: "3. Score et alignement", BILAN: "Bilan"}


class PanneauExercice(QWidget):
    def __init__(self, page):
        super().__init__()
        self.page, self.table = page, page.table
        self.exercice = None
        self.copies = {}            # {Probleme: Exercice} : rien n'est perdu en changeant d'exercice
        self.partie = MATRICE
        self.annulable = None       # copie d'avant « Recommencer » ou « Voir la solution »
        self.chemin_corrige = None  # True/False après vérification, None sinon

        self.niveau = QComboBox()
        self.niveau.addItems(list(NIVEAUX))
        self.numero = QSpinBox()
        self.numero.setRange(1, GRAINE_MAX)
        self.numero.setKeyboardTracking(False)
        self.numero.setToolTip("Même niveau et même numéro : même exercice, pour le refaire ou le partager")
        self.origine = QLabel("")
        self.origine.setObjectName("note")
        self.niveau.currentIndexChanged.connect(self.tirer)
        self.numero.valueChanged.connect(self.tirer)
        tirage = rangee(QLabel("Niveau"), self.niveau, QLabel("Exercice n°"), self.numero,
                        bouton("Au hasard", self.au_hasard, "Tire un nouvel exercice de ce niveau"), self.origine)

        self.onglets, self.groupe = {}, QButtonGroup(self)
        for cle, nom in ONGLETS.items():
            b = self.onglets[cle] = bouton(nom, lambda c=cle: self.aller(c))
            b.setCheckable(True)
            self.groupe.addButton(b)

        self.b_verifier = bouton("Vérifier", self.verifier_matrice, "Corrige les cases déjà remplies")
        self.b_indice = bouton("Indice", self.montrer_indice,
                               "Une aide pour la case choisie, plus précise à chaque clic")
        self.b_correction = bouton("Correction de la case", self.montrer_correction,
                                   "Donne la réponse pour la case choisie")
        self.b_solution = bouton("Voir la solution", lambda: self.solution(MATRICE))
        self.b_recommencer = bouton("Recommencer", self.recommencer)
        self.b_annuler = bouton("Annuler", self.annuler, "Revient à ta copie d'avant")
        self.b_annuler_2 = bouton("Annuler", self.annuler, "Revient à ta copie d'avant")
        self.b_annuler_3 = bouton("Annuler", self.annuler, "Revient à ta copie d'avant")
        self.b_verifier_chemin = bouton("Vérifier le chemin", self.verifier_chemin)
        self.b_verifier_reponse = bouton("Vérifier la réponse", self.verifier_reponse)

        self.score, self.ligne_a, self.ligne_b = QLineEdit(), QLineEdit(), QLineEdit()
        self.score.setValidator(QRegularExpressionValidator(QRegularExpression("[-+]?\\d{1,4}"), self.score))
        self.score.setMaximumWidth(80)
        self.score.setAccessibleName("Score")
        for ligne, nom in ((self.ligne_a, "A"), (self.ligne_b, "B")):
            ligne.setFont(police_mono())
            ligne.setMaxLength(60)
            ligne.setAccessibleName(f"Ligne {nom} de l'alignement")
            ligne.setPlaceholderText(f"séquence {nom}, avec un tiret pour chaque gap")
        for champ in (self.score, self.ligne_a, self.ligne_b):
            champ.textEdited.connect(self._reponse_ecrite)
            champ.returnPressed.connect(self.verifier_reponse)
        reponse = QWidget()
        grille = QGridLayout(reponse)
        grille.setContentsMargins(0, 0, 0, 0)
        for k, (nom, champ) in enumerate((("Score", self.score), ("A", self.ligne_a), ("B", self.ligne_b))):
            grille.addWidget(QLabel(nom), k, 0)
            grille.addWidget(champ, k, 1)
        grille.addWidget(rangee(self.b_verifier_reponse, bouton("Voir la solution", lambda: self.solution(REPONSE)),
                                self.b_annuler_3), 3, 1)

        self.actions = Pile()
        self.pages = {
            MATRICE: rangee(self.b_verifier, self.b_indice, self.b_correction, self.b_solution,
                            self.b_recommencer, self.b_annuler),
            CHEMIN: rangee(self.b_verifier_chemin, bouton("Effacer le chemin", self.effacer_chemin),
                           bouton("Voir la solution", lambda: self.solution(CHEMIN)), self.b_annuler_2),
            REPONSE: reponse,
            BILAN: rangee(bouton("Exercice suivant", self.suivant),
                          bouton("Revoir le calcul pas à pas", lambda: page.comprendre.setChecked(True)))}
        for w in self.pages.values():
            self.actions.addWidget(w)

        disposition = QVBoxLayout(self)
        disposition.setContentsMargins(0, 0, 0, 0)
        disposition.addWidget(tirage)
        disposition.addWidget(rangee(*self.onglets.values()))
        disposition.addWidget(self.actions)

    # ------------------------------------------------ choix de l'exercice
    def ouvrir(self, p):
        niveau, numero = self.niveau.currentText(), self.numero.value()
        tire = generer(niveau, numero) == p
        self.exercice = self.copies.setdefault(p, Exercice(p))
        if tire:
            self.exercice.niveau, self.exercice.graine = niveau, numero
        self.origine.setText("" if tire else "séquences libres : les tiennes, avec le barème ci-dessus")
        self.annulable = None
        self.table.preparer(p)
        self.aller(MATRICE)

    def tirer(self):
        self.page.definir_probleme(generer(self.niveau.currentText(), self.numero.value()))

    def au_hasard(self):
        ancien = self.numero.value()
        nouveau = random.randint(1, GRAINE_MAX - 1)
        self.numero.setValue(nouveau + (nouveau >= ancien))     # toujours différent du précédent

    def suivant(self):
        self.numero.setValue(self.numero.value() % GRAINE_MAX + 1)

    def recharger(self, exercice):
        """Copie lue dans une session ; la page ouvre ensuite le problème."""
        self.copies[exercice.probleme] = exercice
        if exercice.niveau and exercice.graine:
            for w, regler in ((self.niveau, lambda: self.niveau.setCurrentText(exercice.niveau)),
                              (self.numero, lambda: self.numero.setValue(exercice.graine))):
                w.blockSignals(True)
                regler()
                w.blockSignals(False)

    # ------------------------------------------------ parties
    def aller(self, partie):
        e = self.exercice
        if partie in (CHEMIN, REPONSE) and MATRICE not in e.reussies:
            self.aller(MATRICE)
            self.page.dire("Termine d'abord la matrice : le chemin et le score se lisent sur une matrice "
                           "juste.\n\nTu peux aussi l'afficher avec « Voir la solution », puis passer à la suite.")
            return
        self.partie = partie
        self.page.annoncer("")
        self.chemin_corrige = True if CHEMIN in e.reussies else None
        self.onglets[partie].setChecked(True)
        self.actions.setCurrentWidget(self.pages[partie])
        self.table.permettre_saisie(partie == MATRICE)
        for champ, valeur in ((self.score, "" if e.score is None else str(e.score)),
                              (self.ligne_a, e.ligne_a), (self.ligne_b, e.ligne_b)):
            if champ.text() != valeur:
                champ.setText(valeur)
        self.page.montrer_alignement(None)
        self.actualiser()
        self.page.dire(self._consigne())

    def _consigne(self):
        p = self.exercice.probleme
        if self.partie == MATRICE:
            return ("Choisis une case, écris sa valeur, puis Entrée pour passer à la suivante.\n\n"
                    "La première ligne et la première colonne se remplissent aussi. " +
                    ("Un score ne descend jamais sous 0." if p.mode == pg.LOCAL else
                     "Les scores peuvent être négatifs.") +
                    "\n\n« Vérifier » corrige ce qui est rempli, même si la matrice est incomplète.")
        if self.partie == CHEMIN:
            return ("Retrouve l'alignement : pars de la case de départ, puis marque une à une les cases d'où "
                    "vient chaque valeur.\n\nUn clic marque ou démarque une case. Au clavier : flèches pour se "
                    "déplacer, Espace pour marquer.\n\nS'il y a plusieurs chemins optimaux, tous sont acceptés.")
        if self.partie == REPONSE:
            return ("Écris le score, puis les deux lignes de l'alignement, avec un tiret pour chaque gap.\n\n"
                    + ("En local, seulement la région alignée." if p.mode == pg.LOCAL else
                       "Toutes les lettres des deux séquences doivent y être."))
        return "\n".join(self.exercice.bilan())

    def actualiser(self):
        """Redessine la matrice et les boutons d'après la copie."""
        e = self.exercice
        marques = {}
        if self.partie == MATRICE:
            marques = {c: DONNEE if c in e.donnees else CORRECTIONS[x] for c, x in e.etats().items()}
        elif self.partie == CHEMIN or CHEMIN in e.reussies:
            marques = dict.fromkeys(e.chemin, MARQUE_CHEMIN if self.chemin_corrige else CHOISIE)
        self.table.afficher({(0, 0): 0, **e.valeurs}, marques=marques)
        for cle, b in self.onglets.items():
            b.setText(ONGLETS[cle] + ("  ✓" if cle in e.reussies else ""))
        self.b_recommencer.setEnabled(e.commence)
        for b in (self.b_annuler, self.b_annuler_2, self.b_annuler_3):
            b.setVisible(self.annulable is not None)

    # ------------------------------------------------ matrice
    def ecrire(self, i, j, texte):
        try:
            valeur = int(texte)
        except ValueError:
            valeur = None
        self.exercice.ecrire((i, j), valeur)
        self.annulable = None
        self.page.annoncer("")
        self.actualiser()

    def choisir_case(self, i, j):
        if self.partie != MATRICE:
            return
        if (i, j) in self.exercice.donnees:
            self.page.dire(pg.expliquer_case(self.exercice.probleme, i, j))
        elif (i, j) in self.exercice.verifiees:
            self.page.dire(pg.diagnostiquer(self.exercice.probleme, i, j, self.exercice.valeurs))

    def verifier_matrice(self):
        e = self.exercice
        if not e.valeurs:
            self.page.annoncer("Rien à vérifier : écris au moins une valeur dans la matrice.")
            return
        etats = e.verifier_matrice()
        self.actualiser()
        total, justes = len(e.probleme.cases()), sum(x == pg.JUSTE for x in etats.values())
        if MATRICE in e.reussies:
            self.page.annoncer(f"Bravo, les {total} cases sont justes.")
            self.page.dire("La matrice est complète.\n\nÉtape suivante : « 2. Chemin », pour retrouver l'alignement.")
            return
        bilan = [f"Cases justes : {justes} sur {total}"]
        if len(etats) > justes:
            bilan.append(f"à revoir : {len(etats) - justes} (✗ erreur, ↯ report d'une case voisine)")
        if total > len(etats):
            bilan.append(f"encore vides : {total - len(etats)}")
        self.page.annoncer(" ; ".join(bilan) + ".")
        erreurs = sorted(c for c, x in etats.items() if x == pg.FAUX)
        if erreurs:
            self.table.choisir(*erreurs[0])
            self.choisir_case(*erreurs[0])
        else:
            self.page.dire("Aucune erreur pour l'instant, continue.")

    def _case(self):
        case = self.table.case()
        if case is None:
            self.page.dire("Choisis d'abord une case de la matrice.")
        return case

    def montrer_indice(self):
        case = self._case()
        if case:
            self.page.dire(self.exercice.indice(case))

    def montrer_correction(self):
        case = self._case()
        if case:
            self.page.dire(self.exercice.corriger_case(case))
            self.actualiser()

    # ------------------------------------------------ chemin
    def marquer(self, i, j):
        if self.partie != CHEMIN:
            return
        self.exercice.marquer((i, j))
        self.annulable = None           # « Annuler » effacerait le chemin en cours
        self.chemin_corrige = None
        self.page.annoncer("")
        self.actualiser()

    def effacer_chemin(self):
        self.exercice.chemin = []
        self.exercice.reussies.discard(CHEMIN)
        self.aller(CHEMIN)

    def verifier_chemin(self):
        r = self.exercice.verifier_chemin()
        self.chemin_corrige = r.juste
        self.actualiser()
        self.page.annoncer("Chemin juste." if r.juste else "Chemin à revoir.")
        self.page.dire(r.texte + ("\n\nÉtape suivante : « 3. Score et alignement »." if r.juste else ""))
        if r.case:
            self.table.choisir(*r.case)

    # ------------------------------------------------ score et alignement
    def _reponse_ecrite(self):
        try:
            score = int(self.score.text())
        except ValueError:
            score = None
        self.exercice.repondre(score, self.ligne_a.text(), self.ligne_b.text())
        self.annulable = None
        self.page.annoncer("")
        self.actualiser()

    def verifier_reponse(self):
        score, alignement = self.exercice.verifier_reponse()
        juste = score.juste and alignement.juste
        self.actualiser()
        self.page.annoncer("Score et alignement justes." if juste else "Réponse à revoir.")
        self.page.dire(f"{'✓' if score.juste else '✗'} {score.texte}\n\n"
                       f"{'✓' if alignement.juste else '✗'} {alignement.texte}"
                       + ("\n\nLe bilan résume ton exercice." if juste else ""))

    # ------------------------------------------------ solution, recommencer, annuler
    def _memoriser(self):
        return self.exercice.vers_dict()

    def solution(self, partie):
        avant = self._memoriser()
        self.exercice.montrer_solution(partie)
        self.annulable = avant
        self.aller(partie)
        self.page.annoncer("Solution affichée. « Annuler » te rend ta copie.")
        suite = {MATRICE: "Les cases marquées « i » viennent de la solution. Clique sur l'une d'elles pour la "
                          "comprendre, ou passe à « 2. Chemin ».",
                 CHEMIN: "Voici un chemin optimal. " + self._raison_chemin(),
                 REPONSE: "Voici le score et un alignement optimal, celui du chemin affiché par « Comprendre le "
                          "calcul »."}
        self.page.dire(suite[partie])

    def _raison_chemin(self):
        p = self.exercice.probleme
        return pg.etapes_traceback(p)[0]["texte"] + "\n\n« Revoir le calcul pas à pas », dans le bilan, explique "\
            "chaque déplacement."

    def recommencer(self):
        self.annulable = self._memoriser()
        self.exercice.effacer()
        self.aller(MATRICE)
        self.page.annoncer("Copie effacée. « Annuler » te la rend.")

    def annuler(self):
        partie, self.exercice = self.partie, Exercice.depuis_dict(self.annulable)
        self.copies[self.exercice.probleme] = self.exercice
        self.annulable = None
        self.aller(partie)


assert set(PARTIES) < set(ONGLETS)
