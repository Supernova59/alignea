"""Avertissement affiché au-dessus d'un résultat calculé avec d'autres séquences que celles choisies maintenant.
Le résultat reste affiché et exportable, avec les noms des séquences réellement comparées."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel


class AvertissementPerime(QLabel):
    def __init__(self):
        super().__init__()
        self.setObjectName("perime")            # couleurs : gui/theme.py
        self.setTextFormat(Qt.PlainText)        # un nom de séquence peut contenir « < »
        self.setWordWrap(True)
        self.hide()

    def montrer(self, texte):
        """Texte vide : le résultat correspond aux séquences actuelles."""
        self.setText(f"⚠ {texte}" if texte else "")
        self.setVisible(bool(texte))
