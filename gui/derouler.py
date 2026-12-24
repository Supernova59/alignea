"""« Comprendre le calcul » : remplissage de la matrice puis retour arrière, étape par étape."""
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import QComboBox, QLabel, QVBoxLayout, QWidget

from core import pedagogie as pg
from gui.matrice import CHEMIN, COURANTE, FLECHES, RETENUE, SOURCE, bouton, rangee

VITESSES = (("lente", 3000), ("normale", 1500), ("rapide", 400))
LEGENDE = ("● case du moment   •  chemin   cadre pointillé : cases lues   cadre plein : celle qui donne "
           "le maximum   ↖ ↑ ← : d'où vient la valeur")


class PanneauComprendre(QWidget):
    def __init__(self, page):
        super().__init__()
        self.page, self.table = page, page.table
        self.probleme = None
        self.etapes, self.debut_retour = [], 0
        self.etape = None               # None : vue d'ensemble
        self.chemins, self.choix = None, 0
        self.origines = {}

        self.minuteur = QTimer(self)
        self.minuteur.timeout.connect(self._tic)
        self.b_debut = bouton("Début", lambda: self.aller(0), "Retour à la première étape (touche Début)")
        self.b_precedent = bouton("◀ Précédent", lambda: self.avancer(-1), "Étape précédente (flèche gauche)")
        self.b_lecture = bouton("", self.lire_ou_pause, "Lecture automatique (Espace dans la matrice)")
        self.b_suivant = bouton("Suivant ▶", lambda: self.avancer(1), "Étape suivante (flèche droite)")
        self.b_retour = bouton("Aller au retour arrière", lambda: self.aller(self.debut_retour),
                               "Saute le remplissage et reconstruit l'alignement")
        self.b_ensemble = bouton("Vue d'ensemble", self.vue_ensemble)
        self.vitesse = QComboBox()
        for nom, ms in VITESSES:
            self.vitesse.addItem(nom, ms)
        self.vitesse.setCurrentIndex(1)
        self.vitesse.setAccessibleName("Vitesse de lecture")
        self.vitesse.currentIndexChanged.connect(
            lambda: self.minuteur.setInterval(self.vitesse.currentData()))
        self.compteur = QLabel("")
        self.b_chemin_avant = bouton("◀", lambda: self.changer_chemin(-1), "Chemin optimal précédent")
        self.b_chemin_apres = bouton("▶", lambda: self.changer_chemin(1), "Chemin optimal suivant")
        self.texte_chemin = QLabel("")
        legende = QLabel(LEGENDE)
        legende.setObjectName("note")
        legende.setWordWrap(True)

        disposition = QVBoxLayout(self)
        disposition.setContentsMargins(0, 0, 0, 0)
        disposition.addWidget(rangee(self.b_debut, self.b_precedent, self.b_lecture, self.b_suivant,
                                     QLabel("Vitesse"), self.vitesse, self.compteur))
        disposition.addWidget(rangee(self.b_retour, self.b_ensemble, self.b_chemin_avant, self.texte_chemin,
                                     self.b_chemin_apres))
        disposition.addWidget(legende)

        # flèches : seulement pendant le pas à pas ; sinon elles déplacent la case choisie
        self.raccourcis = []
        for touche, action in ((Qt.Key_Left, lambda: self.avancer(-1)), (Qt.Key_Right, lambda: self.avancer(1)),
                               (Qt.Key_Home, lambda: self.aller(0)),
                               (Qt.Key_End, lambda: self.aller(len(self.etapes) - 1))):
            r = QShortcut(QKeySequence(touche), page, context=Qt.WidgetWithChildrenShortcut)
            r.activated.connect(action)
            r.setEnabled(False)
            self.raccourcis.append(r)

    # ------------------------------------------------ problème et chemin
    def ouvrir(self, p):
        self.probleme = p
        self.chemins, self.choix = p.chemins_optimaux(), 0
        self.origines = {(i, j): "".join(FLECHES.get(d, "") for d in p.origines(i, j))
                         for i, j in [(0, 0), *p.cases()]}
        self.table.preparer(p)
        self.table.permettre_saisie(False)
        self._calculer_etapes()
        self.vue_ensemble()

    def _calculer_etapes(self):
        remplissage = pg.etapes_remplissage(self.probleme)
        self.debut_retour = len(remplissage)
        self.etapes = remplissage + pg.etapes_traceback(self.probleme, self.chemin)

    @property
    def chemin(self):
        return self.chemins.liste[self.choix] if self.chemins.liste else None

    def changer_chemin(self, pas):
        self.choix = (self.choix + pas) % len(self.chemins.liste)
        self._calculer_etapes()
        if self.etape is None:
            self.vue_ensemble()
        else:
            # les chemins ne diffèrent que dans le retour arrière : on le reprend du départ
            self.aller(min(self.etape, self.debut_retour))

    # ------------------------------------------------ affichage
    def vue_ensemble(self):
        self.pause()
        self.etape = None
        p, chemin = self.probleme, self.chemin
        score = pg.nombre(p.resultat["score"])
        self.table.afficher({(i, j): v for i, ligne in enumerate(p.matrice) for j, v in enumerate(ligne)},
                            self.origines, dict.fromkeys(chemin or (), CHEMIN))
        self.page.montrer_alignement(*(p.alignement(chemin) if chemin else ("", "")))
        self.page.dire(
            (f"Score {score}. Le chemin marqué • donne l'alignement affiché sous la matrice.\n\n" if chemin else
             "Aucun score n'est positif : ces séquences n'ont pas d'alignement local avec ce barème.\n\n")
            + "« Lecture » ou « Suivant » : la matrice se remplit case par case, puis l'alignement se "
            "reconstruit.\n\nClique sur une case pour voir son calcul.")
        self._boutons()

    def aller(self, k):
        """Montre l'étape k (0 : première ligne de la matrice)."""
        if not self.etapes:
            return
        self.etape = min(max(k, 0), len(self.etapes) - 1)
        e, p = self.etapes[self.etape], self.probleme
        remplies = {(i, j): v for i, ligne in enumerate(p.matrice) for j, v in enumerate(ligne)
                    if pg.est_remplie(e, i, j)}
        if e["phase"] == pg.LIGNE:
            marques = {c: COURANTE for c in remplies}
        elif e["phase"] == pg.COLONNE:
            marques = {c: COURANTE for c in remplies if c[1] == 0}
        else:
            marques = dict.fromkeys(e["sources"], SOURCE)
            marques.update(dict.fromkeys(e["retenues"], RETENUE))
            for passee in self.etapes[self.debut_retour:self.etape]:
                marques[passee["case"]] = CHEMIN
            courante = COURANTE
            if e["phase"] == pg.RETOUR and e["case"] in e["retenues"]:
                courante = COURANTE._replace(cadre=RETENUE.cadre)
            marques[e["case"]] = courante
        self.table.afficher(remplies, self.origines if e["phase"] == pg.RETOUR else
                            {c: self.origines[c] for c in remplies}, marques)
        self.table.clearSelection()
        self.table.scrollToItem(self.table.item(*e["case"]))
        self.page.montrer_alignement(e["ligne_a"], e["ligne_b"])
        self.page.dire(e["texte"])
        self._boutons()

    def avancer(self, pas):
        self.pause()
        self.aller(0 if self.etape is None else self.etape + pas)

    def montrer_case(self, i, j):
        if self.etape is not None and not pg.est_remplie(self.etapes[self.etape], i, j):
            self.page.dire("Cette case n'est pas encore calculée à cette étape.")
            return
        self.pause()
        self.page.dire(pg.expliquer_case(self.probleme, i, j))

    # ------------------------------------------------ lecture automatique
    def lire_ou_pause(self):
        if self.minuteur.isActive():
            self.pause()
            return
        self.aller(0 if self.etape in (None, len(self.etapes) - 1) else self.etape)
        self.minuteur.start(self.vitesse.currentData())
        self._boutons()

    def pause(self):
        self.minuteur.stop()
        self._boutons()

    def _tic(self):
        self.aller(self.etape + 1)
        if self.etape == len(self.etapes) - 1:
            self.pause()

    def hideEvent(self, evenement):
        self.minuteur.stop()
        super().hideEvent(evenement)

    def _boutons(self):
        en_cours, n = self.etape is not None, len(self.etapes)
        for r in self.raccourcis:
            r.setEnabled(en_cours and self.isVisibleTo(self.page))
        self.b_debut.setEnabled(bool(self.etape))
        self.b_precedent.setEnabled(bool(self.etape))
        self.b_suivant.setEnabled(not en_cours or self.etape < n - 1)
        self.b_lecture.setText("Pause" if self.minuteur.isActive() else "Lecture")
        self.b_ensemble.setEnabled(en_cours)
        if en_cours:
            phase = "retour arrière" if self.etape >= self.debut_retour else "remplissage"
            self.compteur.setText(f"Étape {self.etape + 1} sur {n} ({phase})")
        else:
            self.compteur.setText("")
        if self.chemins is None:
            return
        liste, total = self.chemins
        for b in (self.b_chemin_avant, self.b_chemin_apres):
            b.setVisible(len(liste) > 1)
        if total > len(liste):
            texte = (f"Chemin optimal {self.choix + 1} sur {len(liste)} affichés. Limite atteinte : il y en a "
                     f"{total:,} au total.".replace(",", " "))
        elif total > 1:
            texte = f"Chemin optimal {self.choix + 1} sur {total}, tous de même score"
        else:
            texte = "Un seul chemin optimal" if total else ""
        self.texte_chemin.setText(texte)
