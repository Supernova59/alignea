"""Onglet « Programmation dynamique » : comprendre la matrice (calcul de chaque case,
traceback pas à pas) ou la remplir soi-même et se faire corriger. Toute la logique est dans
core/pedagogie.py ; les matrices sont plafonnées, donc rien ici n'est long à calculer."""
from PySide6.QtCore import QEvent, QRegularExpression, Qt
from PySide6.QtGui import QColor, QPen, QRegularExpressionValidator
from PySide6.QtWidgets import (QAbstractItemDelegate, QAbstractItemView, QComboBox, QHBoxLayout,
                               QLabel, QLineEdit, QPlainTextEdit, QPushButton, QRadioButton,
                               QSpinBox, QStackedWidget, QStyle, QStyledItemDelegate,
                               QStyleOptionViewItem, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from core import pedagogie as pg
from core.export import milieu_alignement
from gui.couleurs import ORANGE, ROUGE, VERT
from gui.theme import police_mono

COIN = Qt.UserRole + 1       # petit signe dessiné dans le coin de la case
FLECHES = {pg.DIAGONALE: "↖", pg.HAUT: "↑", pg.GAUCHE: "←"}
MARQUES = {pg.JUSTE: (VERT, "✓"), pg.FAUX: (ROUGE, "✗"), pg.REPORT: (ORANGE, "↯")}


class DelegueCase(QStyledItemDelegate):
    """Saisie d'un entier (Entrée passe à la case suivante) et signe dans le coin."""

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

    def paint(self, peintre, option, index):
        # la case choisie est encadrée : le fond de sélection cacherait sa couleur
        choisie = option.state & QStyle.State_Selected
        option = QStyleOptionViewItem(option)
        option.state &= ~(QStyle.State_Selected | QStyle.State_HasFocus)
        super().paint(peintre, option, index)
        if choisie:
            peintre.save()
            peintre.setPen(QPen(option.palette.highlight().color(), 3))
            peintre.drawRect(option.rect.adjusted(1, 1, -2, -2))
            peintre.restore()
        signe = index.data(COIN)
        if signe:
            peintre.save()
            police = peintre.font()
            police.setPointSizeF(max(police.pointSizeF() * 0.8, 6))
            peintre.setFont(police)
            fond = index.data(Qt.BackgroundRole)
            peintre.setPen(QColor("#ffffff") if fond else option.palette.placeholderText().color())
            peintre.drawText(option.rect.adjusted(3, 0, -3, 0), Qt.AlignLeft | Qt.AlignTop, signe)
            peintre.restore()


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


class PagePD(QWidget):
    def __init__(self, fenetre):
        super().__init__()
        self.fenetre = fenetre
        self.probleme = None
        self.etapes = []
        self.etape = None        # None : vue d'ensemble
        self.copies = {}         # {Probleme: {case: valeur}} : rien n'est perdu en changeant de mode
        self.verifiees = set()
        self.effacees = None     # copie effacée par « Recommencer », récupérable

        self.a, self.b = QLineEdit("ATT"), QLineEdit("TTC")
        self.mode = QComboBox()
        self.mode.addItem("global (Needleman-Wunsch)", "global")
        self.mode.addItem("local (Smith-Waterman)", "local")
        self.params = {}
        for cle, defaut in (("match", 1), ("mismatch", -1), ("indel", -1)):
            self.params[cle] = spin = QSpinBox()
            spin.setRange(-20, 20)
            spin.setValue(defaut)
        self.a.setPlaceholderText("lettres en colonnes")
        self.b.setPlaceholderText("lettres en lignes")

        self.comprendre = QRadioButton("Comprendre le calcul")
        self.exercer = QRadioButton("M'exercer : remplir la matrice")
        self.comprendre.setChecked(True)

        self.table = QTableWidget()
        self.table.setItemDelegate(DelegueCase(self.table))
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.alignement = QLabel("")
        self.alignement.setFont(police_mono())
        self.alignement.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.bilan = QLabel("")
        self.bilan.setWordWrap(True)
        self.texte = QPlainTextEdit()
        self.texte.setReadOnly(True)
        self.texte.setFixedHeight(self.texte.fontMetrics().lineSpacing() * 6 + 14)

        self.b_precedent = bouton("◀ Précédent", lambda: self.avancer(-1))
        self.b_suivant = bouton("", lambda: self.avancer(1))
        self.b_ensemble = bouton("Vue d'ensemble", self.vue_ensemble)
        self.compteur = QLabel("")
        self.b_verifier = bouton("Vérifier", self.verifier, "Corrige les cases déjà remplies")
        self.b_indice = bouton("Indice", self.montrer_indice,
                               "Les calculs à faire pour la case choisie, sans la réponse")
        self.b_correction = bouton("Correction de la case", self.montrer_correction)
        self.b_recommencer = bouton("Recommencer", self.recommencer)
        self.b_solution = bouton("", self.voir_solution)
        self.actions = QStackedWidget()
        self.actions.addWidget(rangee(self.b_precedent, self.b_suivant, self.b_ensemble,
                                      self.compteur))
        self.actions.addWidget(rangee(self.b_verifier, self.b_indice, self.b_correction,
                                      self.b_recommencer, self.b_solution))

        sequences = QHBoxLayout()
        for w in (QLabel("A (colonnes)"), self.a, QLabel("B (lignes)"), self.b,
                  bouton("Prendre A et B", self.prendre_ab,
                         "Reprend les séquences de la fenêtre principale"),
                  bouton("Au hasard", self.au_hasard, "Tire deux courtes séquences d'ADN")):
            sequences.addWidget(w)
        bareme = [self.mode]
        for cle, spin in self.params.items():
            bareme += [QLabel(cle), spin]

        disposition = QVBoxLayout(self)
        disposition.addLayout(sequences)
        disposition.addWidget(rangee(*bareme))
        disposition.addWidget(rangee(self.comprendre, self.exercer))
        disposition.addWidget(self.table, 1)
        disposition.addWidget(self.actions)
        disposition.addWidget(self.bilan)
        disposition.addWidget(self.alignement)
        disposition.addWidget(self.texte)
        self.actions.setSizePolicy(self.actions.sizePolicy().horizontalPolicy(),
                                   self.bilan.sizePolicy().verticalPolicy())

        for champ in (self.a, self.b):
            champ.textChanged.connect(self.actualiser)
        self.mode.currentIndexChanged.connect(self.actualiser)
        for spin in self.params.values():
            spin.valueChanged.connect(self.actualiser)
        self.exercer.toggled.connect(self.actualiser)
        self.table.currentCellChanged.connect(lambda i, j, *_: self.choisir(i, j))
        self.table.cellClicked.connect(self.choisir)
        self.table.itemChanged.connect(self.saisir)
        self.actualiser()

    # ------------------------------------------------ séquences et barème
    @property
    def en_exercice(self):
        return self.exercer.isChecked()

    @property
    def maximum(self):
        return pg.LONGUEUR_MAX_EXERCICE if self.en_exercice else pg.LONGUEUR_MAX

    @property
    def valeurs(self):
        """Cases remplies par l'étudiant pour le problème affiché."""
        return self.copies.setdefault(self.probleme, {})

    def definir_sequences(self, a, b):
        for champ, texte in ((self.a, a), (self.b, b)):
            champ.blockSignals(True)
            champ.setText(texte)
            champ.blockSignals(False)
        self.actualiser()

    def prendre_ab(self):
        a, b = (pg.nettoyer(self.fenetre.seqs[c][1]) if self.fenetre.seqs.get(c) else ""
                for c in "AB")
        if not a or not b:
            self.bilan.setText("Charge d'abord les séquences A et B dans la fenêtre principale.")
            return
        n = self.maximum
        self.definir_sequences(a[:n], b[:n])
        if self.probleme and max(len(a), len(b)) > n:
            self.bilan.setText(f"Séquences raccourcies à leurs {n} premières lettres.")

    def au_hasard(self):
        self.definir_sequences(*pg.exercice_aleatoire())

    def actualiser(self, *_):
        """Reconstruit la matrice après tout changement de séquence, de barème ou de mode."""
        a, b = pg.nettoyer(self.a.text()), pg.nettoyer(self.b.text())
        self.etape, self.verifiees, self.effacees = None, set(), None
        self.bilan.setText("")
        self.alignement.setText("")
        self.actions.setCurrentIndex(int(self.en_exercice))
        try:
            pg.verifier_sequences(a, b, self.maximum)
        except ValueError as e:
            self.probleme, self.etapes = None, []
            self.table.setRowCount(0)
            self.table.setColumnCount(0)
            self.actions.setEnabled(False)
            trop_long = self.en_exercice and max(len(a), len(b)) > self.maximum
            self.texte.setPlainText(str(e) + (
                "\nRemplir une grande matrice à la main serait long : raccourcis les séquences, ou "
                "clique sur « Au hasard »." if trop_long else ""))
            return
        self.actions.setEnabled(True)
        self.probleme = p = pg.Probleme(a, b, self.mode.currentData(),
                                        **{c: s.value() for c, s in self.params.items()})
        self.etapes = pg.etapes_traceback(p)
        self._remplir()
        if self.en_exercice:
            self._accueil_exercice()
        else:
            self.vue_ensemble()

    def _remplir(self):
        p, t = self.probleme, self.table
        t.blockSignals(True)
        t.setUpdatesEnabled(False)
        t.clear()
        t.setRowCount(len(p.b) + 1)
        t.setColumnCount(len(p.a) + 1)
        t.setHorizontalHeaderLabels([pg.titre_colonne(p, j) for j in range(len(p.a) + 1)])
        t.setVerticalHeaderLabels([pg.titre_ligne(p, i) for i in range(len(p.b) + 1)])
        t.setEditTriggers(QAbstractItemView.AnyKeyPressed | QAbstractItemView.DoubleClicked
                          | QAbstractItemView.EditKeyPressed if self.en_exercice
                          else QAbstractItemView.NoEditTriggers)
        for i, ligne in enumerate(p.matrice):
            for j, v in enumerate(ligne):
                if self.en_exercice and (i or j):
                    v = self.valeurs.get((i, j), "")
                item = QTableWidgetItem(str(v))
                item.setTextAlignment(Qt.AlignCenter)
                if not (i or j):
                    item.setFlags(item.flags() & ~Qt.ItemIsEditable)
                if not self.en_exercice:
                    item.setData(COIN, "".join(FLECHES.get(d, "") for d in pg.origines(p, i, j)))
                t.setItem(i, j, item)
        largeur = t.fontMetrics().horizontalAdvance("↖↑← −00") + 12
        for j in range(t.columnCount()):
            t.setColumnWidth(j, largeur)
        t.setUpdatesEnabled(True)
        t.blockSignals(False)

    def _peindre(self, couleurs):
        """{case: couleur de fond} ; les autres cases reprennent le fond normal."""
        t = self.table
        t.blockSignals(True)
        for i in range(t.rowCount()):
            for j in range(t.columnCount()):
                item, couleur = t.item(i, j), couleurs.get((i, j))
                item.setData(Qt.BackgroundRole, QColor(couleur) if couleur else None)
                item.setData(Qt.ForegroundRole, QColor("#ffffff") if couleur else None)
        t.blockSignals(False)
        t.viewport().update()

    def choisir(self, i, j):
        if self.probleme is None or i < 0 or j < 0:
            return
        if not self.en_exercice:
            self.texte.setPlainText(pg.expliquer_case(self.probleme, i, j))
        elif (i, j) in self.verifiees:
            self.texte.setPlainText(pg.diagnostiquer(self.probleme, i, j, self.valeurs))
        else:
            self._consigne()

    # ------------------------------------------------ comprendre
    def _montrer_alignement(self, la, lb):
        self.alignement.setText(f"A  {la}\n   {milieu_alignement(la, lb)}\nB  {lb}" if la else
                                "A\n\nB")

    def vue_ensemble(self):
        self.etape = None
        r = self.probleme.resultat
        self._peindre(dict.fromkeys(r["chemin"], VERT))
        self._montrer_alignement(r["ligne_a"], r["ligne_b"])
        self.texte.setPlainText(
            f"Score {pg.nombre(r['score'])}. Le chemin vert donne l'alignement ci-dessus.\n"
            "Clique sur une case pour voir son calcul, ou sur « Démarrer le traceback » pour "
            "reconstruire l'alignement étape par étape.\n"
            "Les flèches montrent d'où vient chaque valeur.")
        self._boutons_etapes()

    def avancer(self, pas):
        self.etape = 0 if self.etape is None else self.etape + pas
        e = self.etapes[self.etape]
        couleurs = {x["case"]: VERT for x in self.etapes[:self.etape]}
        couleurs[e["case"]] = ORANGE
        self._peindre(couleurs)
        self.table.clearSelection()
        self.table.scrollToItem(self.table.item(*e["case"]))
        self._montrer_alignement(e["ligne_a"], e["ligne_b"])
        self.texte.setPlainText(e["texte"])
        self._boutons_etapes()

    def _boutons_etapes(self):
        n = len(self.etapes)
        self.b_precedent.setEnabled(bool(self.etape))
        self.b_suivant.setEnabled(self.etape is None or self.etape < n - 1)
        self.b_suivant.setText("Démarrer le traceback ▶" if self.etape is None else "Suivant ▶")
        self.b_ensemble.setEnabled(self.etape is not None)
        self.compteur.setText("" if self.etape is None else f"Étape {self.etape + 1} sur {n}")

    # ------------------------------------------------ s'exercer
    def _accueil_exercice(self):
        self._colorier_copie()
        self._consigne()
        self._boutons_exercice()

    def _consigne(self):
        p = self.probleme
        regle = ("La première ligne et la première colonne se remplissent aussi. " +
                 ("Un score ne descend jamais sous 0." if p.mode == "local" else
                  "Les scores peuvent être négatifs."))
        self.texte.setPlainText(
            "Choisis une case, écris sa valeur, puis Entrée pour passer à la suivante.\n"
            f"{regle}\n« Vérifier » corrige ce qui est rempli, même si la matrice est incomplète.")

    def _boutons_exercice(self, reussi=False):
        self.b_solution.setText("Passer au traceback ▶" if reussi else "Voir la solution")
        self.b_recommencer.setText("Annuler l'effacement" if self.effacees else "Recommencer")
        self.b_recommencer.setEnabled(bool(self.valeurs or self.effacees))

    def _colorier_copie(self):
        etats = {c: e for c, e in pg.corriger(self.probleme, self.valeurs).items()
                 if c in self.verifiees}
        self._peindre({c: MARQUES[e][0] for c, e in etats.items()})
        self.table.blockSignals(True)
        for i, j in self.probleme.cases():
            etat = etats.get((i, j))
            self.table.item(i, j).setData(COIN, MARQUES[etat][1] if etat else None)
        self.table.blockSignals(False)
        return etats

    def saisir(self, item):
        if not self.en_exercice or self.probleme is None:
            return
        case = (item.row(), item.column())
        try:
            self.valeurs[case] = int(item.text())
        except ValueError:
            self.valeurs.pop(case, None)
        self.verifiees.discard(case)
        self.effacees = None
        self.bilan.setText("")
        self._colorier_copie()
        self._boutons_exercice()

    def verifier(self):
        p, valeurs = self.probleme, self.valeurs
        if not valeurs:
            self.bilan.setText("Rien à vérifier : écris au moins une valeur dans la matrice.")
            return
        self.verifiees = set(valeurs)
        etats = self._colorier_copie()
        total = len(p.cases())
        justes = sum(e == pg.JUSTE for e in etats.values())
        reussi = justes == total
        self._boutons_exercice(reussi)
        if reussi:
            self.bilan.setText(f"Bravo, les {total} cases sont justes.")
            self.texte.setPlainText("La matrice est complète. Il reste à retrouver l'alignement : "
                                    "passe au traceback.")
            return
        bilan = [f"Cases justes : {justes} sur {total}"]
        if len(etats) > justes:
            bilan.append(f"à revoir : {len(etats) - justes} (✗ erreur, ↯ report d'une case voisine)")
        if total > len(etats):
            bilan.append(f"encore vides : {total - len(etats)}")
        self.bilan.setText(" ; ".join(bilan) + ".")
        erreurs = sorted(c for c, e in etats.items() if e == pg.FAUX)
        if erreurs:
            self._selectionner(*erreurs[0])
            self.choisir(*erreurs[0])
        else:
            self.texte.setPlainText("Aucune erreur pour l'instant, continue.")

    def _selectionner(self, i, j):
        self.table.blockSignals(True)
        self.table.setCurrentCell(i, j)
        self.table.blockSignals(False)
        self.table.setFocus()

    def _case_choisie(self):
        case = (self.table.currentRow(), self.table.currentColumn())
        if min(case) < 0:
            self.texte.setPlainText("Choisis d'abord une case de la matrice.")
            return None
        return case

    def montrer_indice(self):
        case = self._case_choisie()
        if case:
            self.texte.setPlainText(pg.indice(self.probleme, *case, self.valeurs))

    def montrer_correction(self):
        case = self._case_choisie()
        if case:
            self.texte.setPlainText(pg.expliquer_case(self.probleme, *case))

    def recommencer(self):
        if self.effacees:
            self.copies[self.probleme], self.effacees = self.effacees, None
        else:
            self.effacees, self.copies[self.probleme] = self.valeurs, {}
        self.verifiees = set()
        self.bilan.setText("")
        self._remplir()
        self._accueil_exercice()

    def voir_solution(self):
        """Montre la matrice corrigée ; la copie de l'étudiant est gardée."""
        etats = pg.corriger(self.probleme, self.valeurs)
        reussi = all(etats.get(c) == pg.JUSTE for c in self.probleme.cases())
        self.comprendre.setChecked(True)
        if reussi:
            self.avancer(1)
        else:
            self.bilan.setText("Tes réponses sont gardées : reviens à « M'exercer » pour les retrouver.")
