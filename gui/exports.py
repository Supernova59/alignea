import datetime
import io
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFileDialog, QMessageBox

from core.alignement import type_sequence
from core.export import fasta_aligne
from core.rapport import rapport_html, section_pd, section_regions, table_alignement, vers_csv
from gui.dialogues import avertir, message


def choisir_sortie(parent, titre, filtre, extension):
    """Chemin choisi (extension ajoutée si elle manque), ou None."""
    chemin, _ = QFileDialog.getSaveFileName(parent, titre, "", filtre)
    if not chemin:
        return None
    if "." not in Path(chemin).name:
        chemin += extension
    return chemin


def ecrire(parent, fonction):
    """Exécute l'écriture ; message et False si elle est impossible (droits, format inconnu…)."""
    try:
        fonction()
        return True
    except (OSError, ValueError) as e:
        avertir(parent, "Export", f"Écriture impossible : {e}")
        return False


def exporter_csv(parent, table, barre=None):
    """Demande un fichier et y écrit `table` = (en-têtes, lignes)."""
    chemin = choisir_sortie(parent, "Exporter en CSV", "CSV (*.csv)", ".csv")
    if chemin and ecrire(parent, lambda: Path(chemin).write_text(
            vers_csv(*table), encoding="utf-8", newline="")) and barre is not None:
        barre.showMessage(f"CSV exporté : {chemin}", 5000)


def exporter_figure(parent, figure, titre, barre=None):
    chemin = choisir_sortie(parent, titre, "PNG (*.png);;SVG (*.svg)", ".png")
    if chemin and ecrire(parent, lambda: figure.savefig(
            chemin, dpi=200, bbox_inches="tight")) and barre is not None:
        barre.showMessage(f"Figure exportée : {chemin}", 5000)


def figure_png(figure):
    """Octets PNG d'une figure matplotlib."""
    tampon = io.BytesIO()
    figure.savefig(tampon, format="png", dpi=150, bbox_inches="tight")
    return tampon.getvalue()


def unite(seq):
    return "pb" if type_sequence(seq) == "nucleotide" else "aa"


class ExportMixin:
    def _resultat_multiple(self):
        """(alignement, outil) de l'onglet Alignement multiple, ou None."""
        page = getattr(getattr(self, "_outils", None), "_page_msa", None)
        return page.resultat if page is not None else None

    def exporter_dotplot(self):
        if self.contexte_dot is None:
            message(self, "Export", "Aucun dotplot à exporter.")
            return
        etendue = "entiere" if self.canvas.vue.entiere else self.demander_etendue()
        if etendue:
            exporter_figure(self, self.dot.figure_export(etendue == "zone"), "Exporter le dotplot", self.statusBar())

    def demander_etendue(self):
        """Dotplot zoomé : "zone", "entiere", ou None pour renoncer (méthode séparée pour les tests)."""
        boite = QMessageBox(QMessageBox.Question, "Exporter le dotplot", "Que faut-il exporter ?", parent=self)
        zone = boite.addButton("Zone affichée", QMessageBox.AcceptRole)
        entiere = boite.addButton("Vue entière", QMessageBox.AcceptRole)
        annuler = boite.addButton("Annuler", QMessageBox.RejectRole)
        boite.setDefaultButton(zone)
        boite.setEscapeButton(annuler)
        boite.setWindowModality(Qt.WindowModal)
        boite.exec()
        return {zone: "zone", entiere: "entiere"}.get(boite.clickedButton())

    def _exporter_texte(self, titre, filtre, extension, texte):
        chemin = choisir_sortie(self, titre, filtre, extension)
        if chemin and ecrire(self, lambda: Path(chemin).write_text(texte, encoding="utf-8")):
            self.statusBar().showMessage(f"Exporté : {chemin}", 5000)

    def exporter_texte(self):
        texte = self.sortie.toPlainText()
        if not texte:
            message(self, "Export", "Aucun alignement à exporter.")
            return
        self._exporter_texte("Exporter l'alignement", "Texte (*.txt)", ".txt", texte + "\n")

    def exporter_fasta(self):
        dernier = getattr(self, "dernier", None)
        if not dernier or not dernier[1]:
            message(self, "Export", "Aucun alignement à exporter.")
            return
        (id_a, id_b), la, lb = dernier
        self._exporter_texte("Exporter en FASTA aligné", "FASTA (*.fasta *.fa)", ".fasta",
                             fasta_aligne(id_a, la, id_b, lb))

    def exporter_alignement_csv(self):
        if self.analyse:
            exporter_csv(self, table_alignement(self.analyse), self.statusBar())

    def construire_rapport(self):
        """Rapport HTML du dernier alignement (sinon du dernier dotplot). Les figures et
        l'alignement multiple ne sont joints que s'ils portent sur les mêmes séquences : un résultat resté
        d'une analyse précédente serait trompeur."""
        source = self.analyse or self.contexte_dot
        multiple = self._resultat_multiple()
        if source is None:          # alignement multiple seul
            lignes = [(ident, seq.replace("-", "")) for ident, seq in multiple[0]]
            return rapport_html([(str(i), ident, seq, unite(seq))
                                 for i, (ident, seq) in enumerate(lignes, 1)],
                                date=datetime.datetime.now(), multiple=multiple)
        a, b = source["seq_a"], source["seq_b"]
        if multiple:
            alignees = {seq.replace("-", "").upper() for _, seq in multiple[0]}
            if not {a.upper(), b.upper()} <= alignees:
                multiple = None
        figures, complements = [], []
        cours = getattr(self, "_cours", None)
        p = cours.page_pd.probleme if cours is not None else None
        if p and (p.a, p.b) == (a.upper(), b.upper()):
            complements.append(section_pd(p, cours.page_pd.deroule.chemin))
        trio = getattr(self, "_trio", None)
        regions = trio.page_regions if trio is not None else None
        if regions and regions.regions and [s.upper() for s in regions.sequences[:2]] == [a.upper(), b.upper()]:
            complements.append(section_regions(regions.regions, regions.identifiants, regions.longueur_calculee))
            figures.append(("Carte des régions communes", "Hachures : régions communes à deux séquences seulement.",
                            figure_png(regions.figure)))
        dot = self.contexte_dot
        if dot and (dot["seq_a"], dot["seq_b"]) == (a, b):
            figures.append(("Dotplot", dot["legende"], figure_png(self.dot.figure_export())))
        outils = getattr(self, "_outils", None)
        hydro = getattr(outils, "hydropathie", None)
        if hydro and hydro["seq"].upper() in (a.upper(), b.upper()):
            figures.append(("Hydropathie (Kyte-Doolittle)", hydro["legende"],
                            figure_png(hydro["figure"])))
        return rapport_html([("A", source["id_a"], a, unite(a)), ("B", source["id_b"], b, unite(b))],
                            self.analyse, figures, datetime.datetime.now(), multiple, complements)

    def exporter_rapport(self):
        if not (self.analyse or self.contexte_dot or self._resultat_multiple()):
            message(self, "Export", "Lance d'abord un alignement ou un dotplot.")
            return
        chemin = choisir_sortie(self, "Exporter le rapport", "HTML (*.html)", ".html")
        if chemin and ecrire(self, lambda: Path(chemin).write_text(
                self.construire_rapport(), encoding="utf-8")):
            self.statusBar().showMessage(f"Rapport exporté : {chemin}", 5000)
