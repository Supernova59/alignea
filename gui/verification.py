"""Auto-vérification du démarrage : `Alignea.exe --auto-verification rapport.txt`.

Une application Windows sans console n'affiche rien quand elle échoue au démarrage ;
cette option ouvre la fenêtre, exerce les briques les plus fragiles une fois empaquetées
(données de Biopython, backend matplotlib Qt, plugins Qt, exemples embarqués), écrit un
rapport puis quitte. Le rapport se termine par « RESULTAT OK » ou « RESULTAT ECHEC »."""
import platform
import sys
import tempfile
import traceback
from pathlib import Path

OPTION = "--auto-verification"


def fichier_rapport(argv):
    """Chemin donné après --auto-verification, ou None si l'option est absente."""
    if OPTION not in argv:
        return None
    i = argv.index(OPTION)
    if i + 1 >= len(argv) or argv[i + 1].startswith("-"):
        raise SystemExit(f"{OPTION} attend un chemin de fichier")
    return Path(argv[i + 1])


def verifier(fenetre, rapport):
    """Exécute les vérifications sur la fenêtre principale et écrit le rapport ;
    renvoie True si tout a réussi."""
    from PySide6.QtGui import QGuiApplication
    from core.alignement import aligner_complet
    from core.chemins import (dossier_application, dossier_cache, dossiers_outils,
                              icone_application)
    from core.dotplot import dotplot, tracer_dotplot
    from core.genbank import lire_sequences
    from core.msa import aligner_multiple, decrire_programme, trouver_programme

    lignes = [f"Alignea - auto-vérification ({platform.platform()}, Python {sys.version.split()[0]})"]
    ok = True

    def etape(nom, fonction):
        nonlocal ok
        try:
            lignes.append(f"[ok]    {nom} : {fonction()}")
        except Exception:
            ok = False
            lignes.append(f"[ECHEC] {nom}\n{traceback.format_exc()}")

    etape("plugin Qt", QGuiApplication.platformName)
    etape("empaquetée", lambda: bool(getattr(sys, "frozen", False)))
    etape("dossier de l'application", dossier_application)
    etape("dossier de cache", dossier_cache)

    def icone():
        from PySide6.QtWidgets import QApplication
        if QApplication.instance().windowIcon().isNull():
            raise FileNotFoundError(f"icône absente ou illisible : {icone_application()}")
        return icone_application().name
    etape("icône des fenêtres", icone)
    etape("alignement multiple", lambda: trouver_programme() or "absent (facultatif : tools/)")
    exemples = dossier_application() / "exemples" / "trx2.fasta"
    sequences = []
    etape("exemples embarqués", lambda: sequences.extend(lire_sequences(str(exemples)))
          or f"{len(sequences)} séquences dans {exemples.name}")

    def alignement():
        (_, a), (_, b) = sequences[:2]
        score, la, _, _, _ = aligner_complet(a, b, "global", 1, -1, -10, -1, "BLOSUM62")
        return f"score {score} (BLOSUM62 lue dans les données de Biopython)"
    etape("alignement", alignement)

    def muscle():
        programme = next((d / "muscle.exe" for d in dossiers_outils()
                          if (d / "muscle.exe").is_file()), None)
        if programme is None:
            if sys.platform == "win32" and getattr(sys, "frozen", False):
                raise FileNotFoundError("muscle.exe absent de tools/")
            return "absent (livré avec l'application Windows)"
        n = len(aligner_multiple(sequences[:2], str(programme))[0][1])
        return f"{decrire_programme(str(programme))}, {n} colonnes"
    etape("MUSCLE inclus", muscle)

    def processus():
        import os
        from core.processus import executer_isole
        if executer_isole(os.getpid) == os.getpid():
            raise RuntimeError("le calcul n'a pas eu lieu dans un autre processus")
        return "calcul dans un processus séparé"
    etape("processus de calcul", processus)

    def figure():
        (na, a), (nb, b) = sequences[:2]
        fenetre.figure.clear()
        tracer_dotplot(dotplot(a, b, 11, 6), fenetre.figure.add_subplot(111), na, nb)
        fenetre.canvas.draw()
        chemin = Path(tempfile.gettempdir()) / "alignea-verification.png"
        fenetre.figure.savefig(chemin)
        return f"dotplot dessiné et exporté ({chemin.stat().st_size} octets)"
    etape("dotplot matplotlib (qtagg)", figure)

    def pedagogie():
        page = fenetre.ouvrir_analyse("pd").page_pd
        try:
            page.definir_sequences("AG", "AC")
            etapes = 0
            while page.b_suivant.isEnabled():
                page.b_suivant.click()
                etapes += 1
            page.exercer.setChecked(True)
            page.table.item(0, 1).setText("0")       # erreur volontaire
            page.b_verifier.click()
            if "Erreur probable" not in page.texte.toPlainText():
                raise RuntimeError("erreur non expliquée : " + page.texte.toPlainText())
            for i, j in page.probleme.cases():
                page.table.item(i, j).setText(str(page.probleme.matrice[i][j]))
            page.b_verifier.click()
            if not page.bilan.text().startswith("Bravo"):
                raise RuntimeError("matrice juste refusée : " + page.bilan.text())
            return f"traceback en {etapes} étapes, exercice corrigé"
        finally:
            fenetre._cours.close()
    etape("mode pédagogique", pedagogie)

    def xml_securise():
        import defusedxml
        from defusedxml import ElementTree    # noqa: F401
        from core import blast
        if blast._xml_sur is None:
            raise ImportError("core.blast n'utilise pas defusedxml (repli sans defusedxml)")
        return f"defusedxml {defusedxml.__version__} utilisé pour le XML BLAST"
    etape("defusedxml", xml_securise)

    def entrez():
        import Bio.Entrez
        dtd = Path(Bio.Entrez.__file__).parent / "DTDs"
        n = len(list(dtd.glob("*.dtd")))
        if not n:
            raise FileNotFoundError(f"aucune DTD dans {dtd}")
        return f"{n} DTD Entrez présentes"
    etape("données Entrez", entrez)

    lignes.append("RESULTAT " + ("OK" if ok else "ECHEC"))
    Path(rapport).write_text("\n".join(lignes) + "\n", encoding="utf-8")
    return ok
