"""Matrice de programmation dynamique à l'écran. Aucune information ne repose sur la couleur seule :
chaque état a aussi un symbole ou un cadre (voir LEGENDE)."""
from collections import namedtuple

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QBrush, QColor, QFont, QPalette, QPen
from PySide6.QtWidgets import (QAbstractItemView, QHBoxLayout, QPushButton, QStyle, QStyledItemDelegate,
                               QStyleOptionViewItem, QTableWidget, QTableWidgetItem, QWidget)

from core import pas_a_pas as pg

# données propres à la matrice, toutes en texte ("" : rien)
COIN, SYMBOLE, CADRE, FOND = (Qt.UserRole + k for k in range(1, 5))
FLECHES = {pg.DIAGONALE: "↖", pg.HAUT: "↑", pg.GAUCHE: "←"}
# fonds assez sombres pour un texte blanc (contraste ≥ 4,5), en thème clair comme en thème sombre
VERT, ORANGE = "#1f7a3a", "#9a5b00"
AGRANDI_MAX = 2.5           # une petite matrice occupe la place, sans cases démesurées
PLEIN, POINTILLE = "plein", "pointillé"

Marque = namedtuple("Marque", "fond symbole cadre", defaults=("", "", ""))
CHEMIN = Marque(VERT, "•")
COURANTE = Marque(ORANGE, "●")
SOURCE = Marque(cadre=POINTILLE)
RETENUE = Marque(cadre=PLEIN)


class DelegueCase(QStyledItemDelegate):
    """Symboles dans les coins, cadres."""

    def initStyleOption(self, option, index):
        super().initStyleOption(option, index)
        option.font = self.parent().police_agrandie(option.font)
        fond = index.data(FOND)
        if fond:
            option.backgroundBrush = QBrush(QColor(fond))
            option.palette.setColor(QPalette.Text, QColor("#ffffff"))

    def paint(self, peintre, option, index):
        # la case choisie est encadrée : le fond de sélection cacherait sa couleur
        choisie = option.state & QStyle.State_Selected
        option = QStyleOptionViewItem(option)
        option.state &= ~(QStyle.State_Selected | QStyle.State_HasFocus)
        super().paint(peintre, option, index)
        peintre.save()
        cadre = index.data(CADRE)
        if cadre:
            style = Qt.SolidLine if cadre == PLEIN else Qt.DashLine
            peintre.setPen(QPen(option.palette.text().color(), 3 if cadre == PLEIN else 2, style))
            peintre.drawRect(option.rect.adjusted(2, 2, -3, -3))
        if choisie:
            peintre.setPen(QPen(option.palette.highlight().color(), 3))
            peintre.drawRect(option.rect.adjusted(1, 1, -2, -2))
        police = self.parent().police_agrandie(option.font)
        police.setPointSizeF(max(police.pointSizeF() * 0.8, 6))
        peintre.setFont(police)
        peintre.setPen(QColor("#ffffff") if index.data(FOND) else option.palette.placeholderText().color())
        zone = option.rect.adjusted(4, 1, -4, -1)
        peintre.drawText(zone, Qt.AlignLeft | Qt.AlignTop, index.data(COIN) or "")
        peintre.drawText(zone, Qt.AlignRight | Qt.AlignTop, index.data(SYMBOLE) or "")
        peintre.restore()


class TableMatrice(QTableWidget):
    """Colonnes = séquence A, lignes = séquence B."""
    case_choisie = Signal(int, int)       # clic ou flèches
    espace = Signal()

    def __init__(self):
        super().__init__()
        self.setItemDelegate(DelegueCase(self))
        self.setSelectionMode(QAbstractItemView.SingleSelection)
        self.setAccessibleName("Matrice de programmation dynamique")
        self.facteur = 1
        self.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.currentCellChanged.connect(lambda i, j, *_: i >= 0 and j >= 0 and self.case_choisie.emit(i, j))
        self.cellClicked.connect(self.case_choisie)      # reclic sur la case déjà choisie

    def keyPressEvent(self, evenement):
        if evenement.key() == Qt.Key_Space:
            self.espace.emit()
            return
        super().keyPressEvent(evenement)

    def case(self):
        case = (self.currentRow(), self.currentColumn())
        return None if min(case) < 0 else case

    def vider(self):
        self.setRowCount(0)
        self.setColumnCount(0)

    def preparer(self, p):
        self.blockSignals(True)
        self.clear()
        self.setRowCount(len(p.b) + 1)
        self.setColumnCount(len(p.a) + 1)
        self.setHorizontalHeaderLabels([pg.titre_colonne(p, j) for j in range(len(p.a) + 1)])
        self.setVerticalHeaderLabels([pg.titre_ligne(p, i) for i in range(len(p.b) + 1)])
        for i in range(self.rowCount()):
            for j in range(self.columnCount()):
                item = QTableWidgetItem("")
                item.setTextAlignment(Qt.AlignCenter)
                self.setItem(i, j, item)
        self.blockSignals(False)
        self.ajuster()

    def ajuster(self):
        """Taille des cases : la place disponible si la matrice est petite, sinon le minimum lisible."""
        if not self.columnCount():
            return
        # la valeur au centre, les symboles au-dessus dans les coins
        metrique = self.fontMetrics()
        largeur, hauteur = metrique.horizontalAdvance("↖↑←●") + 12, int(metrique.lineSpacing() * 2.4)
        place = self.maximumViewportSize()
        self.facteur = max(1, min(AGRANDI_MAX, place.width() / (largeur * self.columnCount()),
                                  place.height() / (hauteur * self.rowCount())))
        for j in range(self.columnCount()):
            self.setColumnWidth(j, int(largeur * self.facteur))
        for i in range(self.rowCount()):
            self.setRowHeight(i, int(hauteur * self.facteur))

    def resizeEvent(self, evenement):
        super().resizeEvent(evenement)
        self.ajuster()

    def police_agrandie(self, police):
        police = QFont(police)
        police.setPointSizeF(self.font().pointSizeF() * min(self.facteur, 1.8))
        return police

    def afficher(self, valeurs, coins=None, marques=None):
        """valeurs {case: nombre} (case absente : vide), coins {case: texte}, marques {case: Marque}."""
        coins, marques = coins or {}, marques or {}
        self.blockSignals(True)
        self.setUpdatesEnabled(False)
        for i in range(self.rowCount()):
            for j in range(self.columnCount()):
                item, marque = self.item(i, j), marques.get((i, j), Marque())
                item.setText(str(valeurs.get((i, j), "")))
                for role, donnee in ((COIN, coins.get((i, j), "")), (SYMBOLE, marque.symbole),
                                     (CADRE, marque.cadre), (FOND, marque.fond)):
                    item.setData(role, donnee)
        self.setUpdatesEnabled(True)
        self.blockSignals(False)
        self.viewport().update()


def bouton(texte, action, astuce=""):
    b = QPushButton(texte)
    b.setAutoDefault(False)      # Entrée dans la matrice ne doit déclencher aucun bouton
    b.setToolTip(astuce)
    b.clicked.connect(lambda: action())
    return b


def rangee(*elements):
    w = QWidget()
    h = QHBoxLayout(w)
    h.setContentsMargins(0, 0, 0, 0)
    for e in elements:
        h.addWidget(e)
    h.addStretch(1)
    return w
