import os
import threading
from pathlib import Path

from PySide6.QtCore import QEvent, Qt, QTimer, Signal
from PySide6.QtGui import QActionGroup, QIcon, QKeySequence
from PySide6.QtWidgets import (QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QGridLayout,
                               QFormLayout, QGroupBox, QPushButton, QLabel, QFileDialog,
                               QMessageBox, QSizePolicy, QSpinBox, QComboBox, QLineEdit, QDoubleSpinBox,
                               QTextEdit, QCheckBox, QStackedWidget, QApplication, QSplitter)

from core.dotplot import calculer
from core.alignement import aligner_complet, type_sequence
from core.chemins import icone_application
from core.limites import CELLULES_DOTPLOT, CELLULES_REFUS, refus_dotplot
from core.processus import executer
from core.liste import ROLES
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
from gui.dotplot import PanneauDotplot, ResultatDotplot
from gui.extraction import raccourcir_roles, refuser_taille
from gui.menus import GROUPES as GROUPES_ANALYSES, cible as cible_analyse
from gui.perimes import AvertissementPerime
from gui.theme import CHOIX, appliquer_theme, police_mono
from gui.liste import FILTRE, VERS_LISTE, ListeMixin, court
from gui.stringence import ajuster_seuil, nature, stringence_par_defaut

ACCUEIL = ("Choisis une séquence A et une séquence B, puis lance un dotplot ou un alignement.\n\n"
           "Dépose ici tes fichiers FASTA, ou passe par Fichier > Charger (Ctrl+O / Ctrl+Shift+O)\n"
           "ou un téléchargement NCBI : tout arrive dans la liste de gauche.\n"
           "Le menu Analyses ouvre les autres outils (BLAST, NCBI, phylogénie…).")


HAUTEUR_COTE_A_COTE = 300       # au-dessous, dotplot et alignement côte à côte plutôt que l'un sur l'autre
FENETRE_BASSE = 640             # au-dessous (portable), les réglages se resserrent quand un résultat est affiché
MARGES_CADRE = 9, 0, 9, 0       # la feuille de style en ajoute : la hauteur va aux résultats
LARGEUR_ALIGNEMENT = 520        # 60 caractères : côte à côte aussi quand un dotplot carré laisse cette place


class Fenetre(AProposMixin, CoursMixin, BlastMixin, DemoMixin, TrioMixin, OutilsMixin, ExportMixin,
              SessionMixin, ListeMixin, QMainWindow):
    roles_changes = Signal()        # A, B ou C a changé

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
        self._creer_liste()         # self.liste, self.seqs (voir gui/liste.py)
        self.labels = {}
        self.analyse = None         # dernier alignement affiché (voir core.rapport)
        self.contexte_dot = None    # séquences et réglages du dotplot affiché
        self.dernier = None
        self.agrandi = None         # "dotplot" ou "alignement" s'il occupe toute la fenêtre
        self._annuler_dot = None    # Event du dotplot en cours de calcul
        self._serre = False
        self._rangee_charger, self._espaces, self._marges = [], [], []

        centre = QWidget()
        layout = QVBoxLayout(centre)
        layout.setContentsMargins(0, 0, 0, 0)
        # la liste des séquences à gauche, tout le reste à droite
        self.partage = QSplitter(Qt.Horizontal)
        self.partage.setChildrenCollapsible(False)
        self.partage.setHandleWidth(8)
        self.partage.addWidget(self.panneau)
        self.partage.addWidget(centre)
        self.partage.setStretchFactor(1, 1)
        racine = QWidget()
        self.setCentralWidget(racine)
        rangee = QHBoxLayout(racine)
        rangee.addWidget(self.b_deplier, 0, Qt.AlignTop)
        rangee.addWidget(self.partage, 1)

        self.commandes = QWidget()          # masquées quand un résultat est agrandi
        haut = QVBoxLayout(self.commandes)
        haut.setContentsMargins(0, 0, 0, 0)
        self.cadre_sequences = self._cadre_sequences()
        haut.addWidget(self.cadre_sequences)
        layout.addWidget(self.commandes)
        reglages = QHBoxLayout()
        reglages.addWidget(self._cadre_dotplot())
        reglages.addWidget(self._cadre_alignement(), 1)
        haut.addLayout(reglages)

        self._espaces = [(cadre, cadre.layout().verticalSpacing()) for cadre in self.commandes.findChildren(QGroupBox)]
        for cadre, _ in self._espaces:
            cadre.setAccessibleName(cadre.title())
        self._marges = [(d, d.getContentsMargins(), d.spacing()) for d in (rangee, layout, haut)]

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
        self.separateur.setChildrenCollapsible(False)
        self.separateur.setHandleWidth(8)
        self.dot = PanneauDotplot(self)
        self.figure, self.canvas = self.dot.figure, self.dot.canvas
        self.dot.agrandir_demande.connect(self._agrandir_dotplot)
        self.canvas.sortir.connect(self._quitter_agrandi)
        self.separateur.addWidget(self.dot)

        self.sortie = QTextEdit()
        self.sortie.setReadOnly(True)
        self.sortie.setFont(police_mono())
        self.sortie.setLineWrapMode(QTextEdit.NoWrap)      # défilement horizontal
        self.sortie.setMinimumHeight(self.sortie.fontMetrics().lineSpacing() * 5 + 16)
        self.separateur.addWidget(self.sortie)
        self.separateur.setStretchFactor(0, 3)
        self.separateur.setStretchFactor(1, 2)
        self.perime = AvertissementPerime()
        resultats = QWidget()
        pile = QVBoxLayout(resultats)
        pile.setContentsMargins(0, 0, 0, 0)
        pile.addWidget(self.perime)
        pile.addWidget(self.separateur, 1)
        self.zone.addWidget(resultats)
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
            place = self.screen().availableGeometry()
            self.resize(min(1180, place.width() - 20), min(820, place.height() - 50))
        try:
            tailles = lire_tailles(parametres().value("fenetre/partage_resultats"))
        except Exception:
            tailles = None
        self._tailles_normales = tailles or tailles_initiales(1000)
        self.separateur.setSizes(self._tailles_normales)
        self._restaurer_liste()
        self.zone.installEventFilter(self)

    def _orienter_resultats(self):
        """Écran bas (portable) ou fenêtre large : dotplot à gauche de l'alignement, il y est plus grand."""
        largeur, hauteur = self.zone.width(), self.zone.height()
        cote = hauteur < HAUTEUR_COTE_A_COTE or largeur >= hauteur + LARGEUR_ALIGNEMENT
        sens = Qt.Horizontal if cote else Qt.Vertical
        if sens == self.separateur.orientation():
            return
        if self._partage_vertical():
            self._tailles_normales = self.separateur.sizes()
        self.separateur.setOrientation(sens)
        self._partager()

    def _resserrer_reglages(self):
        """Fenêtre basse avec un résultat : réglages plus serrés, et sans la rangée « Charger FASTA », qui double le menu
        Fichier et la liste. Le dotplot garde ainsi de la place, même avec une police haute."""
        serre = self.height() < FENETRE_BASSE and (self.contexte_dot is not None or self.dernier is not None)
        if serre == self._serre:
            return
        self._serre = serre
        for w in self._rangee_charger:
            w.setVisible(not serre)
        for disposition, marges, espace in self._marges:
            disposition.setContentsMargins(*((m and 4 for m in marges) if serre else marges))
            disposition.setSpacing(3 if serre else espace)
        for cadre, espace in self._espaces:
            cadre.layout().setVerticalSpacing(2 if serre else espace)
            # marges : voir gui/theme.py. Le cadre des séquences, réduit à la rangée « NCBI : », se passe de titre.
            sans_titre = serre and cadre is self.cadre_sequences
            cadre.setTitle("" if sans_titre else cadre.accessibleName())
            cadre.setProperty("serre", ("sans titre" if sans_titre else "titre") if serre else "")
            cadre.style().unpolish(cadre)
            cadre.style().polish(cadre)
            QApplication.sendEvent(cadre, QEvent(QEvent.StyleChange))       # sinon l'ancienne marge reste

    def resizeEvent(self, evenement):
        super().resizeEvent(evenement)
        self._resserrer_reglages()

    def _partage_vertical(self):
        """Dotplot au-dessus de l'alignement, tous deux visibles ?"""
        return self.separateur.orientation() == Qt.Vertical and not self.dot.isHidden() and not self.sortie.isHidden()

    def _partager(self):
        if self.separateur.orientation() == Qt.Vertical:
            self.separateur.setSizes(self._tailles_normales)
            return
        largeur = max(self.zone.width(), 1)
        dot = min(max(340, min(self.zone.height() + 40, largeur - LARGEUR_ALIGNEMENT)), largeur - 100)
        self.separateur.setSizes([dot, largeur - dot])

    def _montrer_resultats(self):
        """Un résultat seul prend toute la place ; à deux, ils se la partagent."""
        dotplot, alignement = self.contexte_dot is not None, self.dernier is not None
        if not {"dotplot": dotplot, "alignement": alignement}.get(self.agrandi, True):
            self.agrandi = None
        avant = self.dot.isHidden() or self.sortie.isHidden()
        if self._partage_vertical() and self.zone.currentIndex() == 1:
            self._tailles_normales = self.separateur.sizes()
        self.commandes.setVisible(self.agrandi is None)
        self._resserrer_reglages()
        self.dot.setVisible(self.agrandi != "alignement" and dotplot)
        self.sortie.setVisible(self.agrandi != "dotplot" and (alignement or not dotplot))
        self.dot.b_agrandir.setText("Réduire" if self.agrandi else "Agrandir")
        self.zone.setCurrentIndex(1 if dotplot or alignement else 0)
        if avant and not self.dot.isHidden() and not self.sortie.isHidden():
            self._partager()

    def eventFilter(self, objet, evenement):
        if objet is self.zone and evenement.type() == QEvent.Resize:
            self._orienter_resultats()
        return super().eventFilter(objet, evenement)

    def _memoriser_disposition(self):
        memoriser_geometrie(self, "fenetre")
        self._memoriser_liste()
        tailles = self.separateur.sizes() if self._partage_vertical() else self._tailles_normales
        if lire_tailles(tailles):
            try:
                parametres().setValue("fenetre/partage_resultats", ecrire_tailles(tailles))
            except Exception:
                pass

    def agrandir_resultat(self):
        """Le dotplot occupe toute la fenêtre (réglages et alignement masqués) ; une seconde fois : l'alignement."""
        choix = [nom for nom, la in (("dotplot", self.contexte_dot), ("alignement", self.dernier)) if la]
        if not choix:
            return
        self.agrandi = choix[(choix.index(self.agrandi) + 1) % len(choix)] if self.agrandi in choix else choix[0]
        self._montrer_resultats()
        if self.agrandi == "dotplot":
            self.canvas.setFocus()
        self.statusBar().showMessage("Ctrl+0 : rétablir la disposition." + (
            f" Ctrl+Maj+R : agrandir {'l’alignement' if self.agrandi == 'dotplot' else 'le dotplot'}."
            if len(choix) > 1 else ""), 8000)

    def _agrandir_dotplot(self):
        """Bouton du dotplot : agrandir, puis revenir."""
        if self.agrandi:
            self._quitter_agrandi()
        else:
            self.agrandir_resultat()

    def _quitter_agrandi(self):
        if self.agrandi:
            self.agrandi = None
            self._montrer_resultats()

    def retablir_disposition(self):
        """Réglages, dotplot et alignement réaffichés, avec leur partage d'origine."""
        self.agrandi = None
        self._montrer_resultats()
        self._tailles_normales = tailles_initiales(1000)
        self._partager()

    def _cadre_sequences(self):
        cadre = QGroupBox("Séquences")
        grille = QGridLayout(cadre)
        grille.setContentsMargins(*MARGES_CADRE)
        # deux rangées seulement : la fenêtre doit tenir sur un écran de portable
        for rang, cle in enumerate(("A", "B")):
            bouton = QPushButton(f"Charger FASTA {cle}…")
            bouton.clicked.connect(lambda _=False, c=cle: self.charger(c))
            self.labels[cle] = QLabel("(rien chargé)")
            self.labels[cle].setTextInteractionFlags(Qt.TextSelectableByMouse)
            self.labels[cle].setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
            grille.addWidget(bouton, 0, 3 * rang)
            grille.addWidget(self.labels[cle], 0, 3 * rang + 1, 1, 2)
            self._rangee_charger += [bouton, self.labels[cle]]

        self.accession = QLineEdit()
        self.accession.setPlaceholderText("accession NCBI (ex. NM_000546)")
        self.accession.returnPressed.connect(self.telecharger_menu)
        self.email = QLineEdit(parametres().value("email", ""))
        self.email.setPlaceholderText("e-mail (NCBI_EMAIL utilisé si vide)" if os.environ.get("NCBI_EMAIL")
                                      else "e-mail (requis par NCBI)")
        self.cible = QComboBox()
        self.cible.addItems([*ROLES, VERS_LISTE])
        self.btn_ncbi = QPushButton("Télécharger")
        self.btn_ncbi.clicked.connect(self.telecharger)
        ncbi = QHBoxLayout()
        ncbi.addWidget(QLabel("NCBI :"))
        ncbi.addWidget(self.accession, 1)
        ncbi.addWidget(self.email, 1)
        ncbi.addWidget(self.cible)
        ncbi.addWidget(self.btn_ncbi)
        grille.addLayout(ncbi, 1, 0, 1, 6)
        grille.setColumnStretch(1, 1)
        grille.setColumnStretch(4, 1)
        return cadre

    def _cadre_dotplot(self):
        cadre = QGroupBox("Dotplot")
        forme = QFormLayout(cadre)
        forme.setContentsMargins(*MARGES_CADRE)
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
        self.btn_dot = QPushButton("Dotplot")
        self.btn_dot.clicked.connect(lambda: self.annuler_dotplot() if self._annuler_dot else self.tracer())
        bas = QHBoxLayout()
        bas.addWidget(self.chk_rc)
        bas.addWidget(self.btn_dot, 1)
        forme.addRow(bas)
        return cadre

    def _cadre_alignement(self):
        cadre = QGroupBox("Alignement (barème ADN ; protéines : BLOSUM62, gap −10/−1)")
        grille = QGridLayout(cadre)
        grille.setContentsMargins(*MARGES_CADRE)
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
        types = [e and e.type for e in (self.liste.roles["A"], self.liste.roles["B"])]
        actuelle = nature(types)
        if actuelle == self._nature_dot:
            return
        self._nature_dot = actuelle
        fenetre, seuil = stringence_par_defaut(types)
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
        ajouter(fichier, "ajouter", "Ajouter des séquences à la &liste…", self.ajouter_fichiers, "Ctrl+L")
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
        action = ajouter(affichage, "liste", "&Liste des séquences",
                         lambda: self.replier_liste(not self.panneau.isHidden()), "F9")
        action.setCheckable(True)
        ajouter(affichage, "chercher", "Re&chercher dans la liste", self.chercher_dans_liste, QKeySequence.Find)
        affichage.addSeparator()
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
        ajouter(aide, "exemples", "&Exemples…", self.ouvrir_demo)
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
        chemin, _ = QFileDialog.getOpenFileName(self, f"Ouvrir la séquence {cle}", reglages.value("dossier", ""),
                                                FILTRE)
        if chemin:
            reglages.setValue("dossier", str(Path(chemin).parent))
            self.charger_chemin(cle, chemin)

    def charger_chemin(self, cle, chemin, origine=None):
        """Lit un fichier en arrière-plan. cle : A, B ou C si le fichier contient une seule séquence,
        None pour l'ajouter seulement à la liste."""
        self.importer([chemin], {0: cle} if cle else None, origine)

    def _afficher_roles(self):
        """Noms affichés pour A et B, après tout changement de rôle."""
        for cle, label in self.labels.items():
            entree = self.liste.roles[cle]
            label.setText(f"{court(entree.nom, 30)} — {entree.longueur}" if entree else "(rien chargé)")
            label.setToolTip(entree.description if entree else "")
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
            self.ouvrir_fichier_session(valeur)
        elif action == "charger":
            self.importer(list(valeur.values()), dict(enumerate(valeur)))
        else:
            self.importer(valeur)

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
        attendues = self.imports.roles_attendus()       # A ou B en cours de lecture
        pret = libre and all(self.liste.roles[c] for c in "AB") and not attendues & {"A", "B"}
        self.btn_dot.setEnabled(pret or self.btn_dot.text() == "Annuler")
        self.btn_align.setEnabled(pret)
        self.btn_ncbi.setEnabled(libre and bool(self.accession.text().strip()))
        self.actions["ncbi"].setEnabled(libre)
        self.actions["export_dotplot"].setEnabled(self.contexte_dot is not None)
        alignement = bool(self.dernier)
        self.actions["agrandir"].setEnabled(self.zone.currentIndex() == 1)
        self.actions["export_texte"].setEnabled(alignement)
        self.actions["export_fasta"].setEnabled(alignement)
        self.actions["export_csv"].setEnabled(bool(self.analyse))
        self.actions["export_rapport"].setEnabled(
            bool(self.analyse or self.contexte_dot or self._resultat_multiple()))
        self._maj_barre_etat()
        self._maj_perime()

    def _cles(self):
        return tuple(e.cle if e else None for e in (self.liste.roles["A"], self.liste.roles["B"]))

    def _maj_perime(self):
        """Dotplot ou alignement calculé avant que A ou B change : le dire, sans l'effacer."""
        anciens = {}            # séquences comparées → résultats qui portent sur elles
        for nom, contexte in (("le dotplot", self.contexte_dot), ("l'alignement", self.analyse)):
            if contexte and contexte["cles"] != self._cles():
                anciens.setdefault(contexte["cles"], []).append(nom)
        phrases = ["{} {} sur A : {} et B : {}".format(
            " et ".join(noms), "portent" if len(noms) > 1 else "porte", *(court(nom, 30) for nom, _ in cles))
            for cles, noms in anciens.items()]
        self.perime.montrer(f"Résultats anciens : {' ; '.join(phrases)}. A ou B a changé depuis : relance le calcul."
                            if phrases else "")

    def _maj_barre_etat(self):
        roles = self.liste.roles
        self.etat_seqs.setText("  ·  ".join(
            f"{cle} : {court(e.nom, 18)} ({e.longueur})" if e else f"{cle} : —"
            for cle, e in roles.items() if e or cle != "C"))
        types = {roles[cle].type for cle in "AB" if roles[cle]}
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

    def _dotplot_fini(self):
        self._annuler_dot = None
        self.btn_dot.setText("Dotplot")

    def _fin(self, resultat):
        self.tache.wait()
        self._dotplot_fini()
        self.occupe(False)
        self.statut("Analyse de séquences")
        self._apres(resultat)

    def _echec(self, message):
        self.tache.wait()
        self._dotplot_fini()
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
        self.annuler_dotplot()
        if self.tache is not None and self.tache.isRunning():
            self.tache.wait(10000)
        self.imports.attendre()
        if getattr(self, "_extraction", None) is not None:
            self._extraction.close()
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

    def extraire_region(self, consigne="", maximum=CELLULES_REFUS):
        """Après un refus : A et B, positions à saisir ; chaque morceau prendra la place de sa séquence."""
        raccourcir_roles(self, {r: self.seqs[r] for r in "AB"}, maximum, consigne=consigne)

    def tracer(self):
        if self.tache is not None and self.tache.isRunning():       # sinon « Annuler » viserait un autre calcul
            return
        (id_a, a), (id_b, b) = self.seqs["A"], self.seqs["B"]
        if len(a) * len(b) > CELLULES_DOTPLOT:
            texte = refus_dotplot(len(a), len(b))
            refuser_taille(self, texte, lambda: self.extraire_region(texte.split("\n")[0], CELLULES_DOTPLOT))
            return
        inverse = self.chk_rc.isChecked()
        if inverse and type_sequence(b) != "nucleotide":
            QMessageBox.information(self, "Dotplot", "Le complément inverse ne s'applique qu'à l'ADN.")
            return
        fenetre, seuil, annuler = self.spin.value(), self.seuil.value(), threading.Event()
        nom_b = f"{id_b} (compl. inverse)" if inverse else id_b
        contexte = {"id_a": id_a, "seq_a": a.upper(), "id_b": id_b, "seq_b": b.upper(), "cles": self._cles(),
                    "legende": f"{id_a} contre {nom_b}, stringence {seuil} sur {fenetre}",
                    "resume": f"Dernier : dotplot {seuil}/{fenetre} ({id_a} vs {nom_b})"}

        def calcul():
            points = calculer(a, complement_inverse(b) if inverse else b, fenetre, seuil, annuler.is_set)
            return points and ResultatDotplot(points, (id_a, a), (id_b, b), inverse)

        def apres(resultat):
            if resultat is None:
                self.statusBar().showMessage("Dotplot annulé.", 5000)
            else:
                self._afficher_dotplot(resultat, contexte)
        self._annuler_dot = annuler
        self.lancer(f"Dotplot de {id_a} vs {nom_b}", calcul, apres)
        QTimer.singleShot(300, lambda: self._proposer_annulation(annuler))      # un calcul bref ne fait rien clignoter

    def _proposer_annulation(self, annuler):
        if self._annuler_dot is annuler:
            self.btn_dot.setText("Annuler")
            self.maj_etat()

    def annuler_dotplot(self):
        if self._annuler_dot is not None:
            self._annuler_dot.set()

    def _afficher_dotplot(self, resultat, contexte):
        self.contexte_dot = contexte
        if self.agrandi == "alignement":
            self.agrandi = None
        self._montrer_resultats()
        self.dot.afficher(resultat)
        self.etat_resultat.setText(contexte["resume"])
        self.maj_etat()

    def lancer_alignement(self):
        (id_a, a), (id_b, b) = self.seqs["A"], self.seqs["B"]
        if not taille_acceptee(self, len(a), len(b), self.extraire_region):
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
                                 "seq_b": b.upper(), "mode": mode, "bareme": self.info_bareme,
                                 "cles": self._cles()}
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
                 "A : {} | B : {}".format(*self.ids_align),        # en entier : ce texte s'exporte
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
        if self.agrandi == "dotplot":
            self.agrandi = None
        self._montrer_resultats()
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
        cible = self.cible.currentText()
        self.cible_tel = (cible if cible in ROLES else None, f"NCBI {accession}")
        self.lancer(f"Téléchargement de {accession}", telecharger_fasta,
                    self._fichier_telecharge, accession, email)

    def _fichier_telecharge(self, chemin):
        role, origine = self.cible_tel
        self.charger_chemin(role, str(chemin), origine)
