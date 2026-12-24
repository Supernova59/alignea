"""Fichier > Ouvrir / Enregistrer une session (format : core/session.py)."""
from pathlib import Path

from PySide6.QtWidgets import QFileDialog

from core import session
from core.pas_a_pas import probleme_depuis_dict, probleme_vers_dict
from gui.dialogues import avertir, message, montrer_onglet, obtenir
from gui.didactique import DialogueCours
from gui.exports import choisir_sortie, ecrire

FILTRE = "Session Alignea (*.json)"


class SessionMixin:
    DIALOGUES_SESSION = ("trio", "blast", "outils", "cours", "demo")

    def _etat_session(self):
        trio = getattr(self, "_trio", None)
        sequences = dict(self.seqs, C=trio.seq_c if trio is not None else None)
        parametres = {"mode": self.mode.currentText(),
                      **{k: v.value() for k, v in self.params.items()},
                      "fenetre": self.spin.value(), "seuil": self.seuil.value(),
                      "complement_inverse": self.chk_rc.isChecked()}
        if trio is not None and trio.longueur_region:
            parametres["longueur_region"] = trio.longueur_region
        cours = getattr(self, "_cours", None)
        if cours is not None and cours.page_pd.probleme:
            parametres["programmation_dynamique"] = probleme_vers_dict(cours.page_pd.probleme)
        fenetres = {}
        for nom in self.DIALOGUES_SESSION:
            dialogue = getattr(self, f"_{nom}", None)
            if dialogue is not None and dialogue.isVisible():
                # les onglets du trio sont des résultats, recalculés à la demande
                onglets = getattr(dialogue, "onglets", None) if nom != "trio" else None
                fenetres[nom] = onglets.tabText(onglets.currentIndex()) if onglets else None
        return sequences, parametres, fenetres

    def enregistrer_session(self):
        chemin = choisir_sortie(self, "Enregistrer la session", FILTRE, ".json")
        if chemin and ecrire(self, lambda: Path(chemin).write_text(
                session.vers_json(*self._etat_session()), encoding="utf-8")):
            self.statusBar().showMessage(f"Session enregistrée : {chemin}", 5000)

    def ouvrir_session(self):
        chemin, _ = QFileDialog.getOpenFileName(self, "Ouvrir une session", "",
                                                FILTRE + ";;Tous (*)")
        if chemin:
            self.charger_session(chemin)

    def charger_session(self, chemin):
        if self._occupe:
            message(self, "Session", "Un calcul est en cours : attends qu'il se termine.")
            return False
        try:
            sequences, p, fenetres = session.lire(chemin)
        except (OSError, ValueError) as e:
            avertir(self, "Session", f"Lecture impossible : {e}")
            return False
        self._effacer_resultats()
        for cle in ("A", "B"):
            self.definir_sequence(cle, sequences[cle])
        # après les séquences : leur type (ADN/protéine) change la stringence par défaut
        if "mode" in p:
            self.mode.setCurrentText(p["mode"])
        for cle, spin in self.params.items():
            if cle in p:
                spin.setValue(p[cle])
        if "fenetre" in p:
            self.spin.setValue(p["fenetre"])
        if "seuil" in p:
            self.seuil.setValue(p["seuil"])
        if "complement_inverse" in p:
            self.chk_rc.setChecked(p["complement_inverse"])

        trio = getattr(self, "_trio", None)
        if trio is not None:
            trio.definir_c(None)
            trio.longueur_region = None
        if "programmation_dynamique" in p:
            obtenir(self, "_cours", DialogueCours).page_pd.definir_probleme(
                probleme_depuis_dict(p["programmation_dynamique"]))
        for nom in self.DIALOGUES_SESSION:
            if nom in fenetres or (nom == "trio" and sequences["C"]):
                dialogue = getattr(self, f"ouvrir_{nom}")()
                if nom == "trio":
                    dialogue.definir_c(sequences["C"])
                    dialogue.longueur_region = p.get("longueur_region")
                elif fenetres[nom] and hasattr(dialogue, "onglets"):
                    montrer_onglet(dialogue.onglets, fenetres[nom])
        self.statusBar().showMessage(f"Session ouverte : {chemin}", 5000)
        return True

    def _effacer_resultats(self):
        """Les résultats affichés ne correspondraient plus aux séquences chargées."""
        self.analyse = self.contexte_dot = self.dernier = None
        self.figure.clear()
        self.canvas.draw_idle()
        self.sortie.clear()
        self.etat_resultat.setText("aucun résultat")
        self.zone.setCurrentIndex(0)
        self.maj_etat()
