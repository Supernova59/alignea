from PySide6.QtGui import QColor, QFontDatabase
from PySide6.QtWidgets import (QAbstractItemView, QComboBox, QDoubleSpinBox,
                               QHBoxLayout, QLabel, QLineEdit, QPushButton,
                               QSpinBox, QTableWidget, QTableWidgetItem, QTabWidget,
                               QVBoxLayout, QWidget)

from core.pd import matrice_pd
from core.stats import bareme_adn, bits_pour_evalue, evalue, pvalue
from gui.dialogues import FenetreOutil, avertir, message, unique

LONGUEUR_MAX = 40   # au-delà, la matrice devient illisible


class DialogueCours(FenetreOutil):
    CLE_GEOMETRIE = "cours"

    def __init__(self, fenetre):
        super().__init__(fenetre)
        self.fenetre = fenetre
        self.setWindowTitle("Outils du cours")
        self.resize(720, 560)
        self.onglets = onglets = QTabWidget()
        onglets.addTab(self._onglet_pd(), "Programmation dynamique")
        onglets.addTab(self._onglet_evalue(), "E-value / bit-score")
        onglets.addTab(self._onglet_bareme(), "Barème ADN")
        from gui.sequencage import page_sequencage
        self.page_sequencage = page_sequencage(self)
        onglets.addTab(self.page_sequencage, "Séquençage")
        QVBoxLayout(self).addWidget(onglets)

    # ------------------------------------------------ programmation dynamique
    def _onglet_pd(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        ligne = QHBoxLayout()
        self.pd_a, self.pd_b = QLineEdit("ATT"), QLineEdit("TTC")
        self.pd_a.setPlaceholderText("séquence A (colonnes)")
        self.pd_b.setPlaceholderText("séquence B (lignes)")
        self.pd_mode = QComboBox()
        self.pd_mode.addItems(["global", "local"])
        self.pd_params = {}
        for cle, nom, defaut in (("match", "match", 1), ("mismatch", "mismatch", -1),
                                 ("indel", "indel", -1)):
            spin = QSpinBox()
            spin.setRange(-20, 20)
            spin.setValue(defaut)
            self.pd_params[cle] = spin
        bouton = QPushButton("Calculer")
        bouton.clicked.connect(self.calculer_pd)
        bouton_ab = QPushButton("Prendre A et B")
        bouton_ab.clicked.connect(self.prendre_ab)
        for w in (self.pd_a, self.pd_b, self.pd_mode):
            ligne.addWidget(w)
        for cle, spin in self.pd_params.items():
            ligne.addWidget(QLabel(cle))
            ligne.addWidget(spin)
        ligne.addWidget(bouton)
        ligne.addWidget(bouton_ab)
        layout.addLayout(ligne)
        self.pd_table = QTableWidget()
        self.pd_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        layout.addWidget(self.pd_table, 1)
        self.pd_sortie = QLabel("")
        self.pd_sortie.setFont(QFontDatabase.systemFont(QFontDatabase.FixedFont))
        layout.addWidget(self.pd_sortie)
        return page

    def prendre_ab(self):
        for cle, champ in (("A", self.pd_a), ("B", self.pd_b)):
            entree = self.fenetre.seqs.get(cle)
            if entree:
                champ.setText(entree[1][:LONGUEUR_MAX])

    def calculer_pd(self):
        a, b = self.pd_a.text().strip(), self.pd_b.text().strip()
        if not a or not b or len(a) > LONGUEUR_MAX or len(b) > LONGUEUR_MAX:
            message(self, "Programmation dynamique",
                                    f"Saisis deux séquences de 1 à {LONGUEUR_MAX} lettres.")
            return
        p = {k: v.value() for k, v in self.pd_params.items()}
        r = matrice_pd(a, b, self.pd_mode.currentText(), **p)
        S = r["matrice"]
        self.pd_table.setRowCount(len(b) + 1)
        self.pd_table.setColumnCount(len(a) + 1)
        self.pd_table.setHorizontalHeaderLabels(["-"] + list(a.upper()))
        self.pd_table.setVerticalHeaderLabels(["-"] + list(b.upper()))
        chemin = set(r["chemin"])
        for i, ligne in enumerate(S):
            for j, v in enumerate(ligne):
                item = QTableWidgetItem(str(v))
                if (i, j) in chemin:
                    item.setBackground(QColor("#2e9e4f"))
                    item.setForeground(QColor("#ffffff"))
                self.pd_table.setItem(i, j, item)
        self.pd_table.resizeColumnsToContents()
        self.pd_sortie.setText(f"score {r['score']}\n{r['ligne_a']}\n{r['ligne_b']}")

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
