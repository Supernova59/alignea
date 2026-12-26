"""Dotplot de la fenêtre principale : zoom, déplacement, lettres au survol, diagonale choisie. Tout se fait aussi au
clavier. Calcul et recherche : core/dotplot.py ; partie visible : core/vue_dotplot.py."""
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.figure import Figure
from PySide6.QtCore import QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import (QBoxLayout, QHBoxLayout, QLabel, QPlainTextEdit, QPushButton, QSizePolicy, QToolButton, QVBoxLayout,
                               QWidget)

from core.dotplot import bloc_pour, dessiner_points, positions_d_origine
from core.extraction import Demande
from core.sequences import complement_inverse
from core.vue_dotplot import Vue, graduations
from gui.extraction import ouvrir_extraction
from gui.theme import police_mono

ZOOM = 1.25                     # un cran de molette
PAS_CURSEUR, PAS_VUE = 10, 80   # flèches, en pixels
TOLERANCE = 8                   # distance maximale entre le clic et une diagonale, en pixels
ROUGE = "#d1242f"
LARGE, HAUT = 480, 330         # au-dessous, le panneau se resserre
LARGE_COTE, LARGE_DETAIL = 700, 330     # largeur minimale pour mettre le détail à droite du dessin, et sa largeur
MARGE_HAUT, MARGE_DROITE, MARGE_BAS = 46, 14, 8
AIDE = ("Molette : zoomer sur le pointeur. Glisser : déplacer. Maj + glisser : zoomer sur une zone. Clic : choisir une "
        "diagonale.\nClavier : flèches pour le curseur (Maj : zone, Ctrl : déplacer la vue), Entrée pour choisir la "
        "diagonale ou zoomer sur la zone, + et − pour zoomer, Début pour la vue entière, Échap pour annuler.")


class CanvasExact(FigureCanvasQTAgg):
    """matplotlib perd un pixel d'arrondi pour certaines tailles (803 / 100 × 100 < 803), et affiche alors
    une ligne de pixels quelconques au bord."""

    def resizeEvent(self, evenement):
        super().resizeEvent(evenement)
        taille, dpi = evenement.size() * self.device_pixel_ratio, self.figure.dpi
        self.figure.set_size_inches((taille.width() + 0.1) / dpi, (taille.height() + 0.1) / dpi, forward=False)


class ResultatDotplot:
    """Points calculés et séquences comparées. b_lue : B telle qu'elle est dessinée (complément inverse compris)."""

    def __init__(self, points, source_a, source_b, inverse=False):
        self.points, self.source_a, self.source_b, self.inverse = points, source_a, source_b, inverse
        self.a = source_a[1].upper()
        self.b_lue = complement_inverse(source_b[1]).upper() if inverse else source_b[1].upper()
        self.nom_a = source_a[0]
        self.nom_b = f"{source_b[0]} (compl. inverse)" if inverse else source_b[0]

    def positions_b(self, debut, fin):
        """Lignes du dessin → positions sur la séquence B d'origine."""
        return positions_d_origine(debut, fin, len(self.b_lue)) if self.inverse else (debut, fin)

    def lettres(self, x, y):
        """Texte du survol : positions et lettres des séquences d'origine."""
        lue, (position, _) = self.b_lue[y - 1], self.positions_b(y, y)
        texte = f"A {x} : {self.a[x - 1]}   B {position} : "
        if self.inverse:
            return texte + f"{self.source_b[1][position - 1].upper()} (complément : {lue})"
        return texte + lue

    def demandes(self, d):
        """Les deux morceaux d'une Diagonale."""
        debut_b, fin_b = self.positions_b(d.debut_b, d.fin_b)
        return [Demande(*self.source_a, d.debut_a, d.fin_a), Demande(*self.source_b, debut_b, fin_b, self.inverse)]

    def alignement(self, d):
        """(résumé, trois lignes) d'une Diagonale : lettres face à face, sans gap."""
        la, lb = self.a[d.debut_a - 1:d.fin_a], self.b_lue[d.debut_b - 1:d.fin_b]
        milieu = "".join("|" if x == y else " " for x, y in zip(la, lb))
        n, egales = len(la), milieu.count("|")
        debut_b, fin_b = self.positions_b(d.debut_b, d.fin_b)
        resume = (f"Diagonale : A {d.debut_a}–{d.fin_a}, B {debut_b}–{fin_b}"
                  + (" (complément inverse)" if self.inverse else "")
                  + f" ; {egales} lettres identiques sur {n} ({100 * egales / n:.0f} %)")
        bords = ((d.debut_a, d.fin_a), (fin_b, debut_b) if self.inverse else (debut_b, fin_b))
        large = max(len(str(gauche)) for gauche, _ in bords)
        lignes = [f"{nom} {bord[0]:>{large}} {lettres} {bord[1]}"
                  for nom, bord, lettres in (("A", bords[0], la), ("B", bords[1], lb))]
        return resume, "\n".join([lignes[0], " " * (large + 3) + milieu, lignes[1]])


def dessiner(ax, resultat, etendue, echelle, bloc, noms, diagonale=None):
    """Zone `etendue` = (x0, x1, y0, y1) avec ses graduations, ses titres et la diagonale choisie.
    echelle : positions par pixel d'écran."""
    x0, x1, y0, y1 = etendue
    dessiner_points(resultat.points, ax, x0, x1, y0, y1, bloc)
    colonnes = graduations(x0, x1, echelle, 60)
    lignes = graduations(y0, y1, echelle, 30, len(resultat.b_lue) if resultat.inverse else None)
    ax.set_xticks([p for p, _ in colonnes], [str(t) for _, t in colonnes])
    ax.set_yticks([p for p, _ in lignes], [str(t) for _, t in lignes])
    ax.set_xlabel(noms[0])
    ax.set_ylabel(noms[1])
    if diagonale is None:
        return
    # de la première à la dernière case : une case est le début d'une fenêtre, les lettres vont donc un peu plus loin
    d, reste = diagonale, resultat.points.fenetre - 1
    ax.plot([d.debut_a, d.fin_a - reste], [d.debut_b, d.fin_b - reste], color=ROUGE, linewidth=2, marker="o",
            markersize=8, markerfacecolor="none", markeredgecolor=ROUGE, markeredgewidth=1.8)
    ax.set_xlim(x0, x1)
    ax.set_ylim(y1, y0)


class CanvasDotplot(CanvasExact):
    survol = Signal(object)             # (position en A, ligne) ou None
    diagonale_changee = Signal()
    vue_changee = Signal()
    zone_finie = Signal()
    sortir = Signal()                   # Échap, quand il n'y a plus rien à annuler

    def __init__(self):
        super().__init__(Figure())
        self.setMinimumHeight(100)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setAccessibleName("Dotplot")
        self.setAccessibleDescription(AIDE)
        self.setCursor(Qt.CrossCursor)
        self.resultat = self.vue = self.diagonale = None
        self.curseur = None             # case (x, y) du curseur du clavier
        self.zone = None                # ((x, y), (x, y)) en cours de sélection
        self.mode_zone = False          # le prochain glissé sélectionne une zone
        self._appui = self._dernier = None
        self._glisse = False
        self._delai = QTimer(self, singleShot=True, interval=0)     # une rafale d'événements : un seul dessin
        self._delai.timeout.connect(self.redessiner)

    # ------------------------------------------------ contenu
    def afficher(self, resultat):
        self.resultat, self.diagonale, self.curseur, self.zone = resultat, None, None, None
        self.vue = Vue(resultat.points.colonnes, resultat.points.lignes)
        self._place()
        self.redessiner()
        self.diagonale_changee.emit()

    def effacer(self):
        self.resultat = self.vue = self.diagonale = self.curseur = self.zone = None
        self._delai.stop()
        self.figure.clear()
        self.draw_idle()
        self.diagonale_changee.emit()

    @property
    def _marge_gauche(self):
        return 34 + 9 * len(str(len(self.resultat.b_lue)))

    def _place(self):
        self.vue.redimensionner(self.width() - self._marge_gauche - MARGE_DROITE,
                                self.height() - MARGE_HAUT - MARGE_BAS)

    def redessiner(self):
        if self.resultat is None:
            return
        self._delai.stop()
        v, b, ratio = self.vue, self.vue.boite, self.device_pixel_ratio
        # taille exacte de la figure : à 125 ou 150 %, elle diffère de celle du widget d'une fraction de pixel
        w, h = self.figure.bbox.width / ratio, self.figure.bbox.height / ratio
        self.figure.clear()
        bas = h - MARGE_HAUT - b.haut - b.hauteur
        ax = self.figure.add_axes(((self._marge_gauche + b.gauche) / w, bas / h, b.largeur / w, b.hauteur / h))
        from gui.liste import court
        noms = (court(self.resultat.nom_a, max(8, int(b.largeur / 8))),
                court(self.resultat.nom_b, max(8, int(b.hauteur / 8))))
        bloc = max(1, -int(-v.echelle / self.device_pixel_ratio // 1))
        dessiner(ax, self.resultat, v.etendue, v.echelle, bloc, noms, self.diagonale)
        self.draw_idle()
        self.vue_changee.emit()

    def _changee(self):
        self._delai.start()

    def resizeEvent(self, evenement):
        super().resizeEvent(evenement)
        if self.resultat is not None:
            self._place()
            self._changee()

    # ------------------------------------------------ vue
    def _pixel(self, position):
        """Point du widget → pixel de la place du dessin."""
        return position.x() - self._marge_gauche, position.y() - MARGE_HAUT

    def _case(self, position, au_bord=False):
        px, py = self._pixel(position)
        if au_bord:             # sélection d'une zone : hors du dessin, la case du bord
            b = self.vue.boite
            px = min(max(px, b.gauche), b.gauche + b.largeur - 1e-3)
            py = min(max(py, b.haut), b.haut + b.hauteur - 1e-3)
        return self.vue.case(px, py)

    def zoomer(self, facteur):
        """Autour du curseur du clavier s'il est visible, sinon du centre."""
        if self.vue is None:
            return
        centre = ()
        if self.curseur:
            x0, x1, y0, y1 = self.vue.etendue
            if x0 <= self.curseur[0] <= x1 and y0 <= self.curseur[1] <= y1:
                centre = self.vue.vers_pixels(*self.curseur)
        self.vue.zoomer(facteur, *centre)
        self._changee()

    def vue_entiere(self):
        if self.vue is not None:
            self.vue.montrer_tout()
            self._changee()

    def _zoomer_sur_la_zone(self):
        (xa, ya), (xb, yb) = self.zone
        self.zone, self.mode_zone = None, False
        self.vue.montrer(xa, xb, ya, yb)
        self._changee()
        self.zone_finie.emit()

    def choisir(self, x, y):
        """Choisit la diagonale la plus longue près de la case (x, y), ou aucune."""
        rayon = max(1, round(TOLERANCE * self.vue.echelle))
        # une interruption de moins de 2 pixels ne se voit pas : ce qui paraît d'un seul trait est choisi en entier
        self.diagonale = self.resultat.points.chercher(x - 1, y - 1, rayon, round(2 * self.vue.echelle))
        self._changee()
        self.diagonale_changee.emit()
        return self.diagonale

    def oublier_diagonale(self):
        self.diagonale = None
        self._changee()
        self.diagonale_changee.emit()

    # ------------------------------------------------ souris
    def wheelEvent(self, evenement):
        crans = evenement.angleDelta().y() / 120
        if self.vue is None or not crans:
            evenement.ignore()
            return
        self.vue.zoomer(ZOOM ** crans, *self._pixel(evenement.position()))
        self._changee()
        self.survol.emit(self._case(evenement.position()))
        evenement.accept()

    def mousePressEvent(self, evenement):
        if self.vue is None or evenement.button() != Qt.LeftButton:
            return
        self._appui = self._dernier = evenement.position()
        self._glisse = False
        if self.curseur is not None:
            self.curseur = None
            self.update()
        if self.mode_zone or evenement.modifiers() & Qt.ShiftModifier:
            case = self._case(self._appui)
            self.zone = (case, case) if case else None
            if case is None:            # une zone commence dans le dessin
                self._appui = None

    def mouseMoveEvent(self, evenement):
        if self.vue is None:
            return
        ici = evenement.position()
        if self._appui is not None:
            if not self._glisse and (ici - self._appui).manhattanLength() >= 5:
                self._glisse = True
                if not self.zone:
                    self.setCursor(Qt.ClosedHandCursor)
            if self._glisse and self.zone:
                self.zone = self.zone[0], self._case(ici, au_bord=True)
                self.update()
            elif self._glisse:
                self.vue.deplacer(ici.x() - self._dernier.x(), ici.y() - self._dernier.y())
                self._dernier = ici
                self._changee()
        self.survol.emit(self._case(ici))

    def mouseReleaseEvent(self, evenement):
        if self._appui is None or evenement.button() != Qt.LeftButton:
            return
        self._appui = None
        self.setCursor(Qt.CrossCursor)
        if self._glisse and self.zone:
            self._zoomer_sur_la_zone()
        elif not self._glisse:
            self.zone = None
            case = self._case(evenement.position())
            if case:
                self.choisir(*case)

    def mouseDoubleClickEvent(self, evenement):
        self.mousePressEvent(evenement)

    def leaveEvent(self, evenement):
        super().leaveEvent(evenement)
        self.survol.emit(None)

    # ------------------------------------------------ clavier
    FLECHES = {Qt.Key_Left: (-1, 0), Qt.Key_Right: (1, 0), Qt.Key_Up: (0, -1), Qt.Key_Down: (0, 1)}

    def keyPressEvent(self, evenement):
        touche = evenement.key()
        if touche == Qt.Key_Escape:
            self._echapper()
        elif self.vue is None:
            evenement.ignore()
        elif touche in self.FLECHES:
            self._fleche(*self.FLECHES[touche], evenement.modifiers())
        elif touche in (Qt.Key_Return, Qt.Key_Enter):
            if self.zone:
                self._zoomer_sur_la_zone()
            elif self.curseur:
                self.choisir(*self.curseur)
        elif touche == Qt.Key_Home:
            self.vue_entiere()
        elif evenement.text() in ("+", "="):
            self.zoomer(ZOOM)
        elif evenement.text() == "-":
            self.zoomer(1 / ZOOM)
        else:
            evenement.ignore()

    def keyReleaseEvent(self, evenement):
        evenement.ignore()

    def _fleche(self, dx, dy, touches):
        if touches & Qt.ControlModifier:
            self.vue.deplacer(-dx * PAS_VUE, -dy * PAS_VUE)
            self._changee()
            return
        x0, x1, y0, y1 = self.vue.etendue
        avant = self.curseur or (round((x0 + x1) / 2), round((y0 + y1) / 2))
        x, y = avant
        if self.curseur:                # la première flèche montre le curseur, au centre
            pas = max(1, round(PAS_CURSEUR * self.vue.echelle))
            x = min(max(x + dx * pas, 1), self.vue.colonnes)
            y = min(max(y + dy * pas, 1), self.vue.lignes)
        self.curseur = x, y
        if touches & Qt.ShiftModifier:
            self.zone = (self.zone[0] if self.zone else avant), self.curseur
        else:
            self.zone = None
        self.vue.suivre(x, y)
        if self.vue.etendue != (x0, x1, y0, y1):
            self._changee()
        self.update()
        self.survol.emit(self.curseur)

    def _echapper(self):
        if self.zone or self.mode_zone:
            self.zone, self.mode_zone, self._appui = None, False, None
            self.zone_finie.emit()
        elif self.diagonale:
            self.oublier_diagonale()
        elif self.curseur:
            self.curseur = None
        else:
            self.sortir.emit()
        self.update()

    # ------------------------------------------------ curseur et zone, par-dessus le dessin
    def focusInEvent(self, evenement):
        super().focusInEvent(evenement)
        self.update()

    def focusOutEvent(self, evenement):
        super().focusOutEvent(evenement)
        self.update()

    def paintEvent(self, evenement):
        super().paintEvent(evenement)
        peintre = QPainter(self)
        if self.hasFocus():
            peintre.setPen(QPen(self.palette().highlight().color(), 2))
            peintre.drawRect(self.rect().adjusted(1, 1, -1, -1))
        if self.vue is not None and (self.zone or self.curseur):
            b = self.vue.boite
            cadre = QRectF(self._marge_gauche + b.gauche, MARGE_HAUT + b.haut, b.largeur, b.hauteur)
            peintre.setClipRect(cadre)

            def point(x, y):
                px, py = self.vue.vers_pixels(x, y)
                return QPointF(px + self._marge_gauche, py + MARGE_HAUT)
            if self.zone:
                (xa, ya), (xb, yb) = self.zone
                rectangle = QRectF(point(min(xa, xb) - 0.5, min(ya, yb) - 0.5),
                                   point(max(xa, xb) + 0.5, max(ya, yb) + 0.5))
                peintre.fillRect(rectangle, QColor(47, 111, 219, 50))
                peintre.setPen(QPen(QColor("#2f6fdb"), 1.5, Qt.DashLine))
                peintre.drawRect(rectangle)
            if self.curseur:
                p = point(*self.curseur)
                peintre.setPen(QPen(QColor("#2f6fdb"), 1))
                peintre.drawLine(QPointF(cadre.left(), p.y()), QPointF(cadre.right(), p.y()))
                peintre.drawLine(QPointF(p.x(), cadre.top()), QPointF(p.x(), cadre.bottom()))
        peintre.end()


class PanneauDotplot(QWidget):
    """Dessin, boutons de zoom, positions au survol et détail de la diagonale choisie."""
    agrandir_demande = Signal()

    def __init__(self, fenetre):
        super().__init__()
        self.fenetre = fenetre
        self.canvas = CanvasDotplot()
        self.figure = self.canvas.figure
        self.b_moins, self.b_plus, self.b_entiere, self.b_zone, self.b_agrandir = (QToolButton() for _ in range(5))
        for bouton, texte, nom, aide, action in (
                (self.b_moins, "−", "Réduire", "Voir plus large (touche −)", lambda: self.canvas.zoomer(1 / ZOOM ** 2)),
                (self.b_plus, "+", "Grossir", "Voir plus près (touche +)", lambda: self.canvas.zoomer(ZOOM ** 2)),
                (self.b_entiere, "Vue entière", "Vue entière", "Revenir à tout le dotplot (touche Début)",
                 self.canvas.vue_entiere),
                (self.b_zone, "Zone", "Zoomer sur une zone", "Zoomer sur une zone à tracer (ou Maj + glisser)", None),
                (self.b_agrandir, "Agrandir", "Agrandir le dotplot", "Ctrl+Maj+R ; Ctrl+0 ou Échap pour revenir",
                 self.agrandir_demande.emit)):
            bouton.setText(texte)
            bouton.setAccessibleName(nom)
            bouton.setToolTip(aide)
            if action:
                bouton.clicked.connect(lambda _=False, a=action: a())
        self.b_zone.setCheckable(True)
        self.b_zone.toggled.connect(self._mode_zone)
        self.survol = QLabel()
        self.survol.setFont(police_mono())
        self.survol.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.survol.setToolTip(AIDE)
        boutons = QHBoxLayout()
        boutons.setSpacing(4)
        for w in (self.b_moins, self.b_plus, self.b_entiere, self.b_zone, self.b_agrandir):
            boutons.addWidget(w)
        boutons.addStretch(1)
        self.barre = QBoxLayout(QBoxLayout.LeftToRight)
        self.barre.setSpacing(4)
        self.barre.addLayout(boutons)
        self.barre.addWidget(self.survol, 1)

        self.detail = QWidget()
        self.resume = QLabel()
        self.resume.setWordWrap(True)
        self.resume.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.b_extraire = QPushButton("Extraire…")
        self.b_extraire.setToolTip("Extraire les deux morceaux, celui de A et celui de B, vers la liste")
        self.b_extraire.setAccessibleName("Extraire les deux morceaux de la diagonale")
        self.b_extraire.clicked.connect(self.extraire)
        self.b_fermer = QToolButton()
        self.b_fermer.setText("✕")
        self.b_fermer.setAccessibleName("Ne plus montrer cette diagonale")
        self.b_fermer.setToolTip("Ne plus montrer cette diagonale (Échap)")
        self.b_fermer.clicked.connect(self.canvas.oublier_diagonale)
        self.texte = QPlainTextEdit()
        self.texte.setReadOnly(True)
        self.texte.setFont(police_mono())
        self.texte.setLineWrapMode(QPlainTextEdit.NoWrap)
        self.texte.setAccessibleName("Alignement de la diagonale")
        self.texte.setFixedHeight(3 * self.texte.fontMetrics().lineSpacing() + 32)      # et la barre de défilement
        self.texte.setAcceptDrops(False)
        boutons = QHBoxLayout()
        boutons.addWidget(self.b_extraire)
        boutons.addWidget(self.b_fermer)
        boutons.addStretch(1)
        self.haut = haut = QBoxLayout(QBoxLayout.LeftToRight)
        haut.setSpacing(4)
        haut.addWidget(self.resume, 1)
        haut.addLayout(boutons)
        disposition = QVBoxLayout(self.detail)
        disposition.setContentsMargins(0, 0, 0, 0)
        disposition.setSpacing(4)
        disposition.addLayout(haut)
        disposition.addWidget(self.texte)
        disposition.addStretch(1)

        disposition = QVBoxLayout(self)
        disposition.setContentsMargins(0, 0, 0, 0)
        disposition.setSpacing(4)
        disposition.addLayout(self.barre)
        self.corps = QBoxLayout(QBoxLayout.TopToBottom)
        self.corps.setSpacing(4)
        self.corps.addWidget(self.canvas, 1)
        self.corps.addWidget(self.detail)
        disposition.addLayout(self.corps, 1)
        self.canvas.survol.connect(self._survol)
        self.canvas.diagonale_changee.connect(self._diagonale)
        self.canvas.vue_changee.connect(self._boutons)
        self.canvas.zone_finie.connect(lambda: self.b_zone.setChecked(False))
        self._diagonale()
        self._boutons()

    def resizeEvent(self, evenement):
        """Le détail va à droite du dessin ou dessous, là où il lui laisse le plus de place ; s'il n'y en a pas assez, seul
        son résumé reste, et « Agrandir » montre tout."""
        super().resizeEvent(evenement)
        etroit, bas = self.width() < LARGE, self.height() < HAUT
        cote = self.width() >= LARGE_COTE and self._plus_grand_a_cote()
        self.barre.setDirection(QBoxLayout.TopToBottom if etroit else QBoxLayout.LeftToRight)
        self.haut.setDirection(QBoxLayout.TopToBottom if etroit or cote else QBoxLayout.LeftToRight)
        self.corps.setDirection(QBoxLayout.LeftToRight if cote else QBoxLayout.TopToBottom)
        self.detail.setFixedWidth(LARGE_DETAIL) if cote else self.detail.setMaximumWidth(16777215)
        if not cote:
            self.detail.setMinimumWidth(0)
        self.texte.setVisible(cote or not bas)

    def _plus_grand_a_cote(self):
        """Le dessin est à peu près carré : son côté, avec le détail à droite puis avec le détail dessous."""
        largeur = self.width() - 60 - MARGE_DROITE                  # 60 : graduations et nom de B
        hauteur = self.height() - self.barre.sizeHint().height() - MARGE_HAUT - MARGE_BAS
        detail = self.texte.height() + self.b_extraire.sizeHint().height() + 8
        return min(largeur - LARGE_DETAIL, hauteur) > min(largeur, hauteur - detail)

    def afficher(self, resultat):
        self.canvas.afficher(resultat)
        self._survol(None)

    def effacer(self):
        self.canvas.effacer()
        self._survol(None)
        self._boutons()

    def _boutons(self):
        vue = self.canvas.vue
        for b in (self.b_plus, self.b_zone, self.b_agrandir):
            b.setEnabled(vue is not None)
        for b in (self.b_moins, self.b_entiere):
            b.setEnabled(vue is not None and not vue.entiere)

    def _mode_zone(self, oui):
        self.canvas.mode_zone = oui
        if oui:
            self.survol.setText("Trace la zone sur le dotplot.")
            self.canvas.setFocus()

    def _survol(self, case):
        r = self.canvas.resultat
        if r is None:
            self.survol.clear()
        elif case:
            self.survol.setText(r.lettres(*case))
        else:
            self.survol.setText("Clique sur une diagonale. Molette : zoom.")

    def _diagonale(self):
        d = self.canvas.diagonale
        self.detail.setVisible(d is not None)
        if d is not None:
            resume, texte = self.canvas.resultat.alignement(d)
            self.resume.setText(resume)
            self.resume.setToolTip("" if len(texte) > 600 else texte)
            self.texte.setPlainText(texte)

    def extraire(self):
        d = self.canvas.diagonale
        if d is not None:
            ouvrir_extraction(self.fenetre, self.canvas.resultat.demandes(d))

    def figure_export(self, zone=False):
        """Figure à exporter : tout le dotplot, ou seulement la partie affichée ; noms entiers."""
        r, pouces, points_par_pouce = self.canvas.resultat, 6, 150
        etendue = self.canvas.vue.etendue if zone else (0.5, r.points.colonnes + 0.5, 0.5, r.points.lignes + 0.5)
        largeur, hauteur = etendue[1] - etendue[0], etendue[3] - etendue[2]
        cote = max(largeur, hauteur)
        w, h = pouces * largeur / cote, pouces * hauteur / cote
        marge = 1.2
        figure = Figure(figsize=(w + 2 * marge, h + 2 * marge))
        ax = figure.add_axes((marge / (w + 2 * marge), marge / (h + 2 * marge), w / (w + 2 * marge), h / (h + 2 * marge)))
        # carrés choisis pour 150 points par pouce : à 200 (export), chacun couvre plus d'un pixel et aucun ne se perd
        bloc = bloc_pour(largeur, hauteur, w * points_par_pouce, h * points_par_pouce)
        dessiner(ax, r, etendue, cote / (pouces * 100), bloc, (r.nom_a, r.nom_b), self.canvas.diagonale)
        return figure
