"""Onglet « Programmation dynamique » : comprendre la matrice (gui/derouler.py) ou la remplir
soi-même et se faire corriger (gui/exercice.py). La logique est dans core/pd.py, core/pedagogie.py et
core/exercice.py ; les matrices sont plafonnées, donc rien ici n'est long à calculer."""
import datetime
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QComboBox, QHBoxLayout, QLabel, QLineEdit, QPlainTextEdit, QRadioButton,
                               QSpinBox, QSplitter, QVBoxLayout, QWidget)

from core import exercice as ex
from core import pedagogie as pg
from core.export import milieu_alignement
from core.rapport import rapport_html, section_exercice, section_pd
from gui.derouler import PanneauComprendre
from gui.exercice import PanneauExercice
from gui.exports import choisir_sortie, ecrire
from gui.matrice import Pile, TableMatrice, bouton, rangee
from gui.theme import police_mono

MODES = (("global (Needleman-Wunsch)", pg.GLOBAL), ("semi-global (extrémités gratuites)", pg.SEMI),
         ("local (Smith-Waterman)", pg.LOCAL))


class PagePD(QWidget):
    def __init__(self, fenetre):
        super().__init__()
        self.fenetre = fenetre
        self.probleme = None

        self.a, self.b = QLineEdit("ATT"), QLineEdit("TTC")
        self.a.setPlaceholderText("lettres en colonnes")
        self.b.setPlaceholderText("lettres en lignes")
        self.mode = QComboBox()
        for nom, cle in MODES:
            self.mode.addItem(nom, cle)
        self.params = {}
        for cle, defaut, mini, maxi in (("match", 1, 0, 20), ("mismatch", -1, -20, 0), ("indel", -1, -20, 0)):
            self.params[cle] = spin = QSpinBox()
            spin.setRange(mini, maxi)
            spin.setValue(defaut)
            spin.setAccessibleName(cle)
        self.comprendre = QRadioButton("Comprendre le calcul")
        self.exercer = QRadioButton("M'exercer")
        self.comprendre.setChecked(True)

        self.table = TableMatrice()
        self.annonce = QLabel("")
        self.annonce.setWordWrap(True)
        self.texte = QPlainTextEdit()
        self.texte.setReadOnly(True)
        self.texte.setMinimumWidth(240)
        self.texte.setAccessibleName("Explication")
        self.alignement = QPlainTextEdit()
        self.alignement.setReadOnly(True)
        self.alignement.setFont(police_mono())
        self.alignement.setLineWrapMode(QPlainTextEdit.NoWrap)
        self.alignement.setFixedHeight(self.alignement.fontMetrics().lineSpacing() * 4 + 16)
        self.alignement.setAccessibleName("Alignement")

        self.deroule = PanneauComprendre(self)
        self.exercice = PanneauExercice(self)
        self.panneaux = Pile()
        self.panneaux.addWidget(self.deroule)
        self.panneaux.addWidget(self.exercice)

        sequences = QHBoxLayout()
        for w in (QLabel("A (colonnes)"), self.a, QLabel("B (lignes)"), self.b,
                  bouton("Prendre A et B", self.prendre_ab,
                         "Reprend les séquences de la fenêtre principale")):
            sequences.addWidget(w)
        bareme = [self.mode]
        for cle, spin in self.params.items():
            bareme += [QLabel(cle), spin]
        droite = QWidget()
        colonne = QVBoxLayout(droite)
        colonne.setContentsMargins(0, 0, 0, 0)
        colonne.addWidget(self.annonce)
        colonne.addWidget(self.texte, 1)
        self.separateur = QSplitter(Qt.Horizontal)
        self.separateur.setChildrenCollapsible(False)
        self.separateur.setHandleWidth(8)
        self.separateur.addWidget(self.table)
        self.separateur.addWidget(droite)
        self.separateur.setStretchFactor(0, 3)
        self.separateur.setStretchFactor(1, 2)
        self.separateur.setSizes([600, 340])

        disposition = QVBoxLayout(self)
        self.b_rapport = bouton("Rapport HTML…", self.exporter_rapport,
                                "Matrice et explications, ou ta copie et son bilan")
        haut = QHBoxLayout()
        haut.addWidget(rangee(self.comprendre, self.exercer), 1)
        haut.addWidget(self.b_rapport)
        disposition.addLayout(haut)
        disposition.addLayout(sequences)
        disposition.addWidget(rangee(*bareme))
        disposition.addWidget(self.separateur, 1)
        disposition.addWidget(self.alignement)
        disposition.addWidget(self.panneaux)

        for champ in (self.a, self.b):
            champ.textChanged.connect(self.actualiser)
        self.mode.currentIndexChanged.connect(self.actualiser)
        for spin in self.params.values():
            spin.valueChanged.connect(self.actualiser)
        self.exercer.toggled.connect(self.actualiser)
        self.table.case_choisie.connect(self._case_choisie)
        self.table.case_activee.connect(self._case_activee)
        self.table.valeur_ecrite.connect(self._valeur_ecrite)
        self.table.espace.connect(self._espace)
        self.actualiser()

    @property
    def en_exercice(self):
        return self.exercer.isChecked()

    @property
    def maximum(self):
        return pg.LONGUEUR_MAX_EXERCICE if self.en_exercice else pg.LONGUEUR_MAX

    # ------------------------------------------------ affichage commun aux deux panneaux
    def dire(self, texte):
        self.texte.setPlainText(texte)

    def annoncer(self, texte):
        self.annonce.setText(texte)

    def montrer_alignement(self, la, lb=""):
        """la = None : pas d'alignement à cet endroit (exercice)."""
        self.alignement.setVisible(la is not None)
        if la is not None:
            self.alignement.setPlainText(f"A  {la}\n   {milieu_alignement(la, lb)}\nB  {lb}" if la else
                                         "L'alignement apparaîtra ici pendant le retour arrière.")

    # ------------------------------------------------ séquences et barème
    def definir_probleme(self, p, actualiser=True):
        champs = [self.a, self.b, self.mode, *self.params.values()]
        for c in champs:
            c.blockSignals(True)
        self.a.setText(p.a)
        self.b.setText(p.b)
        self.mode.setCurrentIndex(self.mode.findData(p.mode))
        for cle, spin in self.params.items():
            spin.setValue(getattr(p, cle))
        for c in champs:
            c.blockSignals(False)
        if actualiser:
            self.actualiser()

    def definir_sequences(self, a, b):
        self.definir_probleme(pg.Probleme(a, b, self.mode.currentData(),
                                          **{c: s.value() for c, s in self.params.items()}))

    def prendre_ab(self):
        a, b = (pg.nettoyer(self.fenetre.seqs[c][1]) if self.fenetre.seqs.get(c) else "" for c in "AB")
        if not a or not b:
            self.annoncer("Charge d'abord les séquences A et B dans la fenêtre principale.")
            return
        n = self.maximum
        self.definir_sequences(a[:n], b[:n])
        if self.probleme and max(len(a), len(b)) > n:
            self.annoncer(f"Séquences raccourcies à leurs {n} premières lettres.")

    def actualiser(self, *_):
        """Reconstruit la matrice après tout changement de séquence, de barème ou de mode."""
        a, b = pg.nettoyer(self.a.text()), pg.nettoyer(self.b.text())
        self.deroule.pause()
        self.annoncer("")
        panneau = self.exercice if self.en_exercice else self.deroule
        self.panneaux.setCurrentWidget(panneau)
        try:
            pg.verifier_sequences(a, b, self.maximum)
        except ValueError as e:
            self.probleme = None
            self.table.vider()
            self.montrer_alignement(None)
            self.deroule.setEnabled(False)
            self.b_rapport.setEnabled(False)
            for w in (*self.exercice.onglets.values(), self.exercice.actions):
                w.setEnabled(False)             # le tirage d'un exercice reste possible
            trop_long = self.en_exercice and max(len(a), len(b)) > self.maximum
            self.dire(str(e) + ("\n\nRemplir une grande matrice à la main serait long : raccourcis les "
                                "séquences, ou clique sur « Au hasard »." if trop_long else ""))
            return
        self.deroule.setEnabled(True)
        self.b_rapport.setEnabled(True)
        for w in (*self.exercice.onglets.values(), self.exercice.actions):
            w.setEnabled(True)
        self.probleme = pg.Probleme(a, b, self.mode.currentData(),
                                    **{c: s.value() for c, s in self.params.items()})
        panneau.ouvrir(self.probleme)

    # ------------------------------------------------ session et rapport
    def etat(self):
        """À enregistrer dans une session ; None si les séquences saisies ne conviennent pas."""
        if self.probleme is None:
            return None
        copie = self.exercice.copies.get(self.probleme)
        return ex.etat(self.probleme, ex.VUES[self.en_exercice], self.exercice.partie or ex.MATRICE,
                       copie if copie and copie.commence else None)

    def restaurer(self, etat):
        p, vue, partie, copie = ex.lire_etat(etat)
        if copie:
            self.exercice.recharger(copie)
        self.definir_probleme(p, actualiser=False)
        bouton_vue = self.exercer if vue == "exercice" else self.comprendre
        if bouton_vue.isChecked():
            self.actualiser()
        else:
            bouton_vue.setChecked(True)             # déclenche actualiser()
        if self.en_exercice and partie in self.exercice.onglets and self.probleme:
            self.exercice.aller(partie)

    def section_rapport(self):
        """Matrice expliquée, ou copie de l'étudiant et bilan (jamais la solution à sa place)."""
        if self.en_exercice:
            return section_exercice(self.exercice.exercice)
        return section_pd(self.probleme, self.deroule.chemin)

    def rapport(self):
        """Page HTML autonome de cet onglet seul."""
        p = self.probleme
        return rapport_html([("A", "colonnes", p.a, "lettres"), ("B", "lignes", p.b, "lettres")],
                            date=datetime.datetime.now(), complements=[self.section_rapport()])

    def exporter_rapport(self):
        chemin = choisir_sortie(self, "Exporter le rapport", "HTML (*.html)", ".html")
        if chemin and ecrire(self, lambda: Path(chemin).write_text(self.rapport(), encoding="utf-8")):
            self.annoncer(f"Rapport exporté : {chemin}")

    # ------------------------------------------------ événements de la matrice
    def _case_choisie(self, i, j):
        if self.probleme is not None:
            (self.exercice.choisir_case if self.en_exercice else self.deroule.montrer_case)(i, j)

    def _case_activee(self, i, j):
        if self.probleme is not None and self.en_exercice:
            self.exercice.marquer(i, j)

    def _valeur_ecrite(self, i, j, texte):
        if self.probleme is not None and self.en_exercice:
            self.exercice.ecrire(i, j, texte)

    def _espace(self):
        if self.probleme is not None and not self.en_exercice:
            self.deroule.lire_ou_pause()
