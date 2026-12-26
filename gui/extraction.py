"""Extraire un morceau d'une ou de plusieurs séquences vers la liste. Règles et messages : core/extraction.py."""
from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtWidgets import (QCheckBox, QDialog, QDialogButtonBox, QGroupBox, QHBoxLayout, QLabel, QLineEdit,
                               QMessageBox, QVBoxLayout)

from core.alignement import type_sequence
from core.extraction import Demande, apercu, extraire, lire_position, remarque_type
from core.limites import a_raccourcir
from core.liste import UNITES
from gui.theme import police_mono


class ChampsMorceau(QGroupBox):
    """Début, fin et complément inverse d'un morceau, avec son aperçu. Si plusieurs morceaux sont proposés, une case
    permet d'en écarter ; saisir une position la coche."""
    change = Signal()

    def __init__(self, demande, plusieurs):
        from gui.liste import court
        super().__init__(court(demande.nom, 50))
        self.setToolTip(demande.nom)
        self.setCheckable(plusieurs)
        self.setChecked(demande.choisie)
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
            champ.textChanged.connect(self._saisie)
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
        """À extraire ? Après un refus, une séquence laissée vide est simplement gardée entière."""
        if not self.isCheckable():
            return True
        vide = not self.debut.text().strip() and not self.fin.text().strip()
        return self.isChecked() and not (self.demande.role and vide)

    def _degriser(self):
        """Qt grise les champs avec la case, à la création, à l'affichage et au clic : on doit pouvoir y écrire."""
        for w in (self.debut, self.fin):
            w.setEnabled(True)

    def showEvent(self, evenement):
        super().showEvent(evenement)
        self._degriser()

    def _saisie(self, texte):
        if texte.strip() and self.isCheckable() and not self.isChecked():
            self.setChecked(True)           # met aussi l'aperçu à jour
        else:
            self.maj()

    def maj(self, *_):
        self.entree, self.erreur = None, ""
        d = self.demande
        if not self.retenu:
            self._degriser()
            self.resume.setText("Gardée entière." if d.role else "Non extraite.")
            self.lettres.setText("")
            self.remarque.setText(d.note)
            self.remarque.setVisible(bool(d.note))
            self.change.emit()
            return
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
        premier = next((c for c in self.champs if c.demande.choisie), self.champs[0])
        premier.debut.setFocus()
        premier.debut.selectAll()

    def _maj(self):
        retenus = [c for c in self.champs if c.retenu]
        self.b_ajouter.setEnabled(bool(retenus) and all(c.entree for c in retenus))

    def ajouter(self):
        retenus = [c for c in self.champs if c.retenu]
        if not retenus or not all(c.entree for c in retenus):
            return
        self.fenetre.ajouter_morceaux([c.entree for c in retenus],
                                      [(c.demande, c.entree) for c in retenus if c.demande.role])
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


def raccourcir_roles(fenetre, sequences, maximum, parent=None, consigne=""):
    """Après un refus de taille. sequences : {rôle: (nom, séquence)} ; maximum : cases permises pour une paire."""
    sequences = {r: s for r, s in sequences.items() if s}
    longues = a_raccourcir([len(s) for _, s in sequences.values()], maximum)
    demandes = [Demande(nom, s, role=r, choisie=longue) for (r, (nom, s)), longue in zip(sequences.items(), longues)]
    suite = "Le morceau prendra la place de sa séquence ; la séquence entière reste dans la liste."
    return ouvrir_extraction(fenetre, demandes, parent, f"{consigne}\n{suite}".strip())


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
