"""Erreurs inattendues : fenêtre « Une erreur est survenue », journal dans le dossier de
cache, et infos de diagnostic à copier. Le module s'importe sans Qt (rapport et journal
testables) ; Qt n'est chargé qu'à l'affichage de la fenêtre."""
import datetime
import platform
import sys
import threading
import traceback
from pathlib import Path

from core.chemins import dossier_cache
from core.version import NOM, VERSION

JOURNAL = "alignea.log"
TAILLE_MAX_JOURNAL = 1024 * 1024        # au-delà, le journal repart de zéro


def rapport_diagnostic(type_exc, valeur, trace):
    """Texte à copier : version, système, Python, Qt (si chargé) et trace complète."""
    lignes = [f"{NOM} {VERSION}",
              f"Système : {platform.platform()}",
              f"Python : {platform.python_version()}"]
    if "PySide6" in sys.modules:
        from PySide6 import __version__ as pyside
        from PySide6.QtCore import qVersion
        lignes.append(f"Qt : {qVersion()} (PySide6 {pyside})")
    lignes.append(f"Empaquetée : {bool(getattr(sys, 'frozen', False))}")
    lignes += ["", "".join(traceback.format_exception(type_exc, valeur, trace)).rstrip()]
    return "\n".join(lignes)


def ecrire_journal(texte, dossier=None):
    """Ajoute `texte` horodaté au journal (dossier de cache) ; renvoie son chemin,
    ou None si l'écriture est impossible (le journal ne doit jamais faire planter)."""
    try:
        dossier = Path(dossier_cache() if dossier is None else dossier)
        dossier.mkdir(parents=True, exist_ok=True)
        chemin = dossier / JOURNAL
        mode = "w" if chemin.exists() and chemin.stat().st_size > TAILLE_MAX_JOURNAL else "a"
        with open(chemin, mode, encoding="utf-8") as f:
            f.write(f"=== {datetime.datetime.now().isoformat(timespec='seconds')}\n{texte}\n\n")
        return chemin
    except OSError:
        return None


def _fenetre_erreur(rapport, journal):
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import (QApplication, QDialog, QHBoxLayout, QLabel,
                                   QPlainTextEdit, QPushButton, QVBoxLayout)
    if QApplication.instance() is None:
        return
    dialogue = QDialog()
    dialogue.setWindowTitle(f"{NOM} : erreur")
    dialogue.setWindowFlag(Qt.WindowStaysOnTopHint, True)
    layout = QVBoxLayout(dialogue)
    texte = "<b>Une erreur est survenue.</b><br>Tu peux continuer, mais l'opération en cours a échoué."
    if journal:
        texte += f"<br>Journal : {journal}"
    etiquette = QLabel(texte)
    etiquette.setTextInteractionFlags(Qt.TextSelectableByMouse)
    layout.addWidget(etiquette)
    details = QPlainTextEdit(rapport)
    details.setReadOnly(True)
    details.setLineWrapMode(QPlainTextEdit.NoWrap)
    layout.addWidget(details, 1)
    bas = QHBoxLayout()
    copier = QPushButton("Copier les infos de diagnostic")
    fermer = QPushButton("Fermer")

    def copier_infos():
        QApplication.clipboard().setText(rapport)
        copier.setText("Copié dans le presse-papiers")
    copier.clicked.connect(copier_infos)
    fermer.clicked.connect(dialogue.accept)
    bas.addWidget(copier)
    bas.addStretch(1)
    bas.addWidget(fermer)
    layout.addLayout(bas)
    dialogue.resize(640, 360)
    dialogue.exec()


_en_cours = False


def gestionnaire(type_exc, valeur, trace):
    """sys.excepthook : journal + fenêtre (une seule à la fois ; repli sur la sortie
    d'erreur si la fenêtre elle-même échoue)."""
    global _en_cours
    if issubclass(type_exc, KeyboardInterrupt):
        sys.__excepthook__(type_exc, valeur, trace)
        return
    rapport = rapport_diagnostic(type_exc, valeur, trace)
    journal = ecrire_journal(rapport)
    if sys.stderr is not None:              # None dans l'exe Windows sans console
        print(rapport, file=sys.stderr)
    if _en_cours:
        return
    _en_cours = True
    try:
        _fenetre_erreur(rapport, journal)
    except Exception:
        pass
    finally:
        _en_cours = False


def _gestionnaire_thread(args):
    # hors du thread principal : pas de fenêtre Qt, seulement le journal
    ecrire_journal(f"[thread {args.thread.name if args.thread else '?'}]\n"
                   + rapport_diagnostic(args.exc_type, args.exc_value, args.exc_traceback))


def installer():
    sys.excepthook = gestionnaire
    threading.excepthook = _gestionnaire_thread
