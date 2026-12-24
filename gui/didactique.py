from PySide6.QtWidgets import (QDoubleSpinBox, QHBoxLayout, QLabel, QLineEdit, QPushButton,
                               QTabWidget, QVBoxLayout, QWidget)

from core.stats import bareme_adn, bits_pour_evalue, evalue, pvalue
from gui.dialogues import FenetreOutil, avertir, unique
from gui.pd import PagePD


class DialogueCours(FenetreOutil):
    CLE_GEOMETRIE = "cours"

    def __init__(self, fenetre):
        super().__init__(fenetre)
        self.fenetre = fenetre
        self.setWindowTitle("Programmation dynamique, E-value, barème, séquençage")
        self.resize(980, 720)
        self.onglets = onglets = QTabWidget()
        self.page_pd = PagePD(fenetre)
        onglets.addTab(self.page_pd, "Programmation dynamique")
        onglets.addTab(self._onglet_evalue(), "E-value / bit-score")
        onglets.addTab(self._onglet_bareme(), "Barème ADN")
        from gui.sequencage import page_sequencage
        self.page_sequencage = page_sequencage(self)
        onglets.addTab(self.page_sequencage, "Séquençage")
        QVBoxLayout(self).addWidget(onglets)

    # ------------------------------------------------ E-value
    def _onglet_evalue(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        ligne = QHBoxLayout()
        self.ev_m = QLineEdit("250")
        self.ev_n = QLineEdit("50000000")
        self.ev_bits = QLineEdit("38")
        self.ev_e = QLineEdit("0.05")
        for nom, champ in (("m (requête)", self.ev_m), ("n (banque)", self.ev_n),
                           ("bits", self.ev_bits), ("E-value", self.ev_e)):
            ligne.addWidget(QLabel(nom))
            ligne.addWidget(champ)
        layout.addLayout(ligne)
        boutons = QHBoxLayout()
        b1 = QPushButton("E-value depuis les bits")
        b1.clicked.connect(lambda: self.calculer_ev(True))
        b2 = QPushButton("Bits nécessaires pour cette E-value")
        b2.clicked.connect(lambda: self.calculer_ev(False))
        boutons.addWidget(b1)
        boutons.addWidget(b2)
        boutons.addStretch(1)
        layout.addLayout(boutons)
        self.ev_sortie = QLabel("E = m · n · 2^(−S')    p = 1 − e^(−E)")
        layout.addWidget(self.ev_sortie)
        layout.addStretch(1)
        return page

    def calculer_ev(self, depuis_bits):
        try:
            m, n = float(self.ev_m.text()), float(self.ev_n.text())
            if depuis_bits:
                e = evalue(float(self.ev_bits.text()), m, n)
                self.ev_e.setText(f"{e:.3g}")
                self.ev_sortie.setText(f"E = {e:.3g}    p = {pvalue(e):.3g}")
            else:
                bits = bits_pour_evalue(float(self.ev_e.text()), m, n)
                self.ev_bits.setText(f"{bits:.2f}")
                self.ev_sortie.setText(f"il faut au moins {bits:.2f} bits "
                                       f"(soit {round(bits)} bits arrondis)")
        except ValueError as e:
            avertir(self, "E-value", f"Valeur invalide : {e}")

    # ------------------------------------------------ barème ADN
    def _onglet_bareme(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        ligne = QHBoxLayout()
        ligne.addWidget(QLabel("Identité attendue (%) :"))
        self.id_attendue = QDoubleSpinBox()
        self.id_attendue.setRange(26, 99)
        self.id_attendue.setValue(75)
        ligne.addWidget(self.id_attendue)
        b1 = QPushButton("Calculer")
        b1.clicked.connect(self.calculer_bareme)
        b2 = QPushButton("Appliquer au barème de la fenêtre")
        b2.clicked.connect(self.appliquer_bareme)
        ligne.addWidget(b1)
        ligne.addWidget(b2)
        ligne.addStretch(1)
        layout.addLayout(ligne)
        self.bareme_sortie = QLabel("Log-odds : match = log2(4p), mismatch = log2(4(1−p)/3)")
        layout.addWidget(self.bareme_sortie)
        layout.addStretch(1)
        self.bareme = None
        return page

    def calculer_bareme(self):
        self.bareme = bareme_adn(self.id_attendue.value() / 100)
        match, mismatch = self.bareme
        self.bareme_sortie.setText(f"match = {match:.2f}   mismatch = {mismatch:.2f}   "
                                   f"(rapport {mismatch / match:.2f})")

    def appliquer_bareme(self):
        if self.bareme is None:
            self.calculer_bareme()
        match, mismatch = self.bareme
        try:
            self.fenetre.params["match"].setValue(round(match, 1))
            self.fenetre.params["mismatch"].setValue(round(mismatch, 1))
        except TypeError:
            avertir(self, "Barème", "Les cases du barème n'acceptent pas les décimales.")
            return
        self.bareme_sortie.setText(self.bareme_sortie.text() + "   → appliqué")


    def attendre(self):
        """Fin de l'application : attend le calcul de l'onglet Séquençage."""
        self.page_sequencage.attendre()


class CoursMixin:
    def ouvrir_cours(self):
        return unique(self, "_cours", DialogueCours)
