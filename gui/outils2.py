from pathlib import Path

from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.figure import Figure
from PySide6.QtGui import QFontDatabase
from PySide6.QtWidgets import (QCheckBox, QComboBox, QFileDialog, QHBoxLayout, QLabel,
                               QLineEdit, QPlainTextEdit, QPushButton,
                               QSpinBox, QVBoxLayout, QWidget)

from core.alignement import type_sequence
from core.annotation import chercher_orfs, profil_hydropathie, regions_hydrophobes, traduire
from core.export import orfs_vers_gff3
from core.extraction import Demande
from core.liste import ROLES, nature_melangee
from core.rapport import table_hydropathie, table_orfs
from core.msa import aligner_et_decrire, texte_alignement, trouver_programme, vers_fasta
from gui.dialogues import avertir, message
from gui.exports import exporter_csv, exporter_figure
from gui.extraction import ouvrir_extraction
from gui.liste import VERS_LISTE, court, pluriel
from gui.reglages import reglages as parametres
from gui.travailleur import Travailleur


def _zone_texte():
    zone = QPlainTextEdit()
    zone.setReadOnly(True)
    zone.setFont(QFontDatabase.systemFont(QFontDatabase.FixedFont))
    return zone


# ---------------------------------------------------------------- traduction / ORF
def page_orf(dialogue):
    page = QWidget()
    layout = QVBoxLayout(page)
    ligne = QHBoxLayout()
    cible = QComboBox()
    cible.addItems(["A", "B"])
    longueur = QSpinBox()
    longueur.setRange(1, 5000)
    longueur.setValue(30)
    deux = QCheckBox("6 cadres")
    deux.setChecked(True)
    cadre = QComboBox()
    cadre.addItems(["1", "2", "3", "-1", "-2", "-3"])
    btn_orf = QPushButton("Chercher les ORF")
    btn_tr = QPushButton("Traduire le cadre")
    btn_gff = QPushButton("Exporter GFF3…")
    btn_gff.setEnabled(False)
    btn_csv = QPushButton("CSV…")
    btn_csv.setEnabled(False)
    for w in (QLabel("Séquence :"), cible, QLabel("ORF ≥"), longueur, QLabel("aa"), deux,
              btn_orf, cadre, btn_tr, btn_gff, btn_csv):
        ligne.addWidget(w)
    layout.addLayout(ligne)
    sortie = _zone_texte()
    layout.addWidget(sortie)
    bas = QHBoxLayout()
    choix_proteine = QComboBox()
    # par défaut, Qt garde la largeur du premier affichage, quand la liste est encore vide
    choix_proteine.setSizeAdjustPolicy(QComboBox.AdjustToContents)
    choix_proteine.setAccessibleName("Protéine à ajouter à la liste")
    btn_liste = QPushButton("Ajouter la protéine à la liste")
    btn_adn = QPushButton("Extraire l'ADN…")
    btn_adn.setToolTip("Extraire l'ORF choisi, codon stop compris, vers la liste")
    ajoutee = QLabel()
    ajoutee.setObjectName("note")
    for w in (choix_proteine, btn_liste, btn_adn):
        w.setEnabled(False)
        bas.addWidget(w)
    bas.addWidget(ajoutee, 1)
    layout.addLayout(bas)
    dernier = {}  # résultat de la dernière recherche d'ORF (pour l'export)

    def proposer(choix):
        """choix : [(texte, nom, protéine, origine, Demande de l'ADN ou None)] que l'on peut ajouter à la liste."""
        choix_proteine.clear()
        for texte, *donnees in choix:
            choix_proteine.addItem(texte, donnees)
        ajoutee.clear()
        for w in (choix_proteine, btn_liste):
            w.setEnabled(bool(choix))
        btn_adn.setEnabled(bool(choix) and choix[0][-1] is not None)

    def extraire_adn():
        ouvrir_extraction(dialogue.fenetre, [choix_proteine.currentData()[-1]], dialogue)

    def ajouter():
        nom, prot, origine, _ = choix_proteine.currentData()
        bilan = dialogue.fenetre.ajouter_calculee(nom, prot, origine)
        entree = bilan.entrees[0]
        ajoutee.setText(f"{court(entree.nom)} : " + ("ajoutée à la liste" if bilan.nouvelles else "déjà dans la liste"))
        ajoutee.setToolTip(entree.description)

    def chercher():
        entree = dialogue._sequence(cible.currentText())
        if entree is None:
            return
        ident, seq = entree
        if type_sequence(seq) != "nucleotide":
            message(dialogue, "ORF", "Cette séquence n'est pas de l'ADN.")
            return
        orfs = chercher_orfs(seq, longueur.value(), deux_brins=deux.isChecked())
        dernier.update(ident=ident, orfs=orfs)
        btn_gff.setEnabled(bool(orfs))
        btn_csv.setEnabled(bool(orfs))
        lignes = [f"{ident} : {len(orfs)} ORF complet(s) (ATG → stop)", ""]
        for o in orfs:
            prot = o["proteine"] if len(o["proteine"]) <= 60 else o["proteine"][:57] + "..."
            lignes.append(f"{o['brin']} cadre {o['cadre']:>2}  {o['debut']}–{o['fin']}  "
                          f"{o['longueur_aa']} aa  {prot}")
        sortie.setPlainText("\n".join(lignes))
        proposer([(f"ORF {o['debut']}–{o['fin']}, cadre {o['cadre']} ({o['longueur_aa']} aa)",
                   f"{ident}_ORF_{o['debut']}-{o['fin']}_cadre{o['cadre']}", o["proteine"],
                   f"traduction de {ident}, ORF {o['debut']}–{o['fin']}, brin {o['brin']}, cadre {o['cadre']}",
                   Demande(ident, seq, o["debut"], o["fin"], o["brin"] == "-")) for o in orfs])

    def traduire_cadre():
        entree = dialogue._sequence(cible.currentText())
        if entree is None:
            return
        ident, seq = entree
        if type_sequence(seq) != "nucleotide":
            message(dialogue, "Traduction", "Cette séquence n'est pas de l'ADN.")
            return
        prot = traduire(seq, int(cadre.currentText()))
        blocs = [prot[i:i + 60] for i in range(0, len(prot), 60)]
        sortie.setPlainText(f"{ident}, cadre {cadre.currentText()} ({len(prot)} aa)\n\n"
                            + "\n".join(blocs))
        n = cadre.currentText()
        proposer([(f"cadre {n} ({len(prot)} aa)", f"{ident}_cadre{n}", prot,
                   f"traduction de {ident}, cadre {n} en entier (* : stop)", None)] if prot else [])

    def exporter_gff3():
        if not dernier.get("orfs"):
            message(dialogue, "Export", "Aucun ORF à exporter.")
            return
        chemin, _ = QFileDialog.getSaveFileName(dialogue, "Exporter les ORF en GFF3",
                                                "", "GFF3 (*.gff3 *.gff)")
        if not chemin:
            return
        if "." not in Path(chemin).name:
            chemin += ".gff3"
        try:
            with open(chemin, "w", encoding="utf-8") as f:
                f.write(orfs_vers_gff3(dernier["ident"], dernier["orfs"]))
        except OSError as e:
            avertir(dialogue, "Export", f"Écriture impossible : {e}")
            return
        dialogue.fenetre.statusBar().showMessage(
            f"{len(dernier['orfs'])} ORF exporté(s) : {chemin}", 5000)

    btn_adn.clicked.connect(extraire_adn)
    btn_orf.clicked.connect(chercher)
    btn_tr.clicked.connect(traduire_cadre)
    btn_liste.clicked.connect(ajouter)
    btn_gff.clicked.connect(exporter_gff3)
    btn_csv.clicked.connect(lambda: exporter_csv(
        dialogue, table_orfs(dernier["ident"], dernier["orfs"]), dialogue.fenetre.statusBar()))
    return page


# ---------------------------------------------------------------- hydropathie
def page_hydro(dialogue):
    page = QWidget()
    layout = QVBoxLayout(page)
    ligne = QHBoxLayout()
    cible = QComboBox()
    cible.addItems(["A", "B"])
    fenetre = QSpinBox()
    fenetre.setRange(1, 99)
    fenetre.setSingleStep(2)
    fenetre.setValue(19)
    bouton = QPushButton("Tracer (Kyte-Doolittle)")
    btn_png = QPushButton("Figure (PNG/SVG)…")
    btn_csv = QPushButton("CSV…")
    for w in (btn_png, btn_csv):
        w.setEnabled(False)
    for w in (QLabel("Protéine :"), cible, QLabel("Fenêtre :"), fenetre, bouton, btn_png, btn_csv):
        ligne.addWidget(w)
    ligne.addStretch(1)
    layout.addLayout(ligne)
    figure = Figure(figsize=(5, 3))
    canvas = FigureCanvasQTAgg(figure)
    layout.addWidget(canvas, 3)
    sortie = _zone_texte()
    sortie.setMinimumHeight(sortie.fontMetrics().lineSpacing() * 4 + 16)
    layout.addWidget(sortie, 1)

    def tracer():
        entree = dialogue._sequence(cible.currentText())
        if entree is None:
            return
        ident, seq = entree
        if type_sequence(seq) == "nucleotide":
            message(dialogue, "Hydropathie",
                                    "Séquence nucléique : traduis-la d'abord (onglet ORF).")
            return
        try:
            profil = profil_hydropathie(seq, fenetre.value())
            regions = regions_hydrophobes(seq, fenetre.value())
        except ValueError as e:
            avertir(dialogue, "Hydropathie", str(e))
            return
        figure.clear()
        ax = figure.add_subplot(111)
        ax.plot([p for p, _ in profil], [s for _, s in profil], linewidth=1.2)
        ax.axhline(1.6, linestyle="--", linewidth=0.8, color="#d6453d")
        for debut, fin in regions:
            ax.axvspan(debut, fin, alpha=0.2, color="#d98a00")
        ax.set_xlabel("position")
        ax.set_ylabel("Kyte-Doolittle")
        ax.set_title(ident)
        figure.tight_layout()
        canvas.draw()
        # repris par les exports et par le rapport HTML
        dialogue.hydropathie = {"ident": ident, "seq": seq, "profil": profil, "figure": figure,
                                "legende": f"{ident}, fenêtre {fenetre.value()}, seuil 1,6"}
        btn_png.setEnabled(True)
        btn_csv.setEnabled(True)
        txt = [f"Fenêtre {fenetre.value()} ; seuil 1,6 (hélice transmembranaire : fenêtre 19)"]
        txt += [f"région hydrophobe {d}–{f} ({f - d + 1} aa)" for d, f in regions]
        if not regions:
            txt.append("aucune région au-dessus du seuil")
        sortie.setPlainText("\n".join(txt))

    bouton.clicked.connect(tracer)
    btn_png.clicked.connect(lambda: exporter_figure(
        dialogue, figure, "Exporter l'hydropathie", dialogue.fenetre.statusBar()))
    btn_csv.clicked.connect(lambda: exporter_csv(
        dialogue, table_hydropathie(dialogue.hydropathie["ident"], dialogue.hydropathie["profil"]),
        dialogue.fenetre.statusBar()))
    return page


# ---------------------------------------------------------------- alignement multiple
class PageMSA(QWidget):
    def __init__(self, dialogue):
        super().__init__()
        self.dialogue = dialogue
        self.programme = None
        self.entrees = []           # Entree du fichier ouvert ici
        self.resultat = None        # (alignement, outil)
        self.tache = None
        layout = QVBoxLayout(self)
        ligne = QHBoxLayout()
        btn_charger = QPushButton("Charger un multi-FASTA…")
        btn_charger.clicked.connect(self.charger)
        self.avec_ab = QCheckBox("Ajouter A et B")
        self.avec_ab.toggled.connect(self._maj_etat)
        self.avec_selection = QCheckBox("Sélection de la liste")
        self.avec_selection.setToolTip("Les séquences choisies dans la liste de la fenêtre principale "
                                       "(Ctrl+clic ou Maj+clic pour en choisir plusieurs)")
        self.avec_selection.setChecked(True)
        self.avec_selection.toggled.connect(self._maj_etat)
        dialogue.fenetre.panneau.selection_changee.connect(self._maj_etat)
        dialogue.fenetre.roles_changes.connect(self._maj_etat)
        self.nom_fichier = None
        self.btn_aligner = QPushButton("Aligner")
        self.btn_aligner.clicked.connect(self.aligner)
        self.btn_export = QPushButton("Exporter FASTA…")
        self.btn_export.clicked.connect(self.exporter)
        for w in (btn_charger, self.avec_selection, self.avec_ab, self.btn_aligner, self.btn_export):
            ligne.addWidget(w)
        ligne.addStretch(1)
        layout.addLayout(ligne)
        self.etat = QLabel()
        self._maj_etat()
        layout.addWidget(self.etat)
        self.sortie = _zone_texte()
        layout.addWidget(self.sortie)

    def charger(self):
        chemin, _ = QFileDialog.getOpenFileName(self, "Multi-FASTA", parametres().value("dossier", ""), "Tous (*)")
        if chemin:
            self.charger_fichier(chemin)

    def charger_fichier(self, chemin):
        """Les séquences du fichier rejoignent aussi la liste."""
        self.dialogue.fenetre.importer([chemin], parent=self, apres=self._charge)

    def _charge(self, lectures):
        if not lectures[0].entrees:
            return
        self.entrees = lectures[0].entrees
        self.nom_fichier = Path(lectures[0].chemin).name
        self.avec_selection.setChecked(False)       # sinon la sélection s'ajouterait au fichier
        self._maj_etat()

    def _maj_etat(self, *_):
        sources = []
        if self.nom_fichier:
            sources.append(f"{self.nom_fichier} ({pluriel(len(self.entrees), 'séquence')})")
        if self.avec_selection.isChecked():
            n = len(self.dialogue.fenetre.panneau.selection())
            sources.append(f"sélection de la liste ({pluriel(n, 'séquence')})")
        if self.avec_ab.isChecked():
            sources.append("séquences A et B")
        if self.programme is None:
            self.programme = trouver_programme()
        melange = " | attention : ADN et protéines mélangés" if nature_melangee(self._toutes()) else ""
        self.etat.setText(f"Source : {' + '.join(sources) or '(rien)'}{melange} | "
                          f"programme : {self.programme or 'introuvable — sudo apt install clustalo'}")

    def _toutes(self):
        """Entree à aligner, sans répéter celles qui viennent à la fois du fichier et de la liste."""
        fenetre = self.dialogue.fenetre
        entrees = {(e.nom_lu, e.empreinte): e for e in self.entrees}
        fichier = list(self.entrees)
        ajouts = list(fenetre.panneau.selection()) if self.avec_selection.isChecked() else []
        if self.avec_ab.isChecked():
            ajouts += [e for e in (fenetre.liste.roles[c] for c in "AB") if e]
        return fichier + [e for e in dict.fromkeys(ajouts) if (e.nom_lu, e.empreinte) not in entrees]

    def aligner(self):
        if self.tache is not None and self.tache.isRunning():
            return
        seqs = [e.paire for e in self._toutes()]
        if len(seqs) < 2:
            message(self, "Alignement multiple",
                                    "Choisis au moins deux séquences dans la liste de la fenêtre principale "
                                    "(Ctrl+clic), ou charge un multi-FASTA.")
            return
        self.btn_aligner.setEnabled(False)
        self.sortie.setPlainText("Calcul en cours…")
        self.tache = Travailleur(aligner_et_decrire, seqs)
        self.tache.termine.connect(self._fin)
        self.tache.echec.connect(self._echec)
        self.tache.start()

    def _echec(self, message):
        self.tache.wait()
        self.btn_aligner.setEnabled(True)
        self.sortie.setPlainText(f"Erreur : {message}")

    def _fin(self, resultat):
        self.tache.wait()
        self.btn_aligner.setEnabled(True)
        self.resultat = resultat
        self.sortie.setPlainText(texte_alignement(*self.resultat))
        self.dialogue.fenetre.maj_etat()

    def exporter(self):
        if not self.resultat:
            message(self, "Export", "Aucun alignement à exporter.")
            return
        chemin, _ = QFileDialog.getSaveFileName(self, "Exporter l'alignement",
                                                "", "FASTA (*.fasta *.fa)")
        if not chemin:
            return
        if "." not in Path(chemin).name:
            chemin += ".fasta"
        with open(chemin, "w", encoding="utf-8") as f:
            alignement, outil = self.resultat
            f.write(vers_fasta(alignement, outil=outil))
        self.dialogue.fenetre.statusBar().showMessage(f"Alignement exporté : {chemin}", 5000)

    def attendre(self):
        if self.tache is not None and self.tache.isRunning():
            self.tache.wait(10000)


def page_msa(dialogue):
    page = PageMSA(dialogue)
    dialogue._page_msa = page
    return page


# ---------------------------------------------------------------- recherche NCBI
from PySide6.QtWidgets import QListWidget, QListWidgetItem  # noqa: E402

from core.ncbi import rechercher, telecharger_fasta  # noqa: E402


class PageNCBI(QWidget):
    """Recherche par mot-clé. dialogue doit avoir .fenetre (e-mail) ; charger(role, chemin, origine)
    reçoit le FASTA téléchargé (role : A, B, C, ou None pour la liste seulement ; par défaut :
    fenetre.charger_chemin)."""

    def __init__(self, dialogue, cibles=(VERS_LISTE, *ROLES), charger=None):
        super().__init__()
        self.dialogue = dialogue
        self.rappel = charger or dialogue.fenetre.charger_chemin
        self.tache = None
        layout = QVBoxLayout(self)
        ligne = QHBoxLayout()
        self.terme = QLineEdit()
        self.terme.setPlaceholderText("ex. TP53[Gene] AND human[Organism] AND refseq[filter]")
        self.base = QComboBox()
        self.base.addItems(["nucleotide", "protein"])
        self.maximum = QSpinBox()
        self.maximum.setRange(1, 100)
        self.maximum.setValue(20)
        self.btn_chercher = QPushButton("Chercher")
        self.btn_chercher.clicked.connect(self.chercher)
        self.terme.returnPressed.connect(self.chercher)
        for w in (self.terme, self.base, self.maximum, self.btn_chercher):
            ligne.addWidget(w)
        layout.addLayout(ligne)
        self.liste = QListWidget()
        self.liste.setFont(QFontDatabase.systemFont(QFontDatabase.FixedFont))
        self.liste.itemDoubleClicked.connect(lambda _: self.charger())
        layout.addWidget(self.liste, 1)
        bas = QHBoxLayout()
        self.cible = QComboBox()
        self.cible.addItems(list(cibles))
        self.btn_charger = QPushButton("Charger la sélection")
        self.btn_charger.clicked.connect(self.charger)
        self.etat = QLabel("L'e-mail est lu dans le champ de la fenêtre principale.")
        for w in (QLabel("Charger dans :"), self.cible, self.btn_charger):
            bas.addWidget(w)
        bas.addWidget(self.etat, 1)
        layout.addLayout(bas)

    def _email(self):
        return self.dialogue.fenetre.email_ncbi(self)

    def _lancer(self, fonction, args, apres):
        if self.tache is not None and self.tache.isRunning():
            return False
        self.btn_chercher.setEnabled(False)
        self.btn_charger.setEnabled(False)
        self.tache = Travailleur(fonction, *args)
        self.tache.termine.connect(lambda r: self._fin(apres, r))
        self.tache.echec.connect(self._echec)
        self.tache.start()
        return True

    def _libere(self):
        self.tache.wait()
        self.btn_chercher.setEnabled(True)
        self.btn_charger.setEnabled(True)

    def _fin(self, apres, resultat):
        self._libere()
        apres(resultat)

    def _echec(self, message):
        self._libere()
        self.etat.setText(f"Erreur : {message}")

    def chercher(self):
        email = self._email()
        if not email:
            return
        self.etat.setText("Recherche en cours…")
        self._lancer(rechercher, (self.terme.text(), email, self.base.currentText(),
                                  self.maximum.value()), self._afficher)

    def _afficher(self, resultats):
        self.liste.clear()
        for r in resultats:
            item = QListWidgetItem(f"{r['accession']:<14} {r['longueur']:>8}  {r['titre']}")
            item.setData(256, r["accession"])   # 256 = Qt.UserRole
            self.liste.addItem(item)
        self.etat.setText(f"{len(resultats)} résultat(s)" if resultats else "Aucun résultat.")

    def charger(self):
        item = self.liste.currentItem()
        if item is None:
            message(self, "NCBI", "Sélectionne d'abord un résultat.")
            return
        email = self._email()
        if not email:
            return
        accession = item.data(256)
        self.etat.setText(f"Téléchargement de {accession}…")
        self.accession = accession
        self._lancer(telecharger_fasta, (accession, email), self._charge)

    def _charge(self, chemin):
        cible = self.cible.currentText()
        self.rappel(cible if cible in ROLES else None, str(chemin), f"NCBI {self.accession}")
        self.etat.setText(f"{self.accession} : dans la liste" + (f", utilisée comme {cible}" if cible in ROLES else ""))

    def attendre(self):
        if self.tache is not None and self.tache.isRunning():
            self.tache.wait(10000)


def page_ncbi(dialogue):
    page = PageNCBI(dialogue)
    dialogue._page_ncbi = page
    return page
