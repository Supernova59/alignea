import threading
import time

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QFontDatabase
from PySide6.QtWidgets import (QAbstractItemView, QApplication, QCheckBox, QComboBox,
                               QHBoxLayout, QLabel, QMessageBox, QPlainTextEdit,
                               QPushButton, QSpinBox, QTableWidget, QTableWidgetItem,
                               QVBoxLayout)

from core.blast import DELAI_RESEAU, PROGRAMMES, lancer_blast
from core.liste import ROLES
from core.ncbi import telecharger_fasta
from core.rapport import table_blast
from gui.dialogues import FenetreOutil, message, unique
from gui.exports import exporter_csv
from gui.liste import VERS_LISTE
from gui.reglages import reglages as parametres
from gui.travailleur import Travailleur

EVALUES = ["10", "1", "0.01", "1e-5", "1e-10"]
CLE_SANS_CONFIRMATION = "blast/sans_confirmation"   # « Ne plus demander » avant l'envoi
AIDE = ("Temps d'attente : souvent 1 à 5 min avec les petites bases (swissprot, refseq_rna, "
        "proposées par défaut), parfois bien plus avec nr ou nt (bases énormes) ou quand les "
        "serveurs du NCBI sont chargés. NCBI n'est interrogé qu'une fois par minute : le "
        "résultat peut arriver jusqu'à une minute après la fin du calcul. "
        "« Annuler » abandonne la requête.")
BULLES_BASES = {
    "refseq_rna": "ARN messagers RefSeq (curés, peu redondants) : rapide",
    "refseq_genomic": "génomes RefSeq : plus gros, plus lent",
    "nt": "toutes les séquences nucléiques de GenBank : énorme, souvent lent",
    "swissprot": "protéines UniProtKB/Swiss-Prot (annotées à la main) : rapide",
    "nr": "toutes les protéines non redondantes : énorme, souvent lent",
    "refseq_protein": "protéines RefSeq",
    "pdb": "protéines de structure connue (PDB)",
}


def _base_ncbi(programme):
    return "nucleotide" if programme == "blastn" else "protein"


def _telecharger(accession, email, base):
    return telecharger_fasta(accession, email, base=base)


def _texte_alignement(h, largeur=60):
    lignes = [f"{h['accession']} — {h['titre']}",
              f"Requête {h['debut_requete']}–{h['fin_requete']} | "
              f"cible {h['debut_cible']}–{h['fin_cible']} | score {h['score']} "
              f"({h['bits']} bits) | identité {h['identite']:.1f} %", ""]
    for i in range(0, len(h["requete"]), largeur):
        lignes += [h["requete"][i:i + largeur], h["milieu"][i:i + largeur],
                   h["cible"][i:i + largeur], ""]
    return "\n".join(lignes)


class DialogueBlast(FenetreOutil):
    """Une seule tâche est « suivie » à la fois (self.tache) ; une tâche annulée continue
    jusqu'à sa prochaine vérification d'annulation, son résultat est ignoré. Toutes les
    tâches restent référencées (self.en_vol) tant que leur thread tourne : aucun QThread
    n'est détruit en cours d'exécution."""

    CLE_GEOMETRIE = "blast"

    def __init__(self, fenetre):
        super().__init__(fenetre)
        self.fenetre = fenetre
        self.tache = None
        self.en_vol = []
        self.hits = []
        self.debut = 0.0
        self.programme_calcule = "blastp"
        self.hit = None             # (accession, A, B, C ou « la liste ») en cours de téléchargement
        self.setWindowTitle("BLAST (serveur NCBI)")
        self.resize(760, 600)
        layout = QVBoxLayout(self)

        ligne = QHBoxLayout()
        self.cible = QComboBox()
        self.cible.addItems(["A", "B"])
        self.programme = QComboBox()
        self.programme.addItems(list(PROGRAMMES))
        self.programme.setCurrentText("blastp")
        self.base = QComboBox()
        self.programme.currentTextChanged.connect(self._bases)
        self._bases("blastp")
        self.evalue = QComboBox()
        self.evalue.addItems(EVALUES)
        self.evalue.setCurrentText("0.01")
        self.maximum = QSpinBox()
        self.maximum.setRange(1, 50)
        self.maximum.setValue(10)
        self.btn = QPushButton("Lancer BLAST")
        self.btn.clicked.connect(self.lancer)
        self.btn_annuler = QPushButton("Annuler")
        self.btn_annuler.setEnabled(False)
        self.btn_annuler.clicked.connect(self.annuler)
        for w in (QLabel("Séquence :"), self.cible, self.programme, self.base,
                  QLabel("E ≤"), self.evalue, QLabel("hits"), self.maximum, self.btn,
                  self.btn_annuler):
            ligne.addWidget(w)
        layout.addLayout(ligne)

        self.aide = QLabel(AIDE)
        self.aide.setWordWrap(True)
        layout.addWidget(self.aide)
        self.etat = QLabel("blastn/blastx/tblastx : séquence d'ADN ; blastp/tblastn : protéine.")
        layout.addWidget(self.etat)
        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(
            ["Accession", "Description", "E-value", "Identité %", "Couverture %", "Score"])
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.itemSelectionChanged.connect(self.montrer)
        layout.addWidget(self.table, 3)
        self.detail = QPlainTextEdit()
        self.detail.setReadOnly(True)
        self.detail.setFont(QFontDatabase.systemFont(QFontDatabase.FixedFont))
        self.detail.setLineWrapMode(QPlainTextEdit.NoWrap)
        self.detail.setMinimumHeight(self.detail.fontMetrics().lineSpacing() * 6 + 16)
        layout.addWidget(self.detail, 2)
        bas = QHBoxLayout()
        self.cible_hit = QComboBox()
        self.cible_hit.addItems([VERS_LISTE, *ROLES])
        self.btn_hit = QPushButton("Charger le hit sélectionné")
        self.btn_hit.clicked.connect(self.charger_hit)
        bas.addWidget(QLabel("Charger le hit dans :"))
        bas.addWidget(self.cible_hit)
        bas.addWidget(self.btn_hit)
        bas.addStretch(1)
        self.btn_csv = QPushButton("Exporter en CSV…")
        self.btn_csv.setEnabled(False)
        self.btn_csv.clicked.connect(lambda: exporter_csv(
            self, table_blast(self.hits), self.fenetre.statusBar()))
        bas.addWidget(self.btn_csv)
        layout.addLayout(bas)

        self.minuteur = QTimer(self)
        self.minuteur.timeout.connect(self._tic)
        QApplication.instance().aboutToQuit.connect(self._arreter)

    def _bases(self, programme):
        """Bases du programme, la plus petite (la plus rapide) d'abord et par défaut."""
        self.base.clear()
        for i, base in enumerate(PROGRAMMES.get(programme, ())):
            self.base.addItem(base)
            self.base.setItemData(i, BULLES_BASES.get(base, ""), Qt.ToolTipRole)

    def _tic(self):
        self.etat.setText(f"Requête envoyée à NCBI… {int(time.time() - self.debut)} s "
                          "(NCBI est interrogé une fois par minute ; « Annuler » pour abandonner)")

    def occupe(self):
        return self.tache is not None and self.tache.isRunning()

    def _boutons(self, libre):
        self.btn.setEnabled(libre)
        self.btn_hit.setEnabled(libre)
        self.btn_annuler.setEnabled(not libre)

    def _demarrer(self, fonction, args, apres, en_echec, arret=None):
        tache = Travailleur(fonction, *args)
        tache.arret = arret
        self.en_vol.append(tache)
        # les résultats d'une tâche annulée (qui n'est plus self.tache) sont ignorés
        tache.termine.connect(lambda r, t=tache: t is self.tache and apres(r))
        tache.echec.connect(lambda m, t=tache: t is self.tache and en_echec(m))
        tache.finished.connect(lambda t=tache: self._oublier(t))
        self.tache = tache
        self._boutons(False)
        tache.start()

    def _oublier(self, tache):
        tache.wait()
        if tache in self.en_vol:
            self.en_vol.remove(tache)

    def _liberer(self):
        self.minuteur.stop()
        self.tache.wait()
        self.tache = None
        self._boutons(True)

    def lancer(self):
        if self.occupe():
            return
        entree = self.fenetre.seqs.get(self.cible.currentText())
        if entree is None:
            message(self, "BLAST", "Charge d'abord la séquence "
                                    f"{self.cible.currentText()}.")
            return
        if not self.confirmer_envoi():
            return
        self.programme_calcule = self.programme.currentText()
        self.table.setRowCount(0)
        self.detail.clear()
        self.hits = []
        self.btn_csv.setEnabled(False)
        self.debut = time.time()
        self.minuteur.start(1000)
        self._tic()
        arret = threading.Event()
        self._demarrer(lambda *a: lancer_blast(*a, annule=arret.is_set),
                       (entree[1], self.programme.currentText(), self.base.currentText(),
                        float(self.evalue.currentText()), self.maximum.value()),
                       self._fin, self._echec, arret)

    def confirmer_envoi(self):
        """Prévient que la séquence part chez NCBI ; « Ne plus demander » est mémorisé."""
        reglages = parametres()
        try:
            if reglages.value(CLE_SANS_CONFIRMATION, False, type=bool):
                return True
        except Exception:
            pass
        boite = QMessageBox(QMessageBox.Question, "Envoi au NCBI",
                            "Ta séquence va être envoyée aux serveurs du NCBI.", parent=self)
        boite.setInformativeText("BLAST s'exécute sur les serveurs publics du NCBI (États-Unis) ; "
                                 "n'y envoie pas de séquence confidentielle.")
        case = QCheckBox("Ne plus demander")
        boite.setCheckBox(case)
        envoyer = boite.addButton("Envoyer", QMessageBox.AcceptRole)
        boite.addButton("Annuler", QMessageBox.RejectRole)
        boite.setDefaultButton(envoyer)
        boite.setWindowModality(Qt.WindowModal)     # ne bloque que la fenêtre BLAST
        boite.exec()
        if boite.clickedButton() is not envoyer:
            return False
        if case.isChecked():
            reglages.setValue(CLE_SANS_CONFIRMATION, True)
        return True

    def annuler(self):
        """Abandonne la tâche suivie : le thread s'arrête à sa prochaine vérification
        (au plus la durée d'une requête HTTP en cours) et son résultat sera ignoré."""
        if not self.occupe():
            return
        if self.tache.arret is not None:
            self.tache.arret.set()
        self.minuteur.stop()
        self.tache = None
        self._boutons(True)
        self.etat.setText("Requête annulée.")

    def _echec(self, message):
        self._liberer()
        self.etat.setText(f"Erreur : {message}")

    def _fin(self, hits):
        self._liberer()
        self.hits = hits
        self.btn_csv.setEnabled(bool(hits))
        self.etat.setText(f"{len(hits)} hit(s) en {int(time.time() - self.debut)} s"
                          if hits else "Aucun hit sous ce seuil.")
        self.table.setRowCount(len(hits))
        for i, h in enumerate(hits):
            valeurs = [h["accession"], h["titre"], f"{h['evalue']:.2g}",
                       f"{h['identite']:.1f}", f"{h['couverture']:.1f}", f"{h['score']}"]
            for j, v in enumerate(valeurs):
                self.table.setItem(i, j, QTableWidgetItem(v))
        self.table.resizeColumnsToContents()
        if hits:
            self.table.selectRow(0)

    def montrer(self):
        lignes = self.table.selectionModel().selectedRows()
        if lignes and lignes[0].row() < len(self.hits):
            self.detail.setPlainText(_texte_alignement(self.hits[lignes[0].row()]))

    def charger_hit(self):
        lignes = self.table.selectionModel().selectedRows()
        if not lignes or lignes[0].row() >= len(self.hits):
            message(self, "BLAST", "Sélectionne d'abord un hit.")
            return
        if self.occupe():
            return
        email = self.fenetre.email_ncbi(self)
        if not email:
            return
        accession = self.hits[lignes[0].row()]["accession"]
        self.hit = accession, self.cible_hit.currentText()
        self.etat.setText(f"Téléchargement de {accession}…")
        self._demarrer(_telecharger, (accession, email, _base_ncbi(self.programme_calcule)),
                       self._hit_charge, self._echec)

    def _hit_charge(self, chemin):
        self._liberer()
        accession, cible = self.hit
        role = cible if cible in ROLES else None
        self.fenetre.charger_chemin(role, str(chemin), f"BLAST ({self.programme_calcule}), NCBI {accession}")
        self.etat.setText(f"{accession} : dans la liste" + (f", utilisée comme {role}" if role else ""))

    def attendre(self):
        self._arreter()

    def _arreter(self):
        """Fin de l'application : demande l'arrêt de toutes les tâches et les attend
        (sans terminate(), qui fige Python s'il tue un thread tenant le GIL)."""
        for tache in self.en_vol:
            if tache.arret is not None:
                tache.arret.set()
        for tache in list(self.en_vol):
            tache.wait((DELAI_RESEAU + 5) * 1000)

    def demander_fermeture(self, en_quittant=False):
        """'annuler', 'fond' ou 'rester' (méthode séparée pour les tests). En quittant
        l'application, l'arrière-plan n'a plus de sens : annuler et quitter, ou rester."""
        boite = QMessageBox(QMessageBox.Question, "BLAST en cours",
                            "Une requête BLAST est en cours.", parent=self)
        if en_quittant:
            boite.setInformativeText("Quitter Alignea annule la requête.")
            annuler = boite.addButton("Annuler la requête et quitter",
                                      QMessageBox.DestructiveRole)
            fond = None
            boite.setDefaultButton(boite.addButton("Ne pas quitter", QMessageBox.RejectRole))
        else:
            boite.setInformativeText("L'annuler, ou la laisser continuer en arrière-plan "
                                     "(rouvre Analyses > BLAST pour voir le résultat) ?")
            annuler = boite.addButton("Annuler la requête", QMessageBox.DestructiveRole)
            fond = boite.addButton("Continuer en arrière-plan", QMessageBox.AcceptRole)
            boite.addButton("Rester", QMessageBox.RejectRole)
            boite.setDefaultButton(fond)
        boite.setWindowModality(Qt.WindowModal)     # ne bloque que la fenêtre BLAST
        boite.exec()
        return {annuler: "annuler", fond: "fond"}.get(boite.clickedButton(), "rester")

    def done(self, resultat):
        if self.occupe():
            choix = self.demander_fermeture()
            if choix == "rester":
                return
            if choix == "annuler":
                self.annuler()
        super().done(resultat)


class BlastMixin:
    def ouvrir_blast(self):
        return unique(self, "_blast", DialogueBlast)
