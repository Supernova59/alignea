"""Fenêtre « À propos » (menu Aide)."""
import platform
from html import escape

from PySide6 import __version__ as version_pyside
from PySide6.QtCore import Qt, qVersion
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QVBoxLayout

from core.chemins import icone_application
from core.version import AVERTISSEMENTS, DEPOT, LICENCE, NOM, VERSION
from gui.dialogues import FenetreOutil, unique


def versions_composants():
    import Bio
    return {"Python": platform.python_version(), "Qt": qVersion(),
            "PySide6": version_pyside, "Biopython": Bio.__version__}


class FenetreAPropos(FenetreOutil):
    CLE_GEOMETRIE = "apropos"

    def __init__(self, fenetre):
        super().__init__(fenetre)
        self.setWindowTitle(f"À propos de {NOM}")
        layout = QVBoxLayout(self)
        haut = QHBoxLayout()
        logo = QLabel()
        logo.setPixmap(QPixmap(str(icone_application())).scaled(
            96, 96, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        haut.addWidget(logo, 0, Qt.AlignTop)
        composants = " · ".join(f"{k} {v}" for k, v in versions_composants().items())
        texte = QLabel(
            f"<h2>{NOM} {VERSION}</h2>"
            f"<p>Bio-informatique pour l'enseignement (alignements, dotplot, BLAST, "
            f"phylogénie…).</p>"
            f"<p>Licence : {LICENCE}<br>"
            f'Code source : <a href="{DEPOT}">{DEPOT}</a></p>'
            f"<p><small>{escape(composants)}</small></p>"
            + "".join(f"<p>{escape(t)}</p>" for t in AVERTISSEMENTS))
        texte.setWordWrap(True)
        texte.setOpenExternalLinks(True)
        texte.setTextInteractionFlags(Qt.TextBrowserInteraction)
        haut.addWidget(texte, 1)
        layout.addLayout(haut)
        bas = QHBoxLayout()
        fermer = QPushButton("Fermer")
        fermer.clicked.connect(self.close)
        bas.addStretch(1)
        bas.addWidget(fermer)
        layout.addLayout(bas)
        self.resize(560, 420)


class AProposMixin:
    def ouvrir_apropos(self):
        return unique(self, "_apropos", FenetreAPropos)
