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
        """Calcul, dessin, zoom, choix d'une diagonale sur le complément inverse, export et extraction."""
        from PySide6.QtWidgets import QApplication
        fenetre.definir_sequence("A", ("a", "CCCGATTACAGG"))
        fenetre.definir_sequence("B", ("b", "AATGTAATCA"))
        fenetre.spin.setValue(3)
        fenetre.seuil.setValue(3)
        fenetre.chk_rc.setChecked(True)
        fenetre.tracer()
        if not fenetre.tache.wait(60_000):
            raise RuntimeError("calcul trop long")
        QApplication.processEvents()
        fenetre.chk_rc.setChecked(False)
        canvas = fenetre.canvas
        canvas.zoomer(2)
        canvas.vue_entiere()
        if canvas.choisir(5, 3) != (4, 10, 2, 8):
            raise RuntimeError(f"diagonale inattendue : {canvas.diagonale}")
        canvas.redessiner()
        canvas.draw()
        chemin = Path(tempfile.gettempdir()) / "alignea-verification.png"
        fenetre.dot.figure_export().savefig(chemin)
        taille = chemin.stat().st_size
        chemin.unlink()
        fenetre.dot.extraire()
        fenetre._extraction.ajouter()
        morceaux = [e.paire for e in fenetre.panneau.selection()]
        if morceaux != [("a_4-10", "GATTACA"), ("b_3-9_rc", "GATTACA")]:
            raise RuntimeError(f"morceaux inattendus : {morceaux}")
        return f"dotplot dessiné, zoomé et exporté ({taille} octets), diagonale extraite"
    etape("dotplot et extraction", figure)

    def pas_a_pas():
        from core.pd import MODES, Probleme
        page = fenetre.ouvrir_analyse("pd").page_pd
        resume = []
        for mode in MODES:
            page.definir_probleme(Probleme("TTACG", "ACGCC", mode))
            d = page.deroule
            etapes = 0
            while d.b_suivant.isEnabled():
                d.b_suivant.click()
                etapes += 1
            la, lb = page.probleme.alignement(d.chemin)
            if la not in page.alignement.toPlainText() or lb not in page.alignement.toPlainText():
                raise RuntimeError(f"{mode} : alignement non reconstruit")
            resume.append(f"{mode} {etapes} étapes")
        return ", ".join(resume)
    etape("programmation dynamique pas à pas", pas_a_pas)

    def regions():
        from PySide6.QtWidgets import QApplication
        a, c = "TTTTTGGGGGCCCCC", "AAGGGGGAA"
        fenetre.definir_sequence("A", ("a", a))
        fenetre.definir_sequence("B", ("b", a))
        trio = fenetre.ouvrir_trio()
        try:
            trio.definir_c(("c", c))
            trio.longueur_region = 5
            trio.comparer()
            for objet in (lambda: trio, lambda: trio.page_regions):
                if not objet().tache.wait(60_000):
                    raise RuntimeError("calcul trop long")
                QApplication.processEvents()
            mots = [r["mot"] for r in trio.page_regions.regions]
            if mots != ["GGGGG", "TTTTTGGGG", "GGGGCCCCC"]:
                raise RuntimeError(f"régions inattendues : {mots}")
            trio.page_regions.canvas.draw()
            return "1 région commune aux trois, 2 communes à deux"
        finally:
            trio.close()
    etape("régions communes A/B/C", regions)

    def liste():
        """Fichier lu en arrière-plan, jamais de choix silencieux, choix, retrait, grande liste."""
        from PySide6.QtWidgets import QApplication
        from core.liste import Entree

        def lire(chemin, role):
            fenetre.charger_chemin(role, str(chemin))
            while fenetre.imports.tache is not None:
                if not fenetre.imports.tache.wait(60_000):
                    raise RuntimeError("lecture trop longue")
                QApplication.processEvents()
        fenetre.definir_role("C", None)
        lire(exemples, "C")
        if fenetre.seqs["C"] is not None:
            raise RuntimeError("une séquence a été choisie sans l'utilisateur")
        panneau = fenetre.panneau
        choisie = panneau.selection()
        panneau.utiliser("C")
        if len(choisie) != 1 or fenetre.liste.roles["C"] is not choisie[0]:
            raise RuntimeError("choix de C depuis la liste")
        avant = len(fenetre.liste)
        ajoutees = fenetre.ajouter_sequences([Entree(f"s{i}", "ACGT" * 5) for i in range(10_000)]).nouvelles
        panneau.recherche.setText("s9999")
        if panneau.filtre.rowCount() != 1:
            raise RuntimeError("recherche par nom")
        panneau.recherche.clear()
        fenetre.retirer_sequences([*ajoutees, choisie[0]])
        if len(fenetre.liste) != avant - 1 or fenetre.seqs["C"] is not None:
            raise RuntimeError("retrait")
        return f"{exemples.name} : {len(sequences)} séquences, choix, recherche et retrait parmi 10 000"
    etape("liste des séquences", liste)

    def session_et_rapport():
        from core import session
        from core.pd import Probleme
        page = fenetre._cours.page_pd
        page.definir_probleme(Probleme("ACGT", "AGT", "semi-global"))
        noms = [e.nom for e in fenetre.liste.entrees]
        chemin = Path(tempfile.gettempdir()) / "alignea-verification.json"
        chemin.write_text(session.vers_json(*fenetre._etat_session()), encoding="utf-8")
        try:
            page.definir_sequences("A", "A")
            if not fenetre.charger_session(str(chemin)) or page.probleme.a != "ACGT":
                raise RuntimeError("problème non retrouvé dans la session")
            if not noms or [e.nom for e in fenetre.liste.entrees] != noms:
                raise RuntimeError("liste non retrouvée dans la session")
        finally:
            chemin.unlink()
        html = page.rapport()
        if "Retour arrière, étape par étape" not in html:
            raise RuntimeError("rapport incomplet")
        return f"problème retrouvé, rapport de {len(html)} caractères"
    etape("session et rapport de programmation dynamique", session_et_rapport)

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
