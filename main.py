# Copyright (C) 2026 Noé
import multiprocessing
import sys


def main():
    # imports ici : les processus de calcul (core/processus.py) réimportent ce module et
    # n'ont pas besoin de charger Qt
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication
    from core.chemins import reprendre_ancien_cache
    from gui.erreurs import installer as installer_gestionnaire_erreurs
    from gui.fenetre import Fenetre
    from gui.presence import Presence
    from gui.verification import fichier_rapport, verifier

    rapport = fichier_rapport(sys.argv)     # --auto-verification FICHIER (voir gui/verification.py)
    if sys.platform == "win32":
        # identité propre dans la barre des tâches (sinon icône et regroupement de python.exe)
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Alignea.App")
        except Exception:
            pass
    app = QApplication(sys.argv)
    installer_gestionnaire_erreurs()
    reprendre_ancien_cache()
    presence = None if rapport else Presence()
    if presence:
        presence.maj("Analyse de séquences")
        app.aboutToQuit.connect(presence.fermer)
    fenetre = Fenetre(presence)
    fenetre.show()
    if rapport:
        QTimer.singleShot(500, lambda: app.exit(0 if verifier(fenetre, rapport) else 1))
    return app.exec()


# garde indispensable : sans elle, chaque processus de calcul ouvrirait une fenêtre
if __name__ == "__main__":
    multiprocessing.freeze_support()        # exe Windows : intercepte les processus de calcul
    sys.exit(main())
