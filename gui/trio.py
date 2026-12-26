from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.figure import Figure
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFontDatabase
from PySide6.QtWidgets import (QAbstractItemView, QCheckBox, QComboBox, QDialog, QFileDialog,
                               QHBoxLayout, QLabel, QLineEdit, QPushButton,
                               QTableWidget, QTableWidgetItem, QTabWidget, QTextEdit,
                               QVBoxLayout, QWidget)

from core.comparaison import comparer
from core.dotplot import calculer, tracer_dotplot
from core.extraction import Demande
from core.limites import CELLULES_DOTPLOT, evaluer, pire_paire
from core.ncbi import telecharger_fasta
from core.processus import executer
from core.rapport import table_comparaison
from gui.couleurs import blocs_alignement, colorer_alignement
from gui.dialogues import (FenetreOutil, avertir, independante, message, ramener,
                           taille_acceptee, unique)
from gui.exports import exporter_csv
from gui.extraction import ouvrir_extraction
from gui.liste import FILTRE, court
from gui.perimes import AvertissementPerime
from gui.regions import PageRegions
from gui.reglages import reglages as parametres
from gui.travailleur import Travailleur

RIEN_EN_C = "C : (rien) — à charger ici, ou à choisir dans la liste"


def _calculer(sequences, mode, bareme, fenetre_dot, matrice_auto=False, seuil_dot=None):
    longueur_1, longueur_2 = pire_paire(len(s) for s in sequences.values())
    resultats = executer(longueur_1 * longueur_2, comparer, sequences, mode=mode,
                         matrice_auto=matrice_auto, **bareme)
    matrices = {}
    for r in resultats:
        a, b = sequences[r["a"]].upper(), sequences[r["b"]].upper()
        if len(a) * len(b) <= CELLULES_DOTPLOT:
            try:
                matrices[(r["a"], r["b"])] = calculer(a, b, fenetre=fenetre_dot, seuil=seuil_dot)
            except ValueError:
                pass
    return resultats, matrices


class DialogueTrio(FenetreOutil):
    CLE_GEOMETRIE = "trio"

    def __init__(self, fenetre):
        super().__init__(fenetre)
        self.fenetre = fenetre
        self.tache = None
        self.tache_c = None
        self.recherche = None
        self.page_regions = None        # onglet « Régions communes » de la dernière comparaison
        self.longueur_region = None     # longueur minimale choisie, None : selon la nature des séquences
        self.setWindowTitle("Comparaison de 3 séquences (A, B, C)")
        self.resize(760, 640)
        layout = QVBoxLayout(self)

        ligne = QHBoxLayout()
        btn_c = QPushButton("Charger C")
        btn_c.clicked.connect(self.charger_c)
        self.label_c = QLabel()
        self.maj_c()
        fenetre.roles_changes.connect(self.maj_c)
        self.mode = QComboBox()
        self.mode.addItems(["global", "semi-global", "local"])
        self.chk_auto = QCheckBox("Matrice BLOSUM automatique (80, 62 ou 45 : la plus proche du "
                                  "% d'identité) pour les protéines")
        self.chk_auto.setToolTip("Premier alignement en BLOSUM62, puis réalignement avec la matrice dont l'indice "
                                 "est le plus proche du % d'identité obtenu :\nBLOSUM45 au-dessous de 53,5 %, "
                                 "BLOSUM62 de 53,5 à 71 %, BLOSUM80 au-dessus.")
        self.btn_go = QPushButton("Comparer")
        self.btn_go.clicked.connect(self.comparer)
        for w in (btn_c, self.label_c):
            ligne.addWidget(w)
        ligne.addStretch(1)
        ligne.addWidget(self.mode)
        ligne.addWidget(self.btn_go)
        layout.addLayout(ligne)

        ligne_ncbi = QHBoxLayout()
        self.accession_c = QLineEdit()
        self.accession_c.setPlaceholderText("accession NCBI de C (ex. NP_003320.2)")
        self.accession_c.returnPressed.connect(self.telecharger_c)
        self.btn_ncbi_c = QPushButton("Télécharger")
        self.btn_ncbi_c.clicked.connect(self.telecharger_c)
        btn_chercher = QPushButton("Rechercher par mot-clé…")
        btn_chercher.clicked.connect(self.rechercher_c)
        ligne_ncbi.addWidget(QLabel("C depuis NCBI :"))
        for w in (self.accession_c, self.btn_ncbi_c, btn_chercher):
            ligne_ncbi.addWidget(w)
        layout.addLayout(ligne_ncbi)
        layout.addWidget(self.chk_auto)

        self.comparees = None           # séquences des résultats affichés, None sans résultat
        self.perime = AvertissementPerime()
        layout.addWidget(self.perime)
        fenetre.roles_changes.connect(self._maj_perime)
        self.onglets = QTabWidget()
        layout.addWidget(self.onglets, 1)

    @property
    def seq_c(self):
        """C est la même dans toute l'application : celle de la liste."""
        return self.fenetre.seqs["C"]

    def charger_c(self):
        reglages = parametres()
        chemin, _ = QFileDialog.getOpenFileName(self, "Ouvrir la séquence C", reglages.value("dossier", ""), FILTRE)
        if chemin:
            self.charger_fichier_c(chemin)

    def charger_fichier_c(self, chemin, origine=None):
        self.fenetre.importer([chemin], {0: "C"}, origine, parent=self, apres=lambda _: self.maj_c())

    def definir_c(self, entree):
        """Place (identifiant, séquence), ou None pour vider, dans C."""
        self.fenetre.definir_sequence("C", entree)

    def maj_c(self):
        entree = self.fenetre.liste.roles["C"]
        self.label_c.setText(f"C : {court(entree.nom)} — {entree.longueur}" if entree else RIEN_EN_C)
        self.label_c.setToolTip(entree.description if entree else "")

    def _cles(self):
        return [e.cle if e else None for e in self.fenetre.liste.roles.values()]

    def _resultats_affiches(self):
        self.comparees = self.cles_calcul
        self._maj_perime()

    def _maj_perime(self):
        """A, B ou C a changé depuis la comparaison affichée : le dire, sans l'effacer."""
        texte = ""
        if self.comparees and self.comparees != self._cles():
            noms = ", ".join(f"{r} : {court(nom, 24)}" for r, (nom, _) in zip("ABC", self.comparees))
            texte = (f"Résultats anciens : ils portent sur {noms}. A, B ou C a changé depuis : "
                     "relance avec « Comparer ».")
        self.perime.montrer(texte)

    def _email(self):
        return self.fenetre.email_ncbi(self)

    def telecharger_c(self):
        """Télécharge C par accession (core.ncbi : cache disque, base devinée du préfixe)."""
        if self.tache_c is not None and self.tache_c.isRunning():
            return
        accession = self.accession_c.text().strip()
        if not accession:
            self.accession_c.setFocus()
            return
        email = self._email()
        if not email:
            return
        self.btn_ncbi_c.setEnabled(False)
        self.origine_c = f"NCBI {accession}"
        self.label_c.setText(f"C : téléchargement de {accession}…")
        self.tache_c = Travailleur(telecharger_fasta, accession, email)
        self.tache_c.termine.connect(self._c_telecharge)
        self.tache_c.echec.connect(self._c_echec)
        self.tache_c.start()

    def _c_telecharge(self, chemin):
        self.tache_c.wait()
        self.btn_ncbi_c.setEnabled(True)
        self.charger_fichier_c(str(chemin), self.origine_c)

    def _c_echec(self, message):
        self.tache_c.wait()
        self.btn_ncbi_c.setEnabled(True)
        self.label_c.setText(f"C : erreur NCBI — {message}")

    def rechercher_c(self):
        """Recherche par mot-clé (même page que « Annotation et recherche »), chargée en C."""
        if self.recherche is None:
            from gui.outils2 import PageNCBI
            self.recherche = independante(QDialog())    # sans parent, gardée ici
            self.recherche.setWindowTitle("Rechercher la séquence C (NCBI)")
            self.recherche.resize(700, 450)
            self.page_recherche = PageNCBI(self, cibles=("C",),
                                           charger=lambda _role, chemin, origine: self._c_trouve(chemin, origine))
            QVBoxLayout(self.recherche).addWidget(self.page_recherche)
        ramener(self.recherche)

    def _c_trouve(self, chemin, origine):
        self.charger_fichier_c(chemin, origine)
        self.recherche.hide()

    def comparer(self):
        if self.tache is not None and self.tache.isRunning():
            return
        seqs = self.fenetre.seqs
        if not (seqs.get("A") and seqs.get("B") and self.seq_c):
            message(self, "Comparaison",
                                    "Choisis A, B et C dans la liste de la fenêtre principale, ou charge C ici.")
            return
        sequences = {f"A ({seqs['A'][0]})": seqs["A"][1],
                     f"B ({seqs['B'][0]})": seqs["B"][1],
                     f"C ({self.seq_c[0]})": self.seq_c[1]}
        longueurs = pire_paire(len(s) for s in sequences.values())
        if evaluer(*longueurs)[0] == "refuser":
            self._regions_seules(longueurs)
            return
        if not taille_acceptee(self, *longueurs, self._extraire_region):
            return
        bareme = {k: v.value() for k, v in self.fenetre.params.items()}
        self.btn_go.setEnabled(False)
        self._vider_onglets()
        self.sequences_comparees = [seqs["A"], seqs["B"], self.seq_c]
        self.cles_calcul = self._cles()
        self.onglets.addTab(QLabel("Calcul en cours…"), "Résumé")
        self.tache = Travailleur(_calculer, sequences, self.mode.currentText(),
                                 bareme, self.fenetre.spin.value(), self.chk_auto.isChecked(),
                                 self.fenetre.seuil.value())
        self.tache.termine.connect(self._fin)
        self.tache.echec.connect(self._echec)
        self.tache.start()

    def _regions_seules(self, longueurs):
        """Séquences trop longues à aligner : les régions communes, elles, restent rapides à calculer."""
        self._vider_onglets()
        self.sequences_comparees = [self.fenetre.seqs["A"], self.fenetre.seqs["B"], self.seq_c]
        self.cles_calcul = self._cles()
        texte = QLabel("Séquences trop longues pour être alignées ({} × {} lettres) : ni alignement ni dotplot.\n"
                       "Les régions communes sont dans l'onglet suivant.".format(*longueurs))
        texte.setWordWrap(True)
        texte.setAlignment(Qt.AlignTop)
        disposition = QVBoxLayout(texte)        # sous le texte, dans le même onglet
        disposition.addStretch(1)
        bouton = QPushButton("Extraire une région…")
        bouton.clicked.connect(lambda: self._extraire_region())
        disposition.addWidget(bouton, 0, Qt.AlignLeft)
        self.onglets.addTab(texte, "Résumé")
        self._ajouter_regions()
        self.onglets.setCurrentWidget(self.page_regions)
        self._resultats_affiches()

    def _extraire_region(self, consigne=""):
        ouvrir_extraction(self.fenetre, [Demande(*s) for s in self.sequences_comparees], self, consigne)

    def _ajouter_regions(self):
        self.page_regions = PageRegions(self, *self.sequences_comparees)
        self.onglets.addTab(self.page_regions, "Régions communes")

    def _echec(self, message):
        self.tache.wait()
        self.btn_go.setEnabled(True)
        self._vider_onglets()
        self.onglets.addTab(QLabel(f"Erreur : {message}"), "Résumé")

    def _fin(self, resultat):
        self.tache.wait()
        self.btn_go.setEnabled(True)
        resultats, matrices = resultat
        self._vider_onglets()
        self.onglets.addTab(self._page_resume(resultats), "Résumé")
        for r in resultats:
            self.onglets.addTab(self._page_paire(r, matrices.get((r["a"], r["b"]))),
                                f"{r['a'][0]}–{r['b'][0]}")
        self._ajouter_regions()
        self._resultats_affiches()

    def _vider_onglets(self):
        if self.page_regions is not None:
            self.page_regions.attendre()        # aucun QThread détruit en cours
            self.page_regions = None
        self.onglets.clear()
        self.comparees = None
        self._maj_perime()

    def _page_resume(self, resultats):
        page = QWidget()
        layout = QVBoxLayout(page)
        idx_meilleur = max(range(len(resultats)), key=lambda i: (resultats[i]["identite"], resultats[i]["score"]))
        meilleur = resultats[idx_meilleur]
        table = QTableWidget(len(resultats), 5)
        table.setHorizontalHeaderLabels(["Paire", "Score", "Identité (%)", "Similarité (%)",
                                         "Colonnes"])
        table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        table.horizontalHeader().setStretchLastSection(True)
        for i, r in enumerate(resultats):
            valeurs = [f"{r['a']}  vs  {r['b']}", f"{r['score']}",
                       f"{r['identite']:.1f}",
                       "—" if r["similarite"] is None else f"{r['similarite']:.1f}",
                       f"{len(r['ligne_a'])}"]
            for j, v in enumerate(valeurs):
                item = QTableWidgetItem(v)
                if i == idx_meilleur:
                    item.setBackground(QColor("#2e9e4f"))
                    item.setForeground(QColor("#ffffff"))
                table.setItem(i, j, item)
        table.resizeColumnsToContents()
        layout.addWidget(table)
        # avec la matrice automatique, chaque paire peut avoir son propre barème
        baremes = {r["bareme"] for r in resultats}
        if len(baremes) == 1:
            texte_bareme = resultats[0]["bareme"]
        else:
            texte_bareme = "\n".join(f"{r['a']} vs {r['b']} : {r['bareme']}" for r in resultats)
        layout.addWidget(QLabel(
            f"Paire la plus proche : {meilleur['a']} vs {meilleur['b']} "
            f"({meilleur['identite']:.1f} % d'identité)\n" + texte_bareme))
        btn_csv = QPushButton("Exporter en CSV…")
        btn_csv.clicked.connect(lambda: exporter_csv(
            self, table_comparaison(resultats), self.fenetre.statusBar()))
        layout.addWidget(btn_csv, 0, Qt.AlignLeft)
        layout.addStretch(1)
        return page

    def _page_paire(self, r, matrice):
        page = QWidget()
        layout = QVBoxLayout(page)
        if matrice is not None:
            figure = Figure(figsize=(4, 4), layout="tight")
            tracer_dotplot(matrice, figure.add_subplot(111), r["a"], r["b"])
            layout.addWidget(FigureCanvasQTAgg(figure), 1)
        else:
            layout.addWidget(QLabel("Dotplot non calculé (séquences trop longues "
                                    "ou fenêtre plus grande qu'une séquence)."))
        zone = QTextEdit()
        zone.setReadOnly(True)
        zone.setFont(QFontDatabase.systemFont(QFontDatabase.FixedFont))
        zone.setMaximumHeight(200)
        entete = [f"{r['a']} vs {r['b']} | score : {r['score']} | "
                  f"identité : {r['identite']:.1f} %", ""]
        zone.setHtml(colorer_alignement(entete + blocs_alignement(r["ligne_a"], r["ligne_b"])))
        layout.addWidget(zone)
        return page

    def done(self, resultat):
        # la fenêtre est seulement masquée (instance unique) : les calculs continuent
        if self.recherche is not None:
            self.recherche.close()
        super().done(resultat)

    def attendre(self):
        """Fin de l'application : attend les calculs et téléchargements en cours."""
        for tache in (self.tache, self.tache_c):
            if tache is not None and tache.isRunning():
                tache.wait(10000)
        if self.page_regions is not None:
            self.page_regions.attendre()
        if self.recherche is not None:
            self.page_recherche.attendre()


class TrioMixin:
    def ouvrir_trio(self):
        return unique(self, "_trio", DialogueTrio)
