import os
from pathlib import Path

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QActionGroup, QIcon, QKeySequence
from PySide6.QtWidgets import (QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QGridLayout,
                               QFormLayout, QGroupBox, QPushButton, QLabel, QFileDialog,
                               QMessageBox, QSpinBox, QComboBox, QLineEdit, QDoubleSpinBox,
                               QTextEdit, QCheckBox, QStackedWidget, QApplication, QSplitter)
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.figure import Figure

from core.genbank import lire_sequences
from core.dotplot import dotplot, tracer_dotplot
from core.alignement import aligner_complet, type_sequence
from core.chemins import icone_application
from core.limites import CELLULES_DOTPLOT
from core.processus import executer
from core.version import NOM
from core.ncbi import telecharger_fasta
from core.sequences import complement_inverse
from gui.apropos import AProposMixin
from gui.exports import ExportMixin
from gui.didactique import CoursMixin
from gui.blast import BlastMixin
from gui.couleurs import colorer_alignement
from gui.session import SessionMixin
from gui.trio import TrioMixin
from gui.demo import DemoMixin
from gui.outils import OutilsMixin
from gui.travailleur import Travailleur
from gui.reglages import memoriser_geometrie, restaurer_geometrie, reglages as parametres
from gui.depot import repartir
from gui.dialogues import message, montrer_onglet, taille_acceptee
from gui.disposition import ecrire_tailles, lire_tailles, tailles_initiales
from gui.menus import GROUPES as GROUPES_ANALYSES, cible as cible_analyse
from gui.theme import CHOIX, appliquer_theme, police_mono
from gui.stringence import ajuster_seuil, nature, stringence_par_defaut

ACCUEIL = ("Charge une séquence A et B, puis lance un dotplot ou un alignement.\n\n"
           "Dépose ici un ou deux fichiers FASTA, ou passe par Fichier > Charger\n"
           "(Ctrl+O / Ctrl+Shift+O) ou un téléchargement NCBI ;\n"
           "le menu Analyses ouvre les autres outils (BLAST, NCBI, phylogénie, cours…).")


class Fenetre(AProposMixin, CoursMixin, BlastMixin, DemoMixin, TrioMixin, OutilsMixin, ExportMixin,
              SessionMixin, QMainWindow):
    def __init__(self, presence=None):
        super().__init__()
        self.presence = presence
        self.tache = None
        self.setWindowTitle(NOM)
        # icône de toutes les fenêtres (principale et outils) ; assets/ est embarqué par alignea.spec
        QApplication.instance().setWindowIcon(QIcon(str(icone_application())))
        self.choix_theme = parametres().value("theme", "systeme")
        if self.choix_theme not in CHOIX:
            self.choix_theme = "systeme"
        appliquer_theme(QApplication.instance(), self.choix_theme)
        QApplication.instance().styleHints().colorSchemeChanged.connect(self._schema_systeme)
        self.seqs = {"A": None, "B": None}  # (identifiant, séquence)
        self.labels = {}
        self.analyse = None         # dernier alignement affiché (voir core.rapport)
        self.contexte_dot = None    # séquences et réglages du dotplot affiché
        self.types = {"A": None, "B": None}  # type_sequence mis en cache au chargement

        centre = QWidget()
        self.setCentralWidget(centre)
        layout = QVBoxLayout(centre)

        layout.addWidget(self._cadre_sequences())
        reglages = QHBoxLayout()
        reglages.addWidget(self._cadre_dotplot())
        reglages.addWidget(self._cadre_alignement(), 1)
        layout.addLayout(reglages)

        self._creer_menus()

        # zone centrale : page 0 = accueil, page 1 = résultats (dotplot + alignement)
        self.zone = QStackedWidget()
        self.accueil = QLabel(ACCUEIL)
        self.accueil.setObjectName("accueil")
        self.accueil.setAlignment(Qt.AlignCenter)
        self.accueil.setWordWrap(True)
        self.zone.addWidget(self.accueil)

        # résultats : dotplot en haut, alignement texte en bas, séparés par une poignée
        self.separateur = QSplitter(Qt.Vertical)
        self.separateur.setObjectName("resultats")        # poignée courte et centrée (gui/theme.py)
        self.separateur.setChildrenCollapsible(False)
        self.separateur.setHandleWidth(8)
        self.figure = Figure(figsize=(5, 5), layout="tight")   # recalculé à chaque redimensionnement
        self.canvas = FigureCanvasQTAgg(self.figure)
        self.canvas.setMinimumHeight(120)
        self.separateur.addWidget(self.canvas)

        self.sortie = QTextEdit()
        self.sortie.setReadOnly(True)
        self.sortie.setFont(police_mono())
        self.sortie.setLineWrapMode(QTextEdit.NoWrap)      # défilement horizontal
        self.sortie.setMinimumHeight(self.sortie.fontMetrics().lineSpacing() * 6 + 16)
        self.separateur.addWidget(self.sortie)
        self.separateur.setStretchFactor(0, 3)
        self.separateur.setStretchFactor(1, 2)
        self.zone.addWidget(self.separateur)
        layout.addWidget(self.zone, 1)

        # barre d'état : messages temporaires à gauche, état permanent à droite
        self.etat_seqs, self.etat_mode, self.etat_resultat = QLabel(), QLabel(), QLabel("aucun résultat")
        for w in (self.etat_seqs, self.etat_mode, self.etat_resultat):
            self.statusBar().addPermanentWidget(w)
        self.mode.currentTextChanged.connect(self.maj_etat)

        # glisser-déposer : sans cela, les zones de texte capteraient le fichier elles-mêmes
        self.setAcceptDrops(True)
        for w in (self.accession, self.email, self.sortie, self.sortie.viewport()):
            w.setAcceptDrops(False)

        self._occupe = False
        self.accession.textChanged.connect(self.maj_etat)
        self.maj_etat()
        self._restaurer_disposition()

    # ---------- disposition (tailles mémorisées entre deux lancements) ----------
    def _restaurer_disposition(self):
        if not restaurer_geometrie(self, "fenetre"):
            self.resize(980, 820)
        try:
            tailles = lire_tailles(parametres().value("fenetre/separateur"))
        except Exception:
            tailles = None
        self._tailles_normales = tailles or tailles_initiales(1000)
        self.separateur.setSizes(self._tailles_normales)

    def _memoriser_disposition(self):
        memoriser_geometrie(self, "fenetre")
        tailles = self._tailles_normales if self.canvas.isHidden() else self.separateur.sizes()
        if lire_tailles(tailles):
            try:
                parametres().setValue("fenetre/separateur", ecrire_tailles(tailles))
            except Exception:
                pass

    def agrandir_resultat(self):
        """Le texte du résultat occupe toute la zone centrale (dotplot masqué)."""
        if not self.canvas.isHidden():
            self._tailles_normales = self.separateur.sizes()
            self.canvas.hide()
        self.zone.setCurrentIndex(1)

    def retablir_disposition(self):
        """Dotplot réaffiché, partage 60/40."""
        self.canvas.show()
        total = sum(self.separateur.sizes()) or self.separateur.height()
        self.separateur.setSizes(tailles_initiales(total))

    def _cadre_sequences(self):
        cadre = QGroupBox("Séquences")
        grille = QGridLayout(cadre)
        for ligne, cle in enumerate(("A", "B")):
            bouton = QPushButton(f"Charger FASTA {cle}…")
            bouton.clicked.connect(lambda _=False, c=cle: self.charger(c))
            self.labels[cle] = QLabel("(rien chargé)")
            self.labels[cle].setTextInteractionFlags(Qt.TextSelectableByMouse)
            grille.addWidget(bouton, ligne, 0)
            grille.addWidget(self.labels[cle], ligne, 1, 1, 4)

        self.accession = QLineEdit()
        self.accession.setPlaceholderText("accession NCBI (ex. NM_000546)")
        self.accession.returnPressed.connect(self.telecharger_menu)
        self.email = QLineEdit(parametres().value("email", ""))
        self.email.setPlaceholderText("e-mail (NCBI_EMAIL utilisé si vide)" if os.environ.get("NCBI_EMAIL")
                                      else "e-mail (requis par NCBI)")
        self.cible = QComboBox()
        self.cible.addItems(["A", "B"])
        self.btn_ncbi = QPushButton("Télécharger")
        self.btn_ncbi.clicked.connect(self.telecharger)
        grille.addWidget(QLabel("NCBI :"), 2, 0, Qt.AlignRight)
        grille.addWidget(self.accession, 2, 1)
        grille.addWidget(self.email, 2, 2)
        grille.addWidget(self.cible, 2, 3)
        grille.addWidget(self.btn_ncbi, 2, 4)
        grille.setColumnStretch(1, 1)
        grille.setColumnStretch(2, 1)
        return cadre

    def _cadre_dotplot(self):
        cadre = QGroupBox("Dotplot")
        forme = QFormLayout(cadre)
        self.spin = QSpinBox()
        self.spin.setRange(1, 200)
        self.spin.setValue(8)
        self.spin.setToolTip("longueur des mots comparés (k)")
        forme.addRow("Fenêtre :", self.spin)
        self.seuil = QSpinBox()
        self.seuil.setRange(1, self.spin.value())
        self.seuil.setValue(self.spin.value())
        self.seuil.setSuffix(f" sur {self.spin.value()}")
        self.seuil.setToolTip("nombre minimum de correspondances dans la fenêtre "
                              "(égal à la fenêtre : correspondance exacte).\n"
                              "Défauts : ADN 8 sur 8 ; protéines 6 sur 11.")
        forme.addRow("Stringence :", self.seuil)
        self._fenetre_dot = self.spin.value()
        self._nature_dot = "nucleotide"
        self.spin.valueChanged.connect(self._fenetre_changee)
        self.chk_rc = QCheckBox("B en complément inverse")
        forme.addRow(self.chk_rc)
        self.btn_dot = QPushButton("Dotplot")
        self.btn_dot.clicked.connect(self.tracer)
        forme.addRow(self.btn_dot)
        return cadre

    def _cadre_alignement(self):
        cadre = QGroupBox("Alignement (barème)")
        grille = QGridLayout(cadre)
        self.mode = QComboBox()
        self.mode.addItems(["global", "semi-global", "local"])
        grille.addWidget(QLabel("Mode :"), 0, 0)
        grille.addWidget(self.mode, 0, 1)
        self.params = {}
        for i, (cle, nom, defaut, mini, maxi) in enumerate((
                ("match", "Match", 1, 0, 20),
                ("mismatch", "Mismatch", -1, -20, 0),
                ("ouverture", "Gap (ouverture)", -2, -20, 0),
                ("extension", "Gap (extension)", -1, -20, 0))):
            spin = QDoubleSpinBox()
            spin.setDecimals(1)
            spin.setSingleStep(0.5)
            spin.setRange(mini, maxi)
            spin.setValue(defaut)
            self.params[cle] = spin
            ligne, colonne = 1 + i // 2, 2 * (i % 2)
            grille.addWidget(QLabel(nom + " :"), ligne, colonne)
            grille.addWidget(spin, ligne, colonne + 1)
        note = QLabel("barème ADN ; protéines : BLOSUM62, gap −10/−1")
        note.setObjectName("note")
        grille.addWidget(note, 3, 0, 1, 4)
        self.btn_align = QPushButton("Aligner")
        self.btn_align.clicked.connect(self.lancer_alignement)
        grille.addWidget(self.btn_align, 0, 3)
        grille.setColumnStretch(1, 1)
        grille.setColumnStretch(3, 1)
        return cadre

    def _fenetre_changee(self, fenetre):
        seuil = ajuster_seuil(self.seuil.value(), self._fenetre_dot, fenetre)
        self._fenetre_dot = fenetre
        self.seuil.setMaximum(fenetre)
        self.seuil.setValue(seuil)
        self.seuil.setSuffix(f" sur {fenetre}")

    def _stringence_selon_type(self):
        """Applique les défauts quand la nature des séquences change (ADN ↔ protéines),
        sans écraser un réglage fait pour la même nature."""
        actuelle = nature(self.types.values())
        if actuelle == self._nature_dot:
            return
        self._nature_dot = actuelle
        fenetre, seuil = stringence_par_defaut(self.types.values())
        self.spin.setValue(fenetre)
        self.seuil.setValue(seuil)

    def _creer_menus(self):
        """Barre de menu : Fichier, Exporter, Analyses, Affichage, Aide. self.actions[nom] → QAction."""
        self.actions = {}

        def ajouter(menu, nom, texte, slot, raccourci=None):
            action = menu.addAction(texte)
            action.triggered.connect(lambda _=False: slot())
            if raccourci:
                action.setShortcut(QKeySequence(raccourci))
            self.actions[nom] = action
            return action

        barre = self.menuBar()
        fichier = barre.addMenu("&Fichier")
        ajouter(fichier, "charger_a", "Charger la séquence &A…", lambda: self.charger("A"), "Ctrl+O")
        ajouter(fichier, "charger_b", "Charger la séquence &B…", lambda: self.charger("B"),
                "Ctrl+Shift+O")
        ajouter(fichier, "ncbi", "&Télécharger depuis NCBI", self.telecharger_menu)
        fichier.addSeparator()
        ajouter(fichier, "ouvrir_session", "Ouvrir une &session…", self.ouvrir_session)
        ajouter(fichier, "enregistrer_session", "&Enregistrer la session…",
                self.enregistrer_session, QKeySequence.Save)
        fichier.addSeparator()
        ajouter(fichier, "quitter", "&Quitter", self.close, QKeySequence.Quit)

        export = barre.addMenu("&Exporter")
        ajouter(export, "export_dotplot", "&Dotplot (PNG/SVG)…", self.exporter_dotplot)
        ajouter(export, "export_texte", "Alignement (&texte)…", self.exporter_texte)
        ajouter(export, "export_fasta", "Alignement (&FASTA)…", self.exporter_fasta)
        ajouter(export, "export_csv", "Alignement (&CSV)…", self.exporter_alignement_csv)
        export.addSeparator()
        ajouter(export, "export_rapport", "&Rapport HTML…", self.exporter_rapport)

        analyses = barre.addMenu("&Analyses")
        for i, groupe in enumerate(GROUPES_ANALYSES):
            if i:
                analyses.addSeparator()
            for cle, texte, _, _ in groupe:
                ajouter(analyses, cle, texte, lambda c=cle: self.ouvrir_analyse(c))

        affichage = barre.addMenu("Affic&hage")
        ajouter(affichage, "agrandir", "&Agrandir le résultat", self.agrandir_resultat,
                "Ctrl+Shift+R")
        ajouter(affichage, "retablir", "&Rétablir la disposition", self.retablir_disposition,
                "Ctrl+0")
        affichage.addSeparator()
        themes = affichage.addMenu("&Thème")
        groupe = QActionGroup(self)
        for cle, texte in CHOIX.items():
            action = themes.addAction(texte)
            action.setCheckable(True)
            action.setChecked(cle == self.choix_theme)
            action.triggered.connect(lambda _=False, c=cle: self.changer_theme(c))
            groupe.addAction(action)
            self.actions[f"theme_{cle}"] = action

        aide = barre.addMenu("Aid&e")
        ajouter(aide, "signaler", "&Signaler un problème…", self.signaler_probleme)
        ajouter(aide, "apropos", f"À &propos d'{NOM}…", self.ouvrir_apropos)

    def ouvrir_analyse(self, cle):
        """Ouvre (ou ramène devant) le dialogue de l'entrée `cle`, sur le bon onglet."""
        nom, onglet = cible_analyse(cle)
        dialogue = getattr(self, f"ouvrir_{nom}")()
        if onglet is not None:
            montrer_onglet(dialogue.onglets, onglet)
        return dialogue

    def changer_theme(self, choix):
        self.choix_theme = choix
        parametres().setValue("theme", choix)
        appliquer_theme(QApplication.instance(), choix)

    def _schema_systeme(self, _schema):
        if self.choix_theme == "systeme":   # suit le passage clair/sombre du système
            appliquer_theme(QApplication.instance(), "systeme")

    def telecharger_menu(self):
        """Fichier > Télécharger : lance le téléchargement si une accession est saisie,
        sinon place le curseur dans le champ accession."""
        if self.accession.text().strip():
            self.telecharger()
        else:
            self.accession.setFocus()
            self.statusBar().showMessage("Saisis une accession NCBI puis relance Télécharger.", 5000)

    def charger(self, cle):
        reglages = parametres()
        chemin, _ = QFileDialog.getOpenFileName(
            self, "Ouvrir un FASTA", reglages.value("dossier", ""),
            "Tous (*);;Séquences (*.fasta *.fa *.fna *.faa *.gb *.gbk *.embl)")
        if chemin:
            reglages.setValue("dossier", str(Path(chemin).parent))
        if not chemin:
            return
        self.charger_chemin(cle, chemin)

    def charger_chemin(self, cle, chemin):
        try:
            entrees = lire_sequences(chemin)
            if not entrees:
                raise ValueError("aucune séquence trouvée")
        except Exception as e:
            QMessageBox.warning(self, "Erreur", f"Lecture impossible : {e}")
            return
        # première séquence du fichier
        self.definir_sequence(cle, entrees[0],
                              f" (+{len(entrees) - 1} ignorées)" if len(entrees) > 1 else "")

    def definir_sequence(self, cle, entree, suite=""):
        """Place (identifiant, séquence), ou None pour vider, dans A ou B."""
        self.seqs[cle] = entree
        if entree is None:
            self.types[cle] = None
            self.labels[cle].setText("(rien chargé)")
        else:
            ident, seq = entree
            self.types[cle] = type_sequence(seq)
            unite = "pb" if self.types[cle] == "nucleotide" else "aa"
            self.labels[cle].setText(f"{ident} — {len(seq)} {unite}{suite}")
        self._stringence_selon_type()
        self.maj_etat()

    # ---------- glisser-déposer ----------
    @staticmethod
    def _fichiers_deposes(event):
        return [u.toLocalFile() for u in event.mimeData().urls()
                if u.isLocalFile() and Path(u.toLocalFile()).is_file()]

    def dragEnterEvent(self, event):
        if self._fichiers_deposes(event):
            event.acceptProposedAction()

    def dropEvent(self, event):
        chemins = self._fichiers_deposes(event)
        event.acceptProposedAction()
        # après le retour de l'événement : une boîte de dialogue ouverte ici figerait la
        # fenêtre d'où vient le fichier (l'explorateur) tant qu'elle n'est pas fermée
        QTimer.singleShot(0, lambda: self.deposer(chemins))

    def deposer(self, chemins):
        if self._occupe:
            message(self, "Dépôt", "Un calcul est en cours : attends qu'il se termine.")
            return
        action, valeur = repartir(chemins, bool(self.seqs["A"]), bool(self.seqs["B"]))
        if action == "refuser":
            message(self, "Dépôt", valeur)
        elif action == "session":
            self.charger_session(valeur)
        elif action == "charger":
            for cle, chemin in valeur.items():
                self.charger_chemin(cle, chemin)
        else:
            boite = QMessageBox(QMessageBox.Question, "Dépôt", "A et B sont déjà chargées. "
                                f"Que remplacer par « {Path(valeur).name} » ?",
                                QMessageBox.Cancel, self)
            boutons = {boite.addButton(f"Séquence {c}", QMessageBox.AcceptRole): c for c in "AB"}
            boite.exec()
            cle = boutons.get(boite.clickedButton())
            if cle:
                self.charger_chemin(cle, valeur)

    def statut(self, texte):
        self.statusBar().showMessage(texte)
        if self.presence is not None:
            self.presence.maj(texte)

    def occupe(self, oui):
        self._occupe = oui
        self.maj_etat()

    def maj_etat(self):
        """Active seulement ce qui a un sens : calculs si A et B sont chargées et que rien
        ne tourne, téléchargement si une accession est saisie, exports s'il y a un résultat."""
        libre = not self._occupe
        pret = libre and all(self.seqs.values())
        self.btn_dot.setEnabled(pret)
        self.btn_align.setEnabled(pret)
        self.btn_ncbi.setEnabled(libre and bool(self.accession.text().strip()))
        self.actions["ncbi"].setEnabled(libre)
        self.actions["export_dotplot"].setEnabled(bool(self.figure.axes))
        alignement = bool(getattr(self, "dernier", None))
        self.actions["agrandir"].setEnabled(self.zone.currentIndex() == 1)
        self.actions["export_texte"].setEnabled(alignement)
        self.actions["export_fasta"].setEnabled(alignement)
        self.actions["export_csv"].setEnabled(bool(self.analyse))
        self.actions["export_rapport"].setEnabled(
            bool(self.analyse or self.contexte_dot or self._resultat_multiple()))
        self._maj_barre_etat()

    def _maj_barre_etat(self):
        parties = []
        for cle, entree in self.seqs.items():
            if entree:
                ident, seq = entree
                unite = "pb" if self.types[cle] == "nucleotide" else "aa"
                parties.append(f"{cle} : {ident} ({len(seq)} {unite})")
            else:
                parties.append(f"{cle} : —")
        self.etat_seqs.setText("  ·  ".join(parties))
        types = {self.types[cle] for cle, e in self.seqs.items() if e}
        nature = "protéines" if "proteine" in types else "ADN" if types else ""
        self.etat_mode.setText(f"Mode : {self.mode.currentText()}" + (f" ({nature})" if nature else ""))

    def lancer(self, message, fonction, apres, *args):
        if self.tache is not None and self.tache.isRunning():
            return
        self.occupe(True)
        self.statut(message)
        self._apres = apres
        self.tache = Travailleur(fonction, *args)
        self.tache.termine.connect(self._fin)
        self.tache.echec.connect(self._echec)
        self.tache.start()

    def _fin(self, resultat):
        self.tache.wait()
        self.occupe(False)
        self.statut("Analyse de séquences")
        self._apres(resultat)

    def _echec(self, message):
        self.tache.wait()
        self.occupe(False)
        self.statut("Analyse de séquences")
        QMessageBox.warning(self, "Erreur", message)

    FENETRES_OUTILS = ("_blast", "_outils", "_trio", "_cours", "_demo", "_apropos")

    def closeEvent(self, event):
        """Fermer la fenêtre principale ferme toutes les fenêtres d'outils (qui n'ont pas
        de parent Qt). Une requête BLAST en cours : l'annuler et quitter, ou ne pas quitter."""
        blast = getattr(self, "_blast", None)
        if blast is not None and blast.occupe():
            if blast.demander_fermeture(en_quittant=True) != "annuler":
                event.ignore()
                return
            blast.annuler()
        if self.tache is not None and self.tache.isRunning():
            self.tache.wait(10000)
        for nom in self.FENETRES_OUTILS:
            fenetre_outil = getattr(self, nom, None)
            if fenetre_outil is None:
                continue
            if fenetre_outil.isVisible():
                fenetre_outil.close()           # mémorise sa taille et sa position
            if hasattr(fenetre_outil, "attendre"):     # aucun QThread détruit en cours
                fenetre_outil.attendre()
        self._memoriser_disposition()
        event.accept()

    def tracer(self):
        (id_a, a), (id_b, b) = self.seqs["A"], self.seqs["B"]
        if len(a) * len(b) > CELLULES_DOTPLOT:
            QMessageBox.warning(self, "Trop grand",
                                "Séquences trop longues pour un dotplot complet.")
            return
        contexte = {"id_a": id_a, "seq_a": a.upper(), "id_b": id_b, "seq_b": b.upper()}
        if self.chk_rc.isChecked():
            if type_sequence(b) != "nucleotide":
                QMessageBox.information(self, "Dotplot",
                                        "Le complément inverse ne s'applique qu'à l'ADN.")
                return
            b = complement_inverse(b)
            id_b = f"{id_b} (compl. inverse)"
        self.noms_dot = (id_a, id_b)
        self.k_dot = (self.seuil.value(), self.spin.value())
        contexte["legende"] = "{} contre {}, stringence {} sur {}".format(id_a, id_b, *self.k_dot)
        self._contexte_calcul = contexte        # devient contexte_dot une fois affiché
        self.lancer(f"Dotplot de {id_a} vs {id_b}", dotplot,
                    self._afficher_dotplot, a, b, self.spin.value(), self.seuil.value())

    def _afficher_dotplot(self, matrice):
        if self.canvas.isHidden():          # résultat agrandi : on réaffiche le dotplot
            self.canvas.show()
            self.separateur.setSizes(self._tailles_normales)
        self.contexte_dot = self._contexte_calcul
        self.figure.clear()
        tracer_dotplot(matrice, self.figure.add_subplot(111), *self.noms_dot)
        self.canvas.draw()
        self.etat_resultat.setText("Dernier : dotplot {}/{} ({} vs {})".format(*self.k_dot, *self.noms_dot))
        self.zone.setCurrentIndex(1)
        self.maj_etat()

    def lancer_alignement(self):
        (id_a, a), (id_b, b) = self.seqs["A"], self.seqs["B"]
        if not taille_acceptee(self, len(a), len(b)):
            return
        mode = self.mode.currentText()
        self.mode_calcule = mode
        self.ids_align = (id_a, id_b)
        p = {k: v.value() for k, v in self.params.items()}
        if "proteine" in (type_sequence(a), type_sequence(b)):
            args = (mode, 1, -1, -10, -1, "BLOSUM62")
            self.info_bareme = "protéines : BLOSUM62, gap -10/-1"
        else:
            args = (mode, p["match"], p["mismatch"], p["ouverture"], p["extension"], None)
            self.info_bareme = (f"ADN : match {p['match']}, mismatch {p['mismatch']}, "
                                f"gap {p['ouverture']}/{p['extension']}")
        self._contexte_calcul = {"id_a": id_a, "seq_a": a.upper(), "id_b": id_b,
                                 "seq_b": b.upper(), "mode": mode, "bareme": self.info_bareme}
        self.lancer(f"Alignement {mode} de {id_a} vs {id_b}", executer,
                    self._afficher_alignement, len(a) * len(b), aligner_complet,
                    a.upper(), b.upper(), *args)

    def _afficher_alignement(self, resultat):
        score, la, lb, (da, fa), (db, fb) = resultat
        self.dernier = (self.ids_align, la, lb)
        self.analyse = dict(self._contexte_calcul, score=score, ligne_a=la, ligne_b=lb,
                            pos_a=(da, fa), pos_b=(db, fb))
        milieu = "".join("|" if x == y else " " for x, y in zip(la, lb))
        ident = milieu.count("|")
        texte = [f"Mode : {self.mode_calcule} | score : {score} | identité : {ident}/{len(la)}",
                 self.info_bareme]
        if self.mode_calcule == "local" and la:
            texte.append(f"Région alignée : A {da + 1}–{fa} | B {db + 1}–{fb}")
        texte.append("")
        for i in range(0, len(la), 60):
            texte += [la[i:i + 60], milieu[i:i + 60], lb[i:i + 60], ""]
        self.sortie.setHtml(colorer_alignement(texte))
        pourcent = f"{100 * ident / len(la):.0f} %" if la else "—"
        self.etat_resultat.setText(f"Dernier : alignement {self.mode_calcule}, "
                                   f"score {score:g}, identité {pourcent}")
        self.zone.setCurrentIndex(1)
        self.maj_etat()

    def email_ncbi(self, parent=None):
        """E-mail pour NCBI : le champ de la fenêtre, sinon la variable NCBI_EMAIL ;
        chaîne vide (et message) si aucun des deux n'est renseigné."""
        email = self.email.text().strip() or os.environ.get("NCBI_EMAIL", "").strip()
        if not email and parent is not None:
            message(parent, "NCBI", "Saisis ton e-mail dans la fenêtre principale "
                                    "(ou définis la variable NCBI_EMAIL).")
        return email

    def telecharger(self):
        email = self.email.text().strip()
        parametres().setValue("email", email)
        accession = self.accession.text().strip()
        self.cible_tel = self.cible.currentText()
        self.lancer(f"Téléchargement de {accession}", telecharger_fasta,
                    self._fichier_telecharge, accession, email)

    def _fichier_telecharge(self, chemin):
        self.charger_chemin(self.cible_tel, str(chemin))
