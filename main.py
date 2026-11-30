# Copyright (C) 2026 Noé
import sys
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication
from gui.fenetre import Fenetre
from gui.presence import Presence
from gui.verification import fichier_rapport, verifier

rapport = fichier_rapport(sys.argv)     # --auto-verification FICHIER (voir gui/verification.py)
app = QApplication(sys.argv)
presence = None if rapport else Presence()
if presence:
    presence.maj("Analyse de séquences")
    app.aboutToQuit.connect(presence.fermer)
fenetre = Fenetre(presence)
fenetre.show()
if rapport:
    QTimer.singleShot(500, lambda: app.exit(0 if verifier(fenetre, rapport) else 1))
sys.exit(app.exec())
