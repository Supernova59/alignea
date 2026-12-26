"""Dialogues non modaux à instance unique, et messages qui ne bloquent que leur fenêtre.

Aucun dialogue d'Alignea n'est modal : la fenêtre principale reste utilisable. Un message
affiché par un dialogue (QMessageBox.information/warning, qui passent par exec() en mode
application-modal) bloquait toute l'application, même quand ce dialogue était réduit ou
caché derrière une autre fenêtre : d'où message() ci-dessous."""
from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QDialog, QMessageBox

from core.limites import evaluer
from gui.reglages import memoriser_geometrie, restaurer_geometrie

DRAPEAUX_FENETRE = (Qt.Window | Qt.WindowTitleHint | Qt.WindowSystemMenuHint
                    | Qt.WindowMinMaxButtonsHint | Qt.WindowCloseButtonHint)


def independante(fenetre_outil):
    """Fenêtre de premier niveau ordinaire : réduire / agrandir / fermer, non modale, et
    sa fermeture ne quitte jamais l'application. À créer SANS parent Qt : sous X11/WSLg,
    Qt déclare tout enfant de premier niveau « transitoire » de son parent (même avec
    Qt.Window), ce qui le fait traiter comme un dialogue attaché."""
    fenetre_outil.setWindowFlags(DRAPEAUX_FENETRE)
    fenetre_outil.setWindowModality(Qt.NonModal)
    fenetre_outil.setAttribute(Qt.WA_QuitOnClose, False)
    return fenetre_outil


class FenetreOutil(QDialog):
    """Base des fenêtres d'outils (BLAST, A/B/C, Outils, Programmation dynamique, Exemples) : indépendante
    de la fenêtre principale (aucun parent Qt ; la référence est gardée par unique()),
    taille et position mémorisées sous CLE_GEOMETRIE."""
    CLE_GEOMETRIE = None

    def __init__(self, fenetre):
        super().__init__(None)
        self.fenetre = fenetre
        independante(self)

    def memoriser(self):
        if self.CLE_GEOMETRIE:
            memoriser_geometrie(self, self.CLE_GEOMETRIE)

    def done(self, resultat):
        self.memoriser()
        super().done(resultat)


def sous_wayland():
    return QGuiApplication.platformName().startswith("wayland")


def ramener(dialogue):
    """Ramène une fenêtre devant : restaurée si réduite, affichée, activée.

    Sous Wayland (WSLg), un client ne peut ni dé-réduire sa fenêtre ni la passer devant,
    et il n'est même pas prévenu quand l'utilisateur la réduit : setWindowState, show,
    raise_ et hide+show restent sans effet (vérifié sous WSLg). Seule une nouvelle
    surface apparaît à coup sûr, normale et devant : on recrée donc la fenêtre native
    d'une fenêtre déjà visible (sauf si un message lui est attaché)."""
    if dialogue.isVisible() and sous_wayland() and not any(
            boite.isVisible() for boite in dialogue.findChildren(QMessageBox)):
        dialogue.hide()
        if dialogue.windowHandle() is not None:
            dialogue.windowHandle().destroy()
    dialogue.setWindowState(dialogue.windowState() & ~Qt.WindowMinimized)
    dialogue.show()
    dialogue.raise_()
    dialogue.activateWindow()
    return dialogue


def obtenir(fenetre, attribut, classe):
    """Instance unique de `classe`, conservée dans fenetre.<attribut>, créée au besoin sans l'afficher."""
    dialogue = getattr(fenetre, attribut, None)
    if dialogue is None:
        dialogue = classe(fenetre)
        setattr(fenetre, attribut, dialogue)
        if getattr(dialogue, "CLE_GEOMETRIE", None):
            restaurer_geometrie(dialogue, dialogue.CLE_GEOMETRIE)
        place = fenetre.screen().availableGeometry()        # écran de portable : ne pas déborder
        dialogue.resize(min(dialogue.width(), place.width()), min(dialogue.height(), place.height() - 40))
    return dialogue


def unique(fenetre, attribut, classe):
    """Comme obtenir(), et ramenée devant."""
    return ramener(obtenir(fenetre, attribut, classe))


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


def taille_acceptee(parent, longueur_a, longueur_b, extraire):
    """Estime n × m avant d'aligner : True si on peut y aller (taille raisonnable ou
    confirmée), False si c'est refusé par core.limites ou par l'utilisateur.
    extraire(consigne) : ouvre l'extraction d'une région, proposée avec le refus."""
    verdict, texte = evaluer(longueur_a, longueur_b)
    if verdict == "refuser":
        from gui.extraction import refuser_taille
        refuser_taille(parent, texte, lambda: extraire(texte.split("\n")[0]))
        return False
    if verdict == "avertir":
        boite = QMessageBox(QMessageBox.Question, "Grand alignement", texte,
                            QMessageBox.Cancel, parent)
        boite.setWindowModality(Qt.WindowModal)
        continuer = boite.addButton("Aligner quand même", QMessageBox.AcceptRole)
        boite.exec()
        return boite.clickedButton() is continuer
    return True


def avertir(parent, titre, texte):
    return message(parent, titre, texte, QMessageBox.Warning)
