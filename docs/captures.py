"""Génère docs/screenshots/*.png sans écran : python docs/captures.py

HOME, XDG_CONFIG_HOME et NCBI_EMAIL sont neutralisés AVANT d'importer l'application, pour
que ni l'e-mail NCBI ni un chemin personnel n'apparaissent ; un contrôle le vérifie aussi."""
import os
import shutil
import sys
import tempfile
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
MAISON = tempfile.mkdtemp(prefix="alignea-captures-")
os.environ.update(HOME=MAISON, XDG_CONFIG_HOME=MAISON, QT_QPA_PLATFORM="offscreen")
os.environ.pop("NCBI_EMAIL", None)
sys.path.insert(0, str(RACINE))

from PySide6.QtCore import QSettings                                      # noqa: E402
from PySide6.QtWidgets import QApplication, QLabel, QLineEdit, QPlainTextEdit, QPushButton, QTextEdit  # noqa: E402

QSettings.setPath(QSettings.NativeFormat, QSettings.UserScope, MAISON)
app = QApplication([])
from gui.fenetre import Fenetre                                            # noqa: E402

SORTIE = RACINE / "docs" / "screenshots"
EX = RACINE / "exemples"


def attendre(objet):
    if objet.tache is not None:
        objet.tache.wait()
    for _ in range(5):
        app.processEvents()


def charger(f, role, nom):
    f.charger_chemin(role, str(EX / nom))
    lire(f)


def lire(f):
    """Attend la fin des lectures de fichiers en arrière-plan."""
    while f.imports.tache is not None:
        attendre(f.imports)


def capturer(fenetre, nom):
    for _ in range(5):
        app.processEvents()
    for w in fenetre.findChildren(QLineEdit):
        assert "@" not in w.text(), f"e-mail visible dans {nom}"
    for w in fenetre.findChildren(QLabel):
        assert "@" not in w.text() and "/home/" not in w.text(), f"donnée perso dans {nom}"
    for classe in (QPlainTextEdit, QTextEdit):
        for w in fenetre.findChildren(classe):
            assert "@" not in w.toPlainText(), f"e-mail visible dans {nom}"
    fenetre.grab().save(str(SORTIE / nom))
    print(nom)


def cliquer(page, texte):
    next(b for b in page.findChildren(QPushButton) if b.text().startswith(texte)).click()


def main():
    SORTIE.mkdir(parents=True, exist_ok=True)
    f = Fenetre()
    f.changer_theme("clair")
    f.resize(1100, 860)
    f.show()
    charger(f, "A", "trx_hp.fasta")
    charger(f, "B", "trx_sa.fasta")
    f.importer([str(EX / nom) for nom in ("tm.fasta", "orf.fasta", "contigs.fasta", "m1.fasta", "m2.fasta")])
    lire(f)
    f.definir_role("C", f.liste.entrees[2])
    f.panneau.dire("")
    f.tracer()
    attendre(f)
    f.lancer_alignement()
    attendre(f)
    capturer(f, "principale.png")
    f.changer_theme("sombre")
    capturer(f, "sombre.png")
    f.changer_theme("clair")

    f.panneau.modele.retirer(f.liste.entrees[3:])
    trio = f.ouvrir_trio()
    trio.resize(900, 640)
    trio.charger_fichier_c(str(EX / "tm.fasta"))
    lire(f)
    trio.comparer()
    attendre(trio)
    trio.onglets.setCurrentIndex(1)
    capturer(trio, "trio.png")

    # trois courtes séquences proches (exemples/t1 à t3) : la carte reste lisible
    charger(f, "A", "t1.fasta")
    charger(f, "B", "t2.fasta")
    trio.charger_fichier_c(str(EX / "t3.fasta"))
    lire(f)
    trio.comparer()
    attendre(trio)
    attendre(trio.page_regions)
    trio.onglets.setCurrentWidget(trio.page_regions)
    trio.page_regions.table.selectRow(1)
    capturer(trio, "regions.png")

    charger(f, "A", "tm.fasta")
    outils = f.ouvrir_analyse("hydropathie")
    outils.resize(820, 560)
    cliquer(outils.onglets.currentWidget(), "Tracer")
    capturer(outils, "hydropathie.png")

    cours = f.ouvrir_analyse("pd")
    cours.resize(980, 720)
    page = cours.page_pd
    page.definir_sequences("ACGTACG", "ACTACG")
    page.deroule.aller(page.deroule.debut_retour + 3)
    capturer(cours, "programmation-dynamique.png")


try:
    main()
finally:
    shutil.rmtree(MAISON, ignore_errors=True)
os._exit(0)
