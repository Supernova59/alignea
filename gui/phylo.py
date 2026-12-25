"""Onglet « Phylogénie » du dialogue Annotation et recherche : arbre UPGMA / NJ
à partir de A, B, C, d'un multi-FASTA ou des séquences choisies dans la liste. Calculs dans core.phylo ; dessin matplotlib ici."""
from pathlib import Path

from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.figure import Figure
from PySide6.QtWidgets import (QCheckBox, QComboBox, QFileDialog, QHBoxLayout, QLabel,
                               QPlainTextEdit, QPushButton, QSpinBox, QVBoxLayout,
                               QWidget)

from core.liste import nature_melangee
from core.phylo import (annoter, bootstrap, feuilles, matrice_distances, neighbor_joining,
                        upgma, vers_newick)
from gui.dialogues import avertir, message
from gui.liste import court, pluriel
from gui.perimes import AvertissementPerime
from gui.reglages import reglages as parametres
from gui.theme import police_mono
from gui.travailleur import Travailleur

MAX_SEQUENCES = 60
MAX_CASES_TOTAL = 25_000_000   # somme des len(a)·len(b) si les paires doivent être alignées
ABC, MULTI, SELECTION = range(3)      # ordre de la liste « Source »
METHODES = {"UPGMA": upgma, "Neighbor-joining (NJ)": neighbor_joining}


def noms_uniques(entrees):
    """[(id, seq)] → [(id unique, seq)] : suffixe _2, _3… pour les identifiants répétés."""
    vus, sortie = {}, []
    for ident, seq in entrees:
        ident = ident or "sequence"
        vus[ident] = vus.get(ident, 0) + 1
        sortie.append((ident if vus[ident] == 1 else f"{ident}_{vus[ident]}", seq))
    return sortie


def semble_aligne(entrees):
    seqs = [s for _, s in entrees]
    return len(seqs) >= 2 and len({len(s) for s in seqs}) == 1 and any("-" in s for s in seqs)


def _calculer(entrees, methode, jukes_cantor_adn, alignees, repetitions=0):
    noms, matrice = matrice_distances(entrees, jukes_cantor_adn, alignees)
    arbre = METHODES[methode](noms, matrice)
    if repetitions:          # bootstrap : seulement sur un alignement fourni
        supports = bootstrap(entrees, METHODES[methode], repetitions,
                             jukes_cantor_adn=jukes_cantor_adn)
        arbre = annoter(arbre, supports)
    return noms, matrice, arbre


def dessiner_arbre(arbre, ax):
    """Phylogramme rectangulaire : abscisse = distance depuis la racine (branches négatives
    ramenées à 0), supports de bootstrap écrits à gauche des nœuds qui en ont.
    Retourne le nombre de branches négatives."""
    ordre = {nom: i for i, nom in enumerate(feuilles(arbre))}
    negatives = [0]
    xmax = [0.0]

    def tracer(noeud, x):
        xmax[0] = max(xmax[0], x)
        if not noeud["enfants"]:
            y = ordre[noeud["nom"]]
            ax.text(x, y, "  " + noeud["nom"], va="center", fontsize=9)
            return y
        ys = []
        for enfant, longueur in noeud["enfants"]:
            if longueur < 0:
                negatives[0] += 1
            x_enfant = x + max(longueur, 0.0)
            y = tracer(enfant, x_enfant)
            ax.plot([x, x_enfant], [y, y], color="#333333", lw=1.4)
            ys.append(y)
        ax.plot([x, x], [min(ys), max(ys)], color="#333333", lw=1.4)
        y = sum(ys) / len(ys)
        if noeud.get("support") is not None:
            ax.text(x, y, f"{noeud['support']:.0f} ", ha="right", va="bottom",
                    fontsize=7, color="#b5520b")
        return y

    tracer(arbre, 0.0)
    ax.set_yticks([])
    for cote in ("left", "right", "top"):
        ax.spines[cote].set_visible(False)
    ax.set_xlabel("distance")
    ax.set_ylim(-0.7, len(ordre) - 0.3)
    ax.set_xlim(0, (xmax[0] or 1) * 1.35)    # place pour les noms
    ax.invert_yaxis()
    return negatives[0]


class PagePhylo(QWidget):
    def __init__(self, dialogue):
        super().__init__()
        self.dialogue = dialogue
        self.tache = None
        self.multi = []
        self.nom_fichier = None
        self.newick = None
        self.comparees = []             # séquences de l'arbre affiché
        layout = QVBoxLayout(self)

        ligne = QHBoxLayout()
        self.source = QComboBox()
        self.source.addItems(["Séquences A, B, C", "Multi-FASTA", "Sélection de la liste"])
        self.source.currentIndexChanged.connect(self._effacer)
        self.btn_c = QPushButton("Charger C…")
        self.btn_c.clicked.connect(self.charger_c)
        self.btn_multi = QPushButton("Charger un multi-FASTA…")
        self.btn_multi.clicked.connect(self.charger_multi)
        for w in (QLabel("Source :"), self.source, self.btn_c, self.btn_multi):
            ligne.addWidget(w)
        ligne.addStretch(1)
        layout.addLayout(ligne)

        ligne = QHBoxLayout()
        self.methode = QComboBox()
        self.methode.addItems(list(METHODES))
        self.jc = QCheckBox("Correction de Jukes-Cantor (ADN)")
        self.alignees = QCheckBox("Séquences déjà alignées")
        self.alignees.setToolTip("Sinon chaque paire est alignée en global avant le calcul "
                                 "de la p-distance (colonnes avec gap ignorées).")
        self.bootstrap = QSpinBox()
        self.bootstrap.setRange(0, 1000)
        self.bootstrap.setSingleStep(100)
        self.bootstrap.setValue(100)
        self.bootstrap.setPrefix("bootstrap ")
        self.bootstrap.setSpecialValueText("sans bootstrap")
        self.bootstrap.setToolTip("Répétitions (colonnes rééchantillonnées avec remise) ; "
                                  "seulement pour des séquences déjà alignées.")
        self.alignees.toggled.connect(self.bootstrap.setEnabled)
        self.bootstrap.setEnabled(False)
        self.btn_arbre = QPushButton("Construire l'arbre")
        self.btn_arbre.clicked.connect(self.construire)
        self.btn_export = QPushButton("Exporter Newick…")
        self.btn_export.clicked.connect(self.exporter)
        for w in (self.methode, self.jc, self.alignees, self.bootstrap, self.btn_arbre,
                  self.btn_export):
            ligne.addWidget(w)
        ligne.addStretch(1)
        layout.addLayout(ligne)

        self.etat = QLabel()
        self.etat.setWordWrap(True)
        layout.addWidget(self.etat)
        self.perime = AvertissementPerime()
        layout.addWidget(self.perime)
        self.figure = Figure(figsize=(5, 3))
        self.canvas = FigureCanvasQTAgg(self.figure)
        layout.addWidget(self.canvas, 3)
        self.sortie = QPlainTextEdit()
        self.sortie.setReadOnly(True)
        self.sortie.setFont(police_mono())
        self.sortie.setMinimumHeight(self.sortie.fontMetrics().lineSpacing() * 4 + 16)
        layout.addWidget(self.sortie, 1)
        self._maj_etat()
        dialogue.fenetre.roles_changes.connect(self._maj_etat)
        dialogue.fenetre.panneau.selection_changee.connect(self._maj_etat)

    # ---------- sources ----------
    def _entrees(self):
        """Entree de la source choisie."""
        fenetre, source = self.dialogue.fenetre, self.source.currentIndex()
        if source == MULTI:
            return list(self.multi)
        if source == SELECTION:
            return fenetre.panneau.selection()
        return list(dict.fromkeys(e for e in fenetre.liste.roles.values() if e))

    def _demander(self, titre):
        return QFileDialog.getOpenFileName(
            self, titre, parametres().value("dossier", ""),
            "Tous (*);;Séquences (*.fasta *.fa *.fna *.faa *.aln *.gb *.gbk)")[0]

    def charger_c(self):
        chemin = self._demander("Ouvrir la séquence C")
        if chemin:
            self.dialogue.fenetre.importer([chemin], {0: "C"}, parent=self)

    def charger_multi(self):
        chemin = self._demander("Ouvrir un multi-FASTA")
        if chemin:
            self.charger_fichier(chemin)

    def charger_fichier(self, chemin):
        """Les séquences du fichier rejoignent aussi la liste."""
        self.dialogue.fenetre.importer([chemin], parent=self, apres=self._charge)

    def _charge(self, lectures):
        entrees = lectures[0].entrees
        if entrees:
            self.multi = entrees
            self.nom_fichier = Path(lectures[0].chemin).name
            self.source.setCurrentIndex(MULTI)
            self.alignees.setChecked(semble_aligne([e.paire for e in entrees]))
            self._effacer()

    def _effacer(self):
        """La source a changé : l'arbre affiché ne lui correspond plus."""
        self.newick = None
        self.figure.clear()
        self.canvas.draw()
        self.sortie.clear()
        self._maj_etat()

    def _maj_etat(self, *_):
        source, entrees = self.source.currentIndex(), self._entrees()
        self.btn_c.setVisible(source == ABC)
        self.btn_multi.setVisible(source == MULTI)
        if source == MULTI:
            texte = (f"{self.nom_fichier} : {pluriel(len(entrees), 'séquence')}" if self.nom_fichier
                     else "Aucun multi-FASTA chargé.")
        elif source == SELECTION:
            texte = (f"{pluriel(len(entrees), 'séquence')} : " + ", ".join(court(e.nom, 24) for e in entrees[:6])
                     + ("…" if len(entrees) > 6 else "") if entrees else
                     "Choisis au moins 3 séquences dans la liste de la fenêtre principale (Ctrl+clic ou Maj+clic).")
        else:
            texte = " | ".join(f"{cle} : {court(e.nom, 24)} ({e.longueur})" if e else f"{cle} : —"
                               for cle, e in self.dialogue.fenetre.liste.roles.items())
        if nature_melangee(entrees):
            texte += " | attention : ADN et protéines mélangés"
        self.etat.setText(texte)
        self.btn_export.setEnabled(self.newick is not None)
        self._maj_perime(entrees)

    def _maj_perime(self, entrees):
        """Les séquences ont changé depuis l'arbre affiché : le dire, sans l'effacer. L'ordre ne compte pas."""
        texte = ""
        if self.newick and self.comparees != sorted(e.cle for e in entrees):
            noms = [court(nom, 24) for nom, _ in self.comparees]
            texte = (f"Résultat ancien : cet arbre porte sur {', '.join(noms[:6])}{'…' if len(noms) > 6 else ''}. "
                     "Les séquences ont changé depuis : relance avec « Construire l'arbre ».")
        self.perime.montrer(texte)

    # ---------- calcul ----------
    def construire(self):
        if self.tache is not None and self.tache.isRunning():
            return
        self._maj_etat()
        choisies = self._entrees()
        entrees = noms_uniques([e.paire for e in choisies])
        if len(entrees) < 3:
            message(self, "Phylogénie",
                                    "Il faut au moins 3 séquences différentes (A, B et C, un multi-FASTA, ou la "
                                    "sélection de la liste).")
            return
        if len(entrees) > MAX_SEQUENCES:
            avertir(self, "Phylogénie", f"Au plus {MAX_SEQUENCES} séquences.")
            return
        alignees = self.alignees.isChecked()
        if not alignees:
            longueurs = [len(s) for _, s in entrees]
            cases = sum(a * b for i, a in enumerate(longueurs) for b in longueurs[i + 1:])
            if cases > MAX_CASES_TOTAL:
                avertir(self, "Phylogénie",
                                    "Séquences trop longues pour les aligner deux à deux : "
                                    "fais d'abord un alignement multiple, puis coche "
                                    "« Séquences déjà alignées ».")
                return
        repetitions = self.bootstrap.value() if alignees else 0
        self.contexte = (self.methode.currentText(), self.jc.isChecked(), alignees, repetitions)
        self.cles_calcul = sorted(e.cle for e in choisies)
        self.btn_arbre.setEnabled(False)
        self.sortie.setPlainText("Calcul en cours…")
        self.tache = Travailleur(_calculer, entrees, *self.contexte)
        self.tache.termine.connect(self._fin)
        self.tache.echec.connect(self._echec)
        self.tache.start()

    def _echec(self, message):
        self.tache.wait()
        self.btn_arbre.setEnabled(True)
        self.sortie.setPlainText(f"Erreur : {message}")

    def _fin(self, resultat):
        self.tache.wait()
        self.btn_arbre.setEnabled(True)
        noms, matrice, arbre = resultat
        methode, jc, alignees, repetitions = self.contexte
        self.newick = vers_newick(arbre)
        self.comparees = self.cles_calcul
        self.figure.clear()
        ax = self.figure.add_subplot(111)
        negatives = dessiner_arbre(arbre, ax)
        ax.set_title(methode + (" (non raciné, dessiné depuis le nœud central)"
                                if methode != "UPGMA" else ""), fontsize=9)
        self.figure.tight_layout()
        self.canvas.draw()
        distance = "Jukes-Cantor" if jc else "p-distance"
        origine = "alignement fourni" if alignees else "paires alignées en global"
        largeur = min(max(len(n) for n in noms), 14)
        if repetitions:
            support = f"bootstrap {repetitions} répétitions (% sur les nœuds)"
        else:
            support = "sans bootstrap" + ("" if alignees else " (alignement requis)")
        lignes = [f"{methode} | {distance} | {origine} | {support}", ""]
        lignes.append(" " * (largeur + 1) + " ".join(f"{n[:7]:>7}" for n in noms))
        for nom, rang in zip(noms, matrice):
            lignes.append(f"{nom[:largeur]:<{largeur}} " + " ".join(f"{x:7.4f}" for x in rang))
        if negatives:
            lignes += ["", f"{negatives} branche(s) négative(s) (NJ) : dessinée(s) à 0, "
                       "valeur exacte dans le Newick."]
        lignes += ["", "Newick :", self.newick]
        self.sortie.setPlainText("\n".join(lignes))
        self._maj_etat()

    def exporter(self):
        if not self.newick:
            return
        chemin, _ = QFileDialog.getSaveFileName(self, "Exporter l'arbre (Newick)", "",
                                                "Newick (*.nwk *.newick *.tre)")
        if not chemin:
            return
        if "." not in Path(chemin).name:
            chemin += ".nwk"
        with open(chemin, "w", encoding="utf-8") as f:
            f.write(self.newick + "\n")
        self.dialogue.fenetre.statusBar().showMessage(f"Arbre exporté : {chemin}", 5000)

    def showEvent(self, event):          # A/B/C peuvent avoir changé entre-temps
        self._maj_etat()
        super().showEvent(event)

    def attendre(self):
        if self.tache is not None and self.tache.isRunning():
            self.tache.wait(10000)


def page_phylo(dialogue):
    page = PagePhylo(dialogue)
    dialogue._page_phylo = page
    return page
