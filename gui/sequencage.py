from pathlib import Path

from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.figure import Figure
from PySide6.QtGui import QFontDatabase
from PySide6.QtWidgets import (QFileDialog, QHBoxLayout, QLabel, QLineEdit,
                               QPlainTextEdit, QPushButton, QSpinBox, QVBoxLayout, QWidget)

from core.fasta import lire_fasta
from core.fastq import (contenu_gc, lire_fastq, nettoyer, qualite_par_position,
                        statistiques_assemblage, vers_fastq)
from gui.dialogues import avertir, message
from gui.travailleur import Travailleur

_TACHES = []   # références gardées pour qu'un thread en cours ne soit pas détruit


def _resume(reads):
    bases = sum(len(r["seq"]) for r in reads)
    if not reads or not bases:
        return "0 read"
    qualite = sum(sum(r["qualites"]) for r in reads) / bases
    gc = sum(contenu_gc(r["seq"]) * len(r["seq"]) for r in reads) / bases
    return (f"{len(reads)} reads, {bases} bases, longueur moyenne {bases / len(reads):.1f}, "
            f"qualité moyenne Q{qualite:.1f}, GC {gc:.1f} %")


class PageSequencage(QWidget):
    def __init__(self, dialogue):
        super().__init__()
        self.dialogue = dialogue
        self.reads, self.propres, self.tache = [], [], None
        layout = QVBoxLayout(self)

        ligne = QHBoxLayout()
        self.btn_charger = QPushButton("Charger un FASTQ…")
        self.btn_charger.clicked.connect(self.charger)
        self.seuil = QSpinBox()
        self.seuil.setRange(0, 60)
        self.seuil.setValue(20)
        self.fenetre = QSpinBox()
        self.fenetre.setRange(1, 50)
        self.fenetre.setValue(4)
        self.longueur_min = QSpinBox()
        self.longueur_min.setRange(0, 1000)
        self.longueur_min.setValue(30)
        self.adaptateur = QLineEdit()
        self.adaptateur.setPlaceholderText("adaptateur (ex. AGATCGGAAGAGC)")
        self.btn_nettoyer = QPushButton("Nettoyer")
        self.btn_nettoyer.clicked.connect(self.nettoyer)
        self.btn_export = QPushButton("Exporter…")
        self.btn_export.clicked.connect(self.exporter)
        self.btn_n50 = QPushButton("N50 d'un FASTA…")
        self.btn_n50.clicked.connect(self.n50)
        for w in (self.btn_charger, QLabel("Q ≥"), self.seuil, QLabel("fenêtre"), self.fenetre,
                  QLabel("longueur min"), self.longueur_min, self.adaptateur,
                  self.btn_nettoyer, self.btn_export, self.btn_n50):
            ligne.addWidget(w)
        layout.addLayout(ligne)

        self.figure = Figure(figsize=(5, 2.6))
        self.canvas = FigureCanvasQTAgg(self.figure)
        layout.addWidget(self.canvas, 1)
        self.sortie = QPlainTextEdit()
        self.sortie.setReadOnly(True)
        self.sortie.setFont(QFontDatabase.systemFont(QFontDatabase.FixedFont))
        self.sortie.setMaximumHeight(150)
        layout.addWidget(self.sortie)

    # ---------- utilitaire de tâche en arrière-plan
    def _lancer(self, fonction, args, apres):
        if self.tache is not None and self.tache.isRunning():
            return
        self.sortie.setPlainText("Calcul en cours…")
        tache = Travailleur(fonction, *args)
        tache.termine.connect(lambda r: self._fin(tache, apres, r))
        tache.echec.connect(lambda m: self._echec(tache, m))
        self.tache = tache
        _TACHES.append(tache)
        tache.start()

    def _liberer(self, tache):
        tache.wait()
        if tache in _TACHES:
            _TACHES.remove(tache)

    def _fin(self, tache, apres, resultat):
        self._liberer(tache)
        apres(resultat)

    def _echec(self, tache, message):
        self._liberer(tache)
        self.sortie.setPlainText(f"Erreur : {message}")

    # ---------- FASTQ
    def charger(self):
        chemin, _ = QFileDialog.getOpenFileName(self, "FASTQ", "", "Tous (*)")
        if chemin:
            self._lancer(lire_fastq, (chemin,), self._charge)

    def _charge(self, reads):
        self.reads, self.propres = reads, []
        self._tracer()
        self.sortie.setPlainText("Avant nettoyage : " + _resume(reads))

    def nettoyer(self):
        if not self.reads:
            message(self, "Séquençage", "Charge d'abord un FASTQ.")
            return
        self._lancer(nettoyer, (self.reads, self.seuil.value(), self.fenetre.value(),
                                self.longueur_min.value(), self.adaptateur.text().strip()),
                     self._nettoye)

    def _nettoye(self, resultat):
        self.propres, st = resultat
        self._tracer()
        self.sortie.setPlainText("\n".join([
            "Avant : " + _resume(self.reads),
            "Après : " + _resume(self.propres),
            f"{st['tronques']} reads tronqués (qualité ou adaptateur), "
            f"{st['adaptateurs']} avec adaptateur, {st['trop_courts']} supprimés (trop courts)",
        ]))

    def _tracer(self):
        self.figure.clear()
        ax = self.figure.add_subplot(111)
        if self.reads:
            ax.plot(qualite_par_position(self.reads), label="avant")
        if self.propres:
            ax.plot(qualite_par_position(self.propres), label="après")
        ax.axhline(self.seuil.value(), linestyle="--", linewidth=0.8, color="#d6453d")
        ax.set_xlabel("position dans le read")
        ax.set_ylabel("qualité Phred moyenne")
        ax.legend()
        self.figure.tight_layout()
        self.canvas.draw()

    def exporter(self):
        if not self.propres:
            message(self, "Export", "Aucun read nettoyé à exporter.")
            return
        chemin, _ = QFileDialog.getSaveFileName(self, "Exporter le FASTQ nettoyé",
                                                "", "FASTQ (*.fastq *.fq)")
        if not chemin:
            return
        if "." not in Path(chemin).name:
            chemin += ".fastq"
        with open(chemin, "w", encoding="utf-8") as f:
            f.write(vers_fastq(self.propres))
        self.sortie.appendPlainText(f"Exporté : {chemin}")

    # ---------- assemblage
    def n50(self):
        chemin, _ = QFileDialog.getOpenFileName(self, "FASTA des contigs", "", "Tous (*)")
        if chemin:
            self._lancer(self._stats_fasta, (chemin,), self._affiche_n50)

    @staticmethod
    def _stats_fasta(chemin):
        return statistiques_assemblage([len(s) for _, s in lire_fasta(chemin)])

    def _affiche_n50(self, s):
        self.sortie.setPlainText(
            f"{s['contigs']} contigs, total {s['total']} pb, plus long {s['plus_long']}, "
            f"plus court {s['plus_court']}\nN50 = {s['N50']} pb    L50 = {s['L50']}")

    def attendre(self):
        if self.tache is not None and self.tache.isRunning():
            self.tache.wait(10000)


def page_sequencage(dialogue):
    return PageSequencage(dialogue)
