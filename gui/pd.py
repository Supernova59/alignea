"""Onglet « Programmation dynamique » : matrice, calcul détaillé et pas à pas (gui/derouler.py). La
logique est dans core/pd.py et core/pas_a_pas.py ; les matrices sont plafonnées, donc rien ici n'est
long à calculer."""
import datetime
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QComboBox, QHBoxLayout, QLabel, QLineEdit, QPlainTextEdit, QSpinBox,
                               QSplitter, QVBoxLayout, QWidget)

from core import pas_a_pas as pg
from core.export import milieu_alignement
from core.rapport import rapport_html, section_pd
from gui.derouler import PanneauDeroule
from gui.exports import choisir_sortie, ecrire
from gui.matrice import TableMatrice, bouton, rangee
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

        self.deroule = PanneauDeroule(self)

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
        self.b_rapport = bouton("Rapport HTML…", self.exporter_rapport, "Matrice, alignement et calculs expliqués")
        reglages = QHBoxLayout()
        reglages.addWidget(rangee(*bareme), 1)
        reglages.addWidget(self.b_rapport)
        disposition.addLayout(sequences)
        disposition.addLayout(reglages)
        disposition.addWidget(self.separateur, 1)
        disposition.addWidget(self.alignement)
        disposition.addWidget(self.deroule)

        for champ in (self.a, self.b):
            champ.textChanged.connect(self.actualiser)
        self.mode.currentIndexChanged.connect(self.actualiser)
        for spin in self.params.values():
            spin.valueChanged.connect(self.actualiser)
        self.table.case_choisie.connect(self.deroule.montrer_case)
        self.table.espace.connect(lambda: self.probleme and self.deroule.lire_ou_pause())
        self.actualiser()

    # ------------------------------------------------ affichage
    def dire(self, texte):
        self.texte.setPlainText(texte)

    def annoncer(self, texte):
        self.annonce.setText(texte)

    def montrer_alignement(self, la, lb=""):
        """la = None : pas d'alignement à montrer."""
        self.alignement.setVisible(la is not None)
        if la is not None:
            self.alignement.setPlainText(f"A  {la}\n   {milieu_alignement(la, lb)}\nB  {lb}" if la else
                                         "L'alignement apparaîtra ici pendant le retour arrière.")

    # ------------------------------------------------ séquences et barème
    def definir_probleme(self, p):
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
        self.actualiser()

    def definir_sequences(self, a, b):
        self.definir_probleme(pg.Probleme(a, b, self.mode.currentData(),
                                          **{c: s.value() for c, s in self.params.items()}))

    def prendre_ab(self):
        a, b = (pg.nettoyer(self.fenetre.seqs[c][1]) if self.fenetre.seqs.get(c) else "" for c in "AB")
        if not a or not b:
            self.annoncer("Charge d'abord les séquences A et B dans la fenêtre principale.")
            return
        n = pg.LONGUEUR_MAX
        self.definir_sequences(a[:n], b[:n])
        if self.probleme and max(len(a), len(b)) > n:
            self.annoncer(f"Séquences raccourcies à leurs {n} premières lettres.")

    def actualiser(self, *_):
        """Reconstruit la matrice après tout changement de séquence, de barème ou de mode."""
        a, b = pg.nettoyer(self.a.text()), pg.nettoyer(self.b.text())
        self.deroule.pause()
        self.annoncer("")
        try:
            pg.verifier_sequences(a, b)
        except ValueError as e:
            self.probleme = None
            self.table.vider()
            self.montrer_alignement(None)
            self.deroule.setEnabled(False)
            self.b_rapport.setEnabled(False)
            self.dire(str(e))
            return
        self.deroule.setEnabled(True)
        self.b_rapport.setEnabled(True)
        self.probleme = pg.Probleme(a, b, self.mode.currentData(),
                                    **{c: s.value() for c, s in self.params.items()})
        self.deroule.ouvrir(self.probleme)

    # ------------------------------------------------ rapport
    def rapport(self):
        """Page HTML autonome de cet onglet seul."""
        p = self.probleme
        return rapport_html([("A", "colonnes", p.a, "lettres"), ("B", "lignes", p.b, "lettres")],
                            date=datetime.datetime.now(), complements=[section_pd(p, self.deroule.chemin)])

    def exporter_rapport(self):
        chemin = choisir_sortie(self, "Exporter le rapport", "HTML (*.html)", ".html")
        if chemin and ecrire(self, lambda: Path(chemin).write_text(self.rapport(), encoding="utf-8")):
            self.annoncer(f"Rapport exporté : {chemin}")
