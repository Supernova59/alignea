"""Liste des séquences, à gauche de la fenêtre principale : panneau, lecture des fichiers en arrière-plan,
choix de A, B et C. Les règles (doublons, noms répétés, rôles) sont dans core/liste.py."""
from collections import deque
from pathlib import Path

from PySide6.QtCore import (QAbstractTableModel, QItemSelectionModel, QModelIndex, QObject,
                            QSortFilterProxyModel, Qt, Signal)
from PySide6.QtWidgets import (QAbstractItemView, QFileDialog, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QMenu,
                               QMessageBox, QPushButton, QToolButton, QTreeView, QVBoxLayout, QWidget)

from core.extraction import Demande
from core.liste import ROLES, SANS_NOM, TYPES, Entree, ListeSequences, lire_fichiers
from gui.dialogues import avertir, message
from gui.extraction import ouvrir_extraction
from gui.reglages import reglages as parametres
from gui.travailleur import Travailleur

FILTRE = "Tous (*);;Séquences (*.fasta *.fa *.fna *.faa *.gb *.gbk *.embl)"
AIDE = "Touches A, B, C : utiliser la ligne choisie. E : en extraire un morceau. Suppr : la retirer."
VERS_LISTE = "la liste"         # choix « charger en » qui ne touche ni à A, ni à B, ni à C
LARGEUR, LARGEUR_MIN = 290, 215
COL_ROLE, COL_NOM, COL_LONGUEUR, COL_TYPE = range(4)


def court(nom, maximum=36):
    """Nom raccourci au milieu : le début et la fin distinguent les séquences."""
    if len(nom) <= maximum:
        return nom
    fin = maximum // 3
    return f"{nom[:maximum - fin - 1]}…{nom[-fin:]}"


def pluriel(n, mot):
    return f"{n} {mot}" + ("s" if n > 1 else "")


class ModeleSequences(QAbstractTableModel):
    TITRES = ("", "Nom", "Longueur", "Type")

    def __init__(self):
        super().__init__()
        self.liste = ListeSequences()

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.liste)

    def columnCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.TITRES)

    def headerData(self, section, orientation, role=Qt.DisplayRole):
        if orientation == Qt.Horizontal and role == Qt.DisplayRole:
            return self.TITRES[section]
        if orientation == Qt.Horizontal and role == Qt.ToolTipRole and section == COL_ROLE:
            return "A, B ou C si la séquence est utilisée"
        return None

    def data(self, index, role=Qt.DisplayRole):
        entree, colonne = self.liste.entrees[index.row()], index.column()
        if role == Qt.DisplayRole:
            if colonne == COL_NOM:
                return entree.nom
            if colonne == COL_ROLE:
                return "".join(self.liste.roles_de(entree))
            return entree.longueur if colonne == COL_LONGUEUR else TYPES[entree.type]
        if role == Qt.ToolTipRole:
            return entree.description
        if role == Qt.TextAlignmentRole and colonne == COL_LONGUEUR:
            return int(Qt.AlignRight | Qt.AlignVCenter)
        if role == Qt.FontRole and colonne in (COL_ROLE, COL_NOM) and self.liste.roles_de(entree):
            police = self.parent().font() if isinstance(self.parent(), QWidget) else None
            if police is not None:
                police.setBold(True)
            return police
        return None

    # ------------------------------------------------ modifications
    def ajouter(self, entrees, reserves=()):
        # le nombre de nouvelles séquences n'est connu qu'après coup : essai sur la liste, puis annonce
        avant = len(self.liste)
        bilan = self.liste.ajouter(entrees, reserves)
        if bilan.nouvelles:
            nouvelles, self.liste.entrees = self.liste.entrees[avant:], self.liste.entrees[:avant]
            self.beginInsertRows(QModelIndex(), avant, avant + len(nouvelles) - 1)
            self.liste.entrees += nouvelles
            self.endInsertRows()
        return bilan

    def retirer(self, entrees):
        self.beginResetModel()
        self.liste.retirer(entrees)
        self.endResetModel()

    def remplacer(self, liste):
        self.beginResetModel()
        self.liste = liste
        self.endResetModel()

    def definir(self, role, entree):
        self.liste.definir(role, entree)
        if len(self.liste):
            self.dataChanged.emit(self.index(0, COL_ROLE), self.index(len(self.liste) - 1, COL_NOM))


class VueSequences(QTreeView):
    role_demande = Signal(str)
    retrait_demande = Signal()
    extraction_demandee = Signal()
    choix = Signal()                # Entrée ou double-clic

    def __init__(self):
        super().__init__()
        self.setRootIsDecorated(False)
        self.setUniformRowHeights(True)         # indispensable avec 10 000 lignes
        self.setAllColumnsShowFocus(True)
        self.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.setTextElideMode(Qt.ElideMiddle)
        self.setAccessibleName("Liste des séquences")
        self.doubleClicked.connect(lambda _: self.choix.emit())

    def keyPressEvent(self, evenement):
        sans = not evenement.modifiers() & (Qt.ControlModifier | Qt.AltModifier | Qt.MetaModifier)
        lettre = evenement.text().upper()
        if sans and lettre in ROLES and lettre:
            self.role_demande.emit(lettre)
        elif sans and lettre == "E":
            self.extraction_demandee.emit()
        elif evenement.key() == Qt.Key_Delete:
            self.retrait_demande.emit()
        elif evenement.key() in (Qt.Key_Return, Qt.Key_Enter):
            self.choix.emit()
        elif sans and lettre.strip() and lettre.isprintable():
            evenement.ignore()              # pas de saut à la première lettre : la recherche est au-dessus
        else:
            super().keyPressEvent(evenement)


class PanneauListe(QWidget):
    selection_changee = Signal()

    def __init__(self, fenetre):
        super().__init__()
        self.fenetre = fenetre
        self.attendu = None         # rôle à choisir après l'ouverture d'un fichier de plusieurs séquences
        self.modele = ModeleSequences()
        self.modele.setParent(self)
        self.filtre = QSortFilterProxyModel(self)
        self.filtre.setSourceModel(self.modele)
        self.filtre.setFilterKeyColumn(COL_NOM)
        self.filtre.setFilterCaseSensitivity(Qt.CaseInsensitive)

        self.titre = QLabel()
        self.b_replier = QToolButton()
        self.b_replier.setText("◂")
        self.b_replier.setToolTip("Replier la liste (F9)")
        self.b_replier.setAccessibleName("Replier la liste des séquences")
        self.b_ajouter = QPushButton("Ajouter…")
        self.b_ajouter.setToolTip("Ouvrir un ou plusieurs fichiers FASTA, GenBank ou EMBL")
        self.recherche = QLineEdit()
        self.recherche.setPlaceholderText("Rechercher un nom")
        self.recherche.setClearButtonEnabled(True)
        self.recherche.setAccessibleName("Rechercher une séquence par son nom")
        self.recherche.setAcceptDrops(False)
        self.recherche.textChanged.connect(self._filtrer)

        self.vue = VueSequences()
        self.vue.setModel(self.filtre)
        entete = self.vue.header()
        entete.setStretchLastSection(False)
        entete.setMinimumSectionSize(20)
        entete.setSectionsMovable(False)
        mesure = self.vue.fontMetrics().horizontalAdvance
        for colonne, texte in ((COL_ROLE, "ABC"), (COL_LONGUEUR, "123456 pb"), (COL_TYPE, "protéine")):
            entete.setSectionResizeMode(colonne, QHeaderView.Fixed)
            self.vue.setColumnWidth(colonne, mesure(texte) + 10)
        entete.setSectionResizeMode(COL_NOM, QHeaderView.Stretch)
        self.vue.setContextMenuPolicy(Qt.CustomContextMenu)
        self.vue.customContextMenuRequested.connect(self._menu)
        self.vue.role_demande.connect(self.utiliser)
        self.vue.retrait_demande.connect(self.retirer_selection)
        self.vue.extraction_demandee.connect(self.extraire)
        self.vue.choix.connect(self._choisir)
        self.vue.selectionModel().selectionChanged.connect(lambda *_: self._selection())
        self.modele.modelReset.connect(self._selection)

        self.b_roles = {}
        bas = QHBoxLayout()
        bas.setSpacing(4)
        for role in ROLES:
            self.b_roles[role] = b = QPushButton(role)
            b.setToolTip(f"Utiliser la séquence choisie comme {role} (touche {role} dans la liste)")
            b.setAccessibleName(f"Utiliser comme {role}")
            b.setMinimumWidth(mesure(role) + 22)
            b.setStyleSheet("padding: 4px 2px;")
            b.clicked.connect(lambda _=False, r=role: self.utiliser(r))
            bas.addWidget(b)
        self.b_retirer = QPushButton("Retirer")
        self.b_retirer.setToolTip("Retirer de la liste les séquences choisies (touche Suppr)")
        self.b_retirer.clicked.connect(self.retirer_selection)
        bas.addWidget(self.b_retirer)
        self.b_extraire = QPushButton("Extraire un morceau…")
        self.b_extraire.setToolTip("Ajouter à la liste une partie de la séquence choisie (touche E)")
        self.b_extraire.clicked.connect(self.extraire)
        self.note = QLabel(AIDE)
        self.note.setObjectName("note")
        self.note.setWordWrap(True)

        haut = QHBoxLayout()
        haut.addWidget(self.titre, 1)
        haut.addWidget(self.b_ajouter)
        haut.addWidget(self.b_replier)
        disposition = QVBoxLayout(self)
        disposition.setContentsMargins(0, 0, 0, 0)
        disposition.addLayout(haut)
        disposition.addWidget(self.recherche)
        disposition.addWidget(self.vue, 1)
        disposition.addLayout(bas)
        disposition.addWidget(self.b_extraire)
        disposition.addWidget(self.note)
        self.setMinimumWidth(LARGEUR_MIN)
        self._selection()

    # ------------------------------------------------ sélection
    def selection(self):
        """Entrées choisies, dans l'ordre de la liste (celles que la recherche masque ne le sont plus)."""
        lignes = sorted(self.filtre.mapToSource(i).row() for i in self.vue.selectionModel().selectedRows())
        return [self.modele.liste.entrees[i] for i in lignes]

    def choisir(self, entree, focus=False, ajouter=False):
        """Sélectionne une entrée (seule, ou en plus de la sélection) et la rend visible."""
        source = self.modele.index(self.modele.liste.entrees.index(entree), COL_NOM)
        if not self.filtre.mapFromSource(source).isValid():
            self.recherche.clear()
        index = self.filtre.mapFromSource(source)
        self.vue.selectionModel().setCurrentIndex(index, QItemSelectionModel.Rows | (
            QItemSelectionModel.Select if ajouter else QItemSelectionModel.ClearAndSelect))
        self.vue.scrollTo(index)
        if focus:
            self.vue.setFocus()

    def _filtrer(self, texte):
        self.filtre.setFilterFixedString(texte.strip())
        self._selection()

    def _selection(self):
        n, total, visibles = len(self.vue.selectionModel().selectedRows()), len(self.modele.liste), \
            self.filtre.rowCount()
        self.titre.setText(f"Séquences ({visibles} sur {total})" if visibles != total else f"Séquences ({total})")
        self.titre.setToolTip(f"{pluriel(n, 'choisie')}" if n else "")
        for b in self.b_roles.values():
            b.setEnabled(n == 1)
        self.b_extraire.setEnabled(n == 1)
        self.b_retirer.setEnabled(n > 0)
        self.selection_changee.emit()

    # ------------------------------------------------ actions
    def dire(self, texte):
        self.note.setText(texte or AIDE)

    def demander_role(self, role):
        self.attendu = role

    def utiliser(self, role):
        choisies = self.selection()
        if len(choisies) != 1:
            self.dire(f"Choisis une seule séquence à utiliser comme {role}.")
            return
        self.fenetre.definir_role(role, choisies[0])
        self.dire(f"{role} : {court(choisies[0].nom)}")

    def extraire(self):
        choisies = self.selection()
        if len(choisies) == 1:
            ouvrir_extraction(self.fenetre, [Demande(*choisies[0].paire)])
        else:
            self.dire("Choisis une seule séquence pour en extraire un morceau.")

    def _choisir(self):
        """Entrée ou double-clic : le rôle demandé, sinon le premier libre de A et B."""
        libres = [r for r in ("A", "B") if self.modele.liste.roles[r] is None]
        role = self.attendu or (libres[0] if libres else None)
        if role:
            self.utiliser(role)
        else:
            self.dire("A et B sont déjà choisies : touche A, B ou C pour remplacer.")

    def retirer_selection(self):
        choisies = self.selection()
        if not choisies:
            return
        utilisees = self.modele.liste.utilisees(choisies)
        if utilisees and not self.confirmer_retrait(utilisees):
            return
        self.fenetre.retirer_sequences(choisies)
        self.dire(f"{pluriel(len(choisies), 'séquence')} retirée{'s' * (len(choisies) > 1)}.")

    def confirmer_retrait(self, utilisees):
        """Une séquence utilisée ne disparaît jamais sans prévenir (méthode séparée pour les tests)."""
        roles = ", ".join(f"{court(e.nom)} ({r})" for r, e in utilisees)
        boite = QMessageBox(QMessageBox.Question, "Retirer de la liste", f"Séquence utilisée : {roles}.",
                            QMessageBox.Cancel, self.fenetre)
        boite.setInformativeText("La retirer laissera cette place vide.")
        retirer = boite.addButton("Retirer", QMessageBox.DestructiveRole)
        boite.setWindowModality(Qt.WindowModal)
        boite.exec()
        return boite.clickedButton() is retirer

    def _menu(self, point):
        choisies = self.selection()
        if not choisies:
            return
        menu = QMenu(self)
        if len(choisies) == 1:
            entree = choisies[0]
            for role in ROLES:
                menu.addAction(f"Utiliser comme {role}", lambda r=role: self.utiliser(r))
            for role in self.modele.liste.roles_de(entree):
                menu.addAction(f"Ne plus utiliser comme {role}", lambda r=role: self.fenetre.definir_role(r, None))
            menu.addSeparator()
            menu.addAction("Extraire un morceau…", self.extraire)
        menu.addAction("Retirer de la liste", self.retirer_selection)
        menu.setAttribute(Qt.WA_DeleteOnClose)
        menu.popup(self.vue.viewport().mapToGlobal(point))


class Importateur(QObject):
    """Lit les fichiers l'un après l'autre, hors du thread de l'interface. `tache` : la lecture en cours."""

    def __init__(self, fenetre):
        super().__init__(fenetre)
        self.fenetre = fenetre
        self.file = deque()
        self.tache = None
        self.roles = ()             # A, B ou C attendues par la lecture en cours

    def demander(self, chemins, apres, origine=None, roles=()):
        """apres(lectures) sera appelé dans le thread de l'interface."""
        self.file.append((list(chemins), apres, origine, tuple(roles)))
        if self.tache is None:
            self._suivant()

    def roles_attendus(self):
        return set(self.roles).union(*(f[3] for f in self.file))

    def _suivant(self):
        if not self.file:
            self.tache, self.roles = None, ()
            self.fenetre.maj_etat()
            return
        chemins, apres, origine, self.roles = self.file.popleft()
        noms = ", ".join(Path(c).name for c in chemins[:3]) + ("…" if len(chemins) > 3 else "")
        self.fenetre.statusBar().showMessage(f"Lecture de {noms}")
        self.tache = Travailleur(lire_fichiers, chemins, origine)
        self.tache.termine.connect(lambda lectures: self._fin(apres, lectures))
        self.tache.echec.connect(lambda texte: self._fin(None, texte))
        self.tache.start()
        self.fenetre.maj_etat()

    def _fin(self, apres, resultat):
        self.tache.wait()
        self.fenetre.statusBar().clearMessage()
        try:
            if apres is None:
                avertir(self.fenetre, "Erreur", f"Lecture impossible : {resultat}")
            else:
                apres(resultat)
        finally:
            self._suivant()

    def attendre(self):
        self.file.clear()
        if self.tache is not None and self.tache.isRunning():
            self.tache.wait(10000)


class ListeMixin:
    """Partie de la fenêtre principale qui gère la liste et les rôles A, B et C."""

    def _creer_liste(self):
        self.panneau = PanneauListe(self)
        self.imports = Importateur(self)
        self.panneau.b_ajouter.clicked.connect(self.ajouter_fichiers)
        self.panneau.b_replier.clicked.connect(lambda: self.replier_liste(True))
        self.b_deplier = QToolButton()
        self.b_deplier.setText("▸")
        self.b_deplier.setToolTip("Montrer la liste des séquences (F9)")
        self.b_deplier.setAccessibleName("Montrer la liste des séquences")
        self.b_deplier.clicked.connect(lambda: self.replier_liste(False))

    @property
    def liste(self):
        return self.panneau.modele.liste

    @property
    def seqs(self):
        """{"A": (identifiant, séquence) ou None, "B": …, "C": …}"""
        return {r: e.paire if e else None for r, e in self.liste.roles.items()}

    # ------------------------------------------------ rôles
    def definir_role(self, role, entree):
        """Utilise une séquence de la liste (ou aucune : None) comme A, B ou C."""
        self.panneau.modele.definir(role, entree)
        self._roles_modifies()

    def definir_sequence(self, role, paire, origine=""):
        """Place (identifiant, séquence), ou None pour vider, dans A, B ou C ; elle rejoint la liste."""
        entree = None
        if paire is not None:
            entree = self.ajouter_sequences([Entree(paire[0] or SANS_NOM, paire[1], origine)]).entrees[0]
        self.definir_role(role, entree)

    def _roles_modifies(self):
        attendu = self.panneau.attendu
        if attendu and self.liste.roles[attendu]:
            self.panneau.attendu = None
        self._afficher_roles()
        self.roles_changes.emit()

    def ajouter_sequences(self, entrees, reserves=()):
        bilan = self.panneau.modele.ajouter(entrees, reserves)
        self.panneau._selection()
        return bilan

    def ajouter_calculee(self, nom, sequence, origine):
        """Ajoute une séquence produite par l'application (traduction) et la choisit dans la liste."""
        bilan = self.ajouter_sequences([Entree(nom, sequence, origine)])
        self.replier_liste(False)
        self.panneau.choisir(bilan.entrees[0])
        return bilan

    def ajouter_morceaux(self, entrees, remplacements=()):
        """Ajoute des morceaux extraits et les choisit dans la liste. remplacements : [(Demande, Entree)], après un refus
        de taille : le morceau prend le rôle de sa séquence, sauf si une autre y a été mise entre-temps."""
        bilan = self.ajouter_sequences(entrees)
        phrases = []
        for demande, morceau in remplacements:
            if self.seqs[demande.role] == (demande.nom, demande.sequence):
                self.definir_sequence(demande.role, morceau.paire, morceau.origine)
                phrases.append(f"{demande.role} est maintenant {court(self.seqs[demande.role][0])} ; "
                               f"{court(demande.nom)} reste entière dans la liste.")
            else:
                phrases.append(f"{demande.role} a changé entre-temps : son rôle n'est pas modifié.")
        self.replier_liste(False)
        self.panneau.choisir(bilan.entrees[0])
        for e in bilan.entrees[1:]:
            self.panneau.choisir(e, ajouter=True)
        nouvelles = ", ".join(court(e.nom) for e in bilan.nouvelles)
        deja = ", ".join(court(e.nom) for e in bilan.entrees if e not in bilan.nouvelles)
        self.panneau.dire(" ".join(t for t in (nouvelles and f"Ajouté : {nouvelles}.",
                                               deja and f"Déjà dans la liste : {deja}.", *phrases) if t))
        if phrases:
            self.statusBar().showMessage(" ".join(phrases), 10000)
        return bilan

    def retirer_sequences(self, entrees):
        self.panneau.modele.retirer(entrees)
        self._roles_modifies()

    # ------------------------------------------------ fichiers
    def ajouter_fichiers(self):
        reglages = parametres()
        chemins, _ = QFileDialog.getOpenFileNames(self, "Ajouter des séquences à la liste",
                                                  reglages.value("dossier", ""), FILTRE)
        if chemins:
            reglages.setValue("dossier", str(Path(chemins[0]).parent))
            self.importer(chemins)

    def importer(self, chemins, roles=None, origine=None, parent=None, apres=None):
        """Lit des fichiers en arrière-plan ; tout va dans la liste.
        roles : {rang du fichier: "A", "B" ou "C"}. Le rôle n'est donné d'office que si le fichier contient une
        seule séquence ; sinon c'est à l'utilisateur de choisir. parent : fenêtre d'où vient la demande.
        apres(lectures) : appelé ensuite."""
        roles = roles or {}
        self.imports.demander(chemins, lambda lectures: self._importe(lectures, roles, parent, apres),
                              origine, roles.values())

    def _importe(self, lectures, roles, parent, apres):
        premieres, nouvelles, renommees, deja, refusees = [], 0, 0, 0, []
        a_choisir = None
        # tous les noms de l'import, à relever avant d'ajouter : un nom peut changer en entrant dans la liste
        noms = {e.nom for lecture in lectures for e in lecture.entrees} | {
            nom for lecture in lectures for nom, _ in lecture.refusees}
        for rang, lecture in enumerate(lectures):
            bilan = self.ajouter_sequences(lecture.entrees, noms)
            nouvelles += len(bilan.nouvelles)
            renommees += len(bilan.renommees)
            deja += len(bilan.entrees) - len(bilan.nouvelles)
            refusees += lecture.refusees if lecture.entrees else []
            role = roles.get(rang)
            if role and len(bilan.entrees) == 1 and not lecture.refusees:
                self.definir_role(role, bilan.entrees[0])
            elif bilan.entrees:
                premieres.append(bilan.entrees[0])
                a_choisir = a_choisir or role
        parties = [f"{pluriel(nouvelles, 'séquence')} ajoutée{'s' * (nouvelles > 1)}"] if nouvelles else []
        if deja:
            parties.append(f"{deja} déjà dans la liste")
        if renommees:
            parties.append(f"{pluriel(renommees, 'renommée')} (même nom, séquence différente)")
        if refusees:
            parties.append("{} : {} ({})".format(pluriel(len(refusees), "ignorée"), court(refusees[0][0]), refusees[0][1])
                           + (", …" if len(refusees) > 1 else ""))
        texte = ", ".join(parties) + "." if parties else ""
        if premieres:
            self.replier_liste(False)
            self.panneau.choisir(premieres[0], focus=self.isActiveWindow())
            self.panneau.demander_role(a_choisir)
            texte += (f" Choisis {a_choisir} : une ligne, puis Entrée." if a_choisir
                      else " Touche A, B ou C pour utiliser une ligne.")
        self.panneau.dire(texte)
        if a_choisir and parent is not None:
            message(parent, "Plusieurs séquences", f"{texte}\nLa liste est à gauche de la fenêtre principale.")
        erreurs = [f"{Path(lecture.chemin).name} : {lecture.erreur}" for lecture in lectures if lecture.erreur]
        if erreurs:
            avertir(parent or self, "Lecture impossible", "\n".join(erreurs[:10])
                    + (f"\n… et {len(erreurs) - 10} autres" if len(erreurs) > 10 else ""))
        if apres is not None:
            apres(lectures)

    # ------------------------------------------------ affichage
    def replier_liste(self, replier):
        if replier and not self.panneau.isHidden():
            self._largeur_liste = self.partage.sizes()[0] or self._largeur_liste
        deplier = not replier and self.panneau.isHidden()
        self.panneau.setVisible(not replier)
        self.b_deplier.setVisible(replier)
        if deplier:         # Qt ne rend pas toujours l'ancienne largeur (fenêtre ouverte liste repliée)
            total = self.partage.width()
            self.partage.setSizes([self._largeur_liste, max(total - self._largeur_liste, 1)])
        action = getattr(self, "actions", {}).get("liste")
        if action is not None:
            action.setChecked(not replier)

    def chercher_dans_liste(self):
        self.replier_liste(False)
        self.panneau.recherche.setFocus()
        self.panneau.recherche.selectAll()

    def _restaurer_liste(self):
        reglages = parametres()
        try:
            largeur = int(reglages.value("liste/largeur", LARGEUR))
            repliee = reglages.value("liste/repliee", False, type=bool)
        except Exception:
            largeur, repliee = LARGEUR, False
        largeur = min(max(largeur, LARGEUR_MIN), 800)
        self.partage.setSizes([largeur, max(self.width() - largeur, 1)])
        self.replier_liste(repliee)
        self._largeur_liste = largeur       # après : replier_liste a mesuré une fenêtre pas encore affichée

    def _memoriser_liste(self):
        repliee = self.panneau.isHidden()
        largeur = self._largeur_liste if repliee else self.partage.sizes()[0]
        try:
            parametres().setValue("liste/largeur", int(largeur))
            parametres().setValue("liste/repliee", repliee)
        except Exception:
            pass
