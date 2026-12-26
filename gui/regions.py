"""Onglet « Régions communes » de la comparaison A/B/C : carte, tableau des positions, exports.
Critère et calcul : core/regions.py."""
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.figure import Figure
from matplotlib.patches import Patch
from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (QAbstractItemView, QHBoxLayout, QLabel, QPushButton, QSpinBox, QTableWidget,
                               QTableWidgetItem, QVBoxLayout, QWidget)

from core.extraction import Demande
from core.processus import executer
from core.regions import (CATEGORIES, CLES, EXPLICATION, NOMS, couverture, des_trois, fusionner,
                          longueur_par_defaut, regions_communes, remarque, table_regions, texte_positions)
from gui.exports import exporter_csv, exporter_figure
from gui.extraction import ouvrir_extraction
from gui.theme import police_mono
from gui.travailleur import Travailleur

LIGNES_MAX, CARTE_MAX = 500, 150        # au-delà : illisible, et lent à dessiner
# hachures différentes : lisible sans distinguer les couleurs, ou imprimé en noir et blanc
STYLES = {"ABC": ("#0b5d3b", ""), "AB": ("#7fb5e6", "////"), "AC": ("#f0c05a", "...."), "BC": ("#dd9cc4", "xxxx")}


def tracer_regions(figure, regions, longueurs, noms, choisie=None):
    """Une bande par séquence : régions des trois au centre, chaque paire au-dessus dans sa bande. `choisie` : région
    encadrée. Sans dépendance à PySide6."""
    figure.clear()
    ax = figure.add_subplot(111)
    for rang, cle in enumerate(reversed(CLES)):
        ax.barh(rang, longueurs[cle], height=0.3, left=0.5, color="#eceef1", edgecolor="#5f6670", linewidth=0.8)
        for r in regions:
            couleur, hachure = STYLES[r["categorie"]]
            y, hauteur = rang, 0.3
            if r["categorie"] != "ABC":     # une bande par paire : elles peuvent se chevaucher
                paires = [c for c in CATEGORIES[1:] if cle in c]
                y, hauteur = rang + 0.24 + 0.17 * (r["categorie"] == paires[1]), 0.14
            barres = [(d - 0.5, f - d + 1) for d, f in fusionner(r["positions"][cle])]
            if barres:                      # broken_barh : une seule forme, même pour mille positions
                ax.broken_barh(barres, (y - hauteur / 2, hauteur), facecolor=couleur, hatch=hachure,
                               edgecolor="#2b2b2b" if hachure else couleur, linewidth=0.3)
                if r is choisie:
                    ax.broken_barh(barres, (y - hauteur / 2 - 0.025, hauteur + 0.05), facecolor="none",
                                   edgecolor="#000000", linewidth=1.5)
    ax.set_yticks(range(3), [f"{cle}  {noms[cle][:18]}" for cle in reversed(CLES)])
    ax.set_ylim(-0.3, 2.6)
    ax.set_xlim(0, max(longueurs.values()) + 1)
    for cote in ("top", "right", "left"):
        ax.spines[cote].set_visible(False)
    ax.tick_params(axis="y", length=0)
    presentes = [c for c in CATEGORIES if any(r["categorie"] == c for r in regions)]
    if presentes:
        ax.legend(handles=[Patch(facecolor=STYLES[c][0], hatch=STYLES[c][1], edgecolor="#2b2b2b", linewidth=0.3,
                                 label=NOMS[c].split(",")[0] if c != "ABC" else NOMS[c]) for c in presentes],
                  loc="lower center", bbox_to_anchor=(0.5, 1), ncols=4, frameon=False, fontsize=8)


class PageRegions(QWidget):
    def __init__(self, dialogue, a, b, c):
        """a, b, c : (identifiant, séquence)."""
        super().__init__()
        self.dialogue = dialogue
        self.identifiants = {cle: e[0] for cle, e in zip(CLES, (a, b, c))}
        self.sequences = [e[1] for e in (a, b, c)]
        self.regions = []
        self.tache = None
        self.a_refaire = False

        self.longueur = QSpinBox()
        self.longueur.setRange(2, 200)
        self.longueur.setSuffix(" lettres")
        self.longueur.setValue(dialogue.longueur_region or longueur_par_defaut(self.sequences))
        self.longueur.setAccessibleName("Longueur minimale d'une région")
        self.btn_csv = QPushButton("CSV…")
        self.btn_figure = QPushButton("Figure (PNG/SVG)…")
        barre = dialogue.fenetre.statusBar()
        self.btn_csv.clicked.connect(lambda: exporter_csv(
            self, table_regions(self.regions, self.identifiants), barre))
        self.btn_figure.clicked.connect(lambda: exporter_figure(
            self, self.figure, "Exporter les régions communes", barre))
        ligne = QHBoxLayout()
        self.titre = QLabel("Longueur minimale d'une région (?) :")
        ligne.addWidget(self.titre)
        self.btn_extraire = QPushButton("Extraire…")
        self.btn_extraire.setToolTip("Extraire la région choisie dans le tableau vers la liste")
        self.btn_extraire.clicked.connect(self.extraire)
        for w in (self.longueur, self.btn_csv, self.btn_figure, self.btn_extraire):
            ligne.addWidget(w)
        ligne.addStretch(1)
        self.resume = QLabel()
        self.resume.setWordWrap(True)
        self.detail = QLabel()              # à propos de la ligne choisie
        self.detail.setObjectName("note")
        self.detail.setWordWrap(True)
        self.figure = Figure(figsize=(6, 2.4), layout="constrained")
        self.canvas = FigureCanvasQTAgg(self.figure)
        self.canvas.setMinimumHeight(165)
        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(["Commune à", "Longueur", "Positions en A", "Positions en B",
                                              "Positions en C", "Segment"])
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.verticalHeader().hide()
        self.table.verticalHeader().setDefaultSectionSize(self.table.fontMetrics().lineSpacing() + 8)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.itemSelectionChanged.connect(self._dessiner)

        disposition = QVBoxLayout(self)
        disposition.addLayout(ligne)
        disposition.addWidget(self.resume)
        disposition.addWidget(self.canvas, 1)
        disposition.addWidget(self.detail)
        disposition.addWidget(self.table, 3)

        # une rafale de clics sur la flèche ne lance qu'un calcul
        self.delai = QTimer(self, singleShot=True, interval=250)
        self.delai.timeout.connect(self.calculer)
        self.longueur.valueChanged.connect(self._longueur_changee)
        self.calculer()

    def _longueur_changee(self, valeur):
        self.dialogue.longueur_region = valeur
        self.delai.start()

    def calculer(self):
        if self.tache is not None and self.tache.isRunning():
            self.a_refaire = True
            return
        self.delai.stop()
        n = self.longueur_calculee = self.longueur.value()
        for w in (self.titre, self.longueur, self.resume):
            w.setToolTip(EXPLICATION.format(n=n))
        # les anciennes régions ne correspondent plus à cette longueur (le rapport lit les deux)
        self.regions = []
        self.table.setRowCount(0)
        self._dessiner()
        self.detail.clear()
        self.resume.setText("Calcul en cours…")
        for b in (self.btn_csv, self.btn_figure):
            b.setEnabled(False)
        # mesuré : 2 ms pour 1 000 lettres, autant que 100 000 cellules d'alignement
        self.tache = Travailleur(executer, 100 * sum(map(len, self.sequences)), regions_communes, *self.sequences, n)
        self.tache.termine.connect(self._fin)
        self.tache.echec.connect(self._echec)
        self.tache.start()

    def _libere(self):
        self.tache.wait()
        if self.a_refaire:
            self.a_refaire = False
            self.calculer()
            return False
        return True

    def _echec(self, texte):
        if self._libere():
            self.resume.setText(f"Erreur : {texte}")

    def _fin(self, regions):
        if not self._libere():
            return
        self.regions = regions
        trois = sum(r["categorie"] == "ABC" for r in regions)
        phrases = [f"{trois} région(s) commune(s) aux trois, {len(regions) - trois} à deux séquences."]
        if regions:
            phrases.append("Part couverte par celles des trois : " + ", ".join(
                f"{cle} {100 * couverture(regions, cle)[0] / len(s):.0f} %"
                for cle, s in zip(CLES, self.sequences)) + ".")
        else:
            phrases.append("Essaie une longueur plus petite, ou regarde les alignements par paire.")
        if len(regions) > CARTE_MAX:
            phrases.append(f"La carte ne montre que les {CARTE_MAX} plus longues.")
        if len(regions) > LIGNES_MAX:
            phrases.append(f"Le tableau montre les {LIGNES_MAX} premières ; le CSV les contient toutes.")
        self.resume.setText(" ".join(phrases))
        self.positions_trois = des_trois(regions)
        self.table.blockSignals(True)
        self.table.clearContents()
        self.table.setRowCount(min(len(regions), LIGNES_MAX))
        for i, r in enumerate(regions[:LIGNES_MAX]):
            valeurs = [NOMS[r["categorie"]], str(r["longueur"]),
                       *(texte_positions(r["positions"][k]) for k in CLES), r["mot"]]
            for j, v in enumerate(valeurs):
                item = QTableWidgetItem(v)
                item.setToolTip(remarque(r, self.positions_trois))
                if j == 1:
                    item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                if j == 5:
                    item.setFont(police_mono())
                self.table.setItem(i, j, item)
        self.table.resizeColumnsToContents()
        for j in range(5):
            self.table.setColumnWidth(j, min(self.table.columnWidth(j), 220))
        self.table.clearSelection()
        self.table.blockSignals(False)
        self._dessiner()
        for b in (self.btn_csv, self.btn_figure):
            b.setEnabled(bool(regions))

    def _choisie(self):
        lignes = self.table.selectionModel().selectedRows()
        return self.regions[lignes[0].row()] if lignes and self.regions else None

    def extraire(self):
        """La première position de la région dans chaque séquence qui la contient ; les autres sont rappelées."""
        region, demandes = self._choisie(), []
        for cle, sequence in zip(CLES, self.sequences) if region else ():
            positions = region["positions"][cle]
            if positions:
                note = f"Autres positions de cette région : {texte_positions(positions[1:])}" if positions[1:] else ""
                demandes.append(Demande(self.identifiants[cle], sequence, *positions[0], note=note))
        if demandes:
            ouvrir_extraction(self.dialogue.fenetre, demandes, self.dialogue)

    def _dessiner(self):
        choisie = self._choisie()
        self.btn_extraire.setEnabled(choisie is not None)
        if choisie is not None:
            self.detail.setText(remarque(choisie, self.positions_trois) or " ")      # garde sa hauteur
        else:
            self.detail.setText("Clique sur une ligne pour l'encadrer sur la carte ou l'extraire." if self.regions else "")
        visibles = sorted(self.regions, key=lambda r: -r["longueur"])[:CARTE_MAX]
        if choisie is not None and not any(r is choisie for r in visibles):
            visibles.append(choisie)
        tracer_regions(self.figure, visibles, {k: len(s) for k, s in zip(CLES, self.sequences)},
                       self.identifiants, choisie)
        self.canvas.draw_idle()

    def attendre(self):
        self.a_refaire = False
        self.delai.stop()
        if self.tache is not None and self.tache.isRunning():
            self.tache.wait(10000)
