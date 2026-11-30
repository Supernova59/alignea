"""Dialogues non modaux à instance unique, et messages qui ne bloquent que leur fenêtre.

Aucun dialogue de Seqora n'est modal : la fenêtre principale reste utilisable. Un message
affiché par un dialogue (QMessageBox.information/warning, qui passent par exec() en mode
application-modal) bloquait toute l'application, même quand ce dialogue était réduit ou
caché derrière une autre fenêtre : d'où message() ci-dessous."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QMessageBox


def ramener(dialogue):
    """Ramène un dialogue devant : restauré s'il était réduit, affiché, activé."""
    dialogue.setWindowState(dialogue.windowState() & ~Qt.WindowMinimized)
    dialogue.show()
    dialogue.raise_()
    dialogue.activateWindow()
    return dialogue


def unique(fenetre, attribut, classe):
    """Instance unique de `classe`, conservée dans fenetre.<attribut>, ramenée devant."""
    dialogue = getattr(fenetre, attribut, None)
    if dialogue is None:
        dialogue = classe(fenetre)
        setattr(fenetre, attribut, dialogue)
    return ramener(dialogue)


def montrer_onglet(onglets, titre):
    """Sélectionne l'onglet de ce titre dans un QTabWidget ; False s'il n'existe pas."""
    for i in range(onglets.count()):
        if onglets.tabText(i) == titre:
            onglets.setCurrentIndex(i)
            return True
    return False


def message(parent, titre, texte, icone=QMessageBox.Information):
    """Message modal pour sa seule fenêtre (WindowModal, open() au lieu d'exec()) :
    le reste de l'application continue de répondre."""
    boite = QMessageBox(icone, titre, texte, QMessageBox.Ok, parent)
    boite.setWindowModality(Qt.WindowModal)
    boite.setAttribute(Qt.WA_DeleteOnClose)
    boite.open()
    return boite


def avertir(parent, titre, texte):
    return message(parent, titre, texte, QMessageBox.Warning)
