"""Matrice de programmation dynamique à l'écran. Aucune information ne repose sur la couleur seule :
chaque état a aussi un symbole ou un cadre (voir LEGENDE)."""
from collections import namedtuple

from PySide6.QtCore import QEvent, QRegularExpression, Qt, Signal
from PySide6.QtGui import QBrush, QColor, QPalette, QPen, QRegularExpressionValidator
from PySide6.QtWidgets import (QAbstractItemDelegate, QAbstractItemView, QHBoxLayout, QLineEdit,
                               QPushButton, QSizePolicy, QStackedWidget, QStyle, QStyledItemDelegate, QStyleOptionViewItem,
                               QTableWidget, QTableWidgetItem, QWidget)

from core import pedagogie as pg

# données propres à la matrice, toutes en texte ("" : rien)
COIN, SYMBOLE, CADRE, FOND = (Qt.UserRole + k for k in range(1, 5))
FLECHES = {pg.DIAGONALE: "↖", pg.HAUT: "↑", pg.GAUCHE: "←"}
# fonds assez sombres pour un texte blanc (contraste ≥ 4,5), en thème clair comme en thème sombre
VERT, ORANGE, ROUGE, BLEU = "#1f7a3a", "#9a5b00", "#b3352c", "#3b5fa8"
PLEIN, POINTILLE = "plein", "pointillé"

Marque = namedtuple("Marque", "fond symbole cadre", defaults=("", "", ""))
CHEMIN = Marque(VERT, "•")
COURANTE = Marque(ORANGE, "●")
SOURCE = Marque(cadre=POINTILLE)
RETENUE = Marque(cadre=PLEIN)
CHOISIE = Marque(BLEU, "●")
DONNEE = Marque(BLEU, "i")
CORRECTIONS = {pg.JUSTE: Marque(VERT, "✓"), pg.FAUX: Marque(ROUGE, "✗"), pg.REPORT: Marque(ORANGE, "↯")}


class DelegueCase(QStyledItemDelegate):
    """Saisie d'un entier (Entrée passe à la case suivante), symboles dans les coins, cadres."""

    def createEditor(self, parent, option, index):
        editeur = QLineEdit(parent)
        editeur.setAlignment(Qt.AlignCenter)
        editeur.setStyleSheet("border: none; border-radius: 0; padding: 0;")
        editeur.setValidator(QRegularExpressionValidator(QRegularExpression("[-+]?\\d{1,4}"), editeur))
        return editeur

    def eventFilter(self, editeur, evenement):
        if evenement.type() == QEvent.KeyPress and evenement.key() in (Qt.Key_Return, Qt.Key_Enter):
            self.commitData.emit(editeur)
            self.closeEditor.emit(editeur, QAbstractItemDelegate.EndEditHint.EditNextItem)
            return True
        return super().eventFilter(editeur, evenement)

    def initStyleOption(self, option, index):
        super().initStyleOption(option, index)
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
        police = peintre.font()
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
    case_activee = Signal(int, int)       # clic, Espace ou Entrée, hors saisie
    valeur_ecrite = Signal(int, int, str)
    espace = Signal()

    def __init__(self):
        super().__init__()
        self.setItemDelegate(DelegueCase(self))
        self.setSelectionMode(QAbstractItemView.SingleSelection)
        self.setAccessibleName("Matrice de programmation dynamique")
        self.saisie = False
        self.currentCellChanged.connect(lambda i, j, *_: i >= 0 and j >= 0 and self.case_choisie.emit(i, j))
        self.cellClicked.connect(self._clic)
        self.itemChanged.connect(lambda x: self.valeur_ecrite.emit(x.row(), x.column(), x.text()))

    def _clic(self, i, j):
        self.case_choisie.emit(i, j)
        if not self.saisie:
            self.case_activee.emit(i, j)

    def keyPressEvent(self, evenement):
        case = self.case()
        if not self.saisie and evenement.key() in (Qt.Key_Space, Qt.Key_Return, Qt.Key_Enter):
            if evenement.key() == Qt.Key_Space:
                self.espace.emit()
            if case:
                self.case_activee.emit(*case)
            return
        super().keyPressEvent(evenement)

    def case(self):
        case = (self.currentRow(), self.currentColumn())
        return None if min(case) < 0 else case

    def choisir(self, i, j):
        """Sélectionne sans émettre case_choisie."""
        self.blockSignals(True)
        self.setCurrentCell(i, j)
        self.blockSignals(False)
        self.setFocus()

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
                if not (i or j):
                    item.setFlags(item.flags() & ~Qt.ItemIsEditable)
                self.setItem(i, j, item)
        # la valeur au centre, les symboles au-dessus dans les coins
        metrique = self.fontMetrics()
        for j in range(self.columnCount()):
            self.setColumnWidth(j, metrique.horizontalAdvance("↖↑←●") + 12)
        for i in range(self.rowCount()):
            self.setRowHeight(i, int(metrique.lineSpacing() * 2.4))
        self.blockSignals(False)

    def permettre_saisie(self, oui):
        self.saisie = oui
        self.setEditTriggers(QAbstractItemView.AnyKeyPressed | QAbstractItemView.DoubleClicked
                             | QAbstractItemView.EditKeyPressed if oui
                             else QAbstractItemView.NoEditTriggers)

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


class Pile(QStackedWidget):
    """QStackedWidget à la hauteur de la page affichée, et non de la plus grande."""

    def __init__(self):
        super().__init__()
        self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Maximum)
        self.currentChanged.connect(lambda _: self.updateGeometry())

    def sizeHint(self):
        page = self.currentWidget()
        return page.sizeHint() if page else super().sizeHint()

    def minimumSizeHint(self):
        page = self.currentWidget()
        return page.minimumSizeHint() if page else super().minimumSizeHint()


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
