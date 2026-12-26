"""Extraire un morceau d'une ou de plusieurs séquences vers la liste. Règles et messages : core/extraction.py."""
from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtWidgets import (QCheckBox, QDialog, QDialogButtonBox, QGroupBox, QHBoxLayout, QLabel, QLineEdit,
                               QMessageBox, QVBoxLayout)

from core.alignement import type_sequence
from core.extraction import apercu, extraire, lire_position, remarque_type
from core.liste import UNITES
from gui.theme import police_mono


class ChampsMorceau(QGroupBox):
    """Début, fin et complément inverse d'un morceau, avec son aperçu. Si plusieurs morceaux sont proposés, une case
    permet d'en écarter."""
    change = Signal()

    def __init__(self, demande, plusieurs):
        from gui.liste import court
        super().__init__(court(demande.nom, 50))
        self.setToolTip(demande.nom)
        self.setCheckable(plusieurs)
        self.demande = demande
        self.entree, self.erreur = None, ""
        n, nature = len(demande.sequence), type_sequence(demande.sequence)
        self.unite = UNITES[nature]
        self.debut, self.fin = (QLineEdit("" if v is None else str(v)) for v in (demande.debut, demande.fin))
        self.inverse = QCheckBox("Complément inverse")
        self.inverse.setChecked(demande.inverse)
        self.inverse.setVisible(nature == "nucleotide")
        ligne = QHBoxLayout()
        for texte, champ, exemple in (("&Début :", self.debut, "1"), ("&Fin :", self.fin, str(n))):
            etiquette = QLabel(texte)
            etiquette.setBuddy(champ)
            champ.setPlaceholderText(exemple)
            champ.setFixedWidth(champ.fontMetrics().horizontalAdvance("0" * max(4, len(str(n)) + 1)) + 26)
            champ.setAccessibleName(f"{texte.strip('&: ')} du morceau de {demande.nom}")
            ligne.addWidget(etiquette)
            ligne.addWidget(champ)
            champ.textChanged.connect(self.maj)
        ligne.addWidget(QLabel(f"(de 1 à {n})"))
        ligne.addStretch(1)
        ligne.addWidget(self.inverse)
        self.inverse.toggled.connect(self.maj)
        self.toggled.connect(self.maj)
        self.resume, self.lettres, self.remarque = QLabel(), QLabel(), QLabel(demande.note)
        self.lettres.setFont(police_mono())
        self.remarque.setObjectName("note")
        disposition = QVBoxLayout(self)
        disposition.addLayout(ligne)
        for w in (self.resume, self.lettres, self.remarque):
            w.setTextFormat(Qt.PlainText)
            w.setWordWrap(w is not self.lettres)
            w.setTextInteractionFlags(Qt.TextSelectableByMouse)
            disposition.addWidget(w)
        self.maj()

    @property
    def retenu(self):
        return not self.isCheckable() or self.isChecked()

    def maj(self, *_):
        self.entree, self.erreur = None, ""
        d = self.demande
        try:
            self.entree = extraire(d.nom, d.sequence, lire_position(self.debut.text(), "début"),
                                   lire_position(self.fin.text(), "la fin"), self.inverse.isChecked())
        except ValueError as e:
            self.erreur = str(e)
        if self.entree:
            self.resume.setText(f"{self.entree.nom} : {len(self.entree.sequence)} {self.unite}")
            self.lettres.setText(apercu(self.entree.sequence))
        else:
            self.resume.setText(f"⚠ {self.erreur[0].upper()}{self.erreur[1:]}.")
            self.lettres.setText("")
        notes = [d.note, remarque_type(d.sequence, self.entree.sequence) if self.entree else ""]
        self.remarque.setText("\n".join(n for n in notes if n))
        self.remarque.setVisible(bool(self.remarque.text()))
        self.change.emit()


class DialogueExtraction(QDialog):
    def __init__(self, fenetre, demandes, parent=None, consigne=""):
        super().__init__(parent or fenetre)
        self.fenetre = fenetre
        self.setAttribute(Qt.WA_DeleteOnClose)
        self.setWindowTitle("Extraire un morceau" if len(demandes) == 1 else "Extraire des morceaux")
        disposition = QVBoxLayout(self)
        if consigne:
            texte = QLabel(consigne)
            texte.setWordWrap(True)
            disposition.addWidget(texte)
        self.champs = [ChampsMorceau(d, len(demandes) > 1) for d in demandes]
        for c in self.champs:
            disposition.addWidget(c)
            c.change.connect(self._maj)
        boutons = QDialogButtonBox(QDialogButtonBox.Cancel)
        boutons.button(QDialogButtonBox.Cancel).setText("Annuler")
        self.b_ajouter = boutons.addButton("Ajouter à la liste", QDialogButtonBox.AcceptRole)
        self.b_ajouter.setDefault(True)
        boutons.accepted.connect(self.ajouter)
        boutons.rejected.connect(self.reject)
        disposition.addStretch(1)
        disposition.addWidget(boutons)
        self._maj()
        self.resize(self.sizeHint().expandedTo(QSize(520, 0)))
        self.champs[0].debut.setFocus()
        self.champs[0].debut.selectAll()

    def _maj(self):
        retenus = [c for c in self.champs if c.retenu]
        self.b_ajouter.setEnabled(bool(retenus) and all(c.entree for c in retenus))

    def ajouter(self):
        entrees = [c.entree for c in self.champs if c.retenu]
        if not entrees or not all(entrees):
            return
        self.fenetre.ajouter_morceaux(entrees)
        self.accept()


def ouvrir_extraction(fenetre, demandes, parent=None, consigne=""):
    """Une seule fenêtre d'extraction à la fois ; elle ne bloque pas les autres."""
    ancienne = getattr(fenetre, "_extraction", None)
    if ancienne is not None:
        ancienne.close()
    dialogue = fenetre._extraction = DialogueExtraction(fenetre, demandes, parent, consigne)

    def oublier(*_):
        if fenetre._extraction is dialogue:
            fenetre._extraction = None
    dialogue.finished.connect(oublier)
    dialogue.show()
    dialogue.raise_()
    dialogue.activateWindow()
    return dialogue


def refuser_taille(parent, texte, extraire):
    """Refus d'un calcul trop grand. extraire() : ouvre l'extraction, d'un seul clic."""
    boite = QMessageBox(QMessageBox.Warning, "Trop grand", texte, QMessageBox.Close, parent)
    boite.button(QMessageBox.Close).setText("Fermer")
    bouton = boite.addButton("Extraire une région…", QMessageBox.AcceptRole)
    boite.setDefaultButton(bouton)
    boite.setWindowModality(Qt.WindowModal)
    boite.setAttribute(Qt.WA_DeleteOnClose)
    bouton.clicked.connect(lambda: extraire())
    boite.open()
    return boite
