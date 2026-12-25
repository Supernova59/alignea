"""Fichier > Ouvrir / Enregistrer une session (format : core/session.py)."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFileDialog, QMessageBox

from core import session
from core.liste import depuis_session
from core.pas_a_pas import probleme_depuis_dict, probleme_vers_dict
from gui.dialogues import avertir, message, montrer_onglet, obtenir
from gui.didactique import DialogueCours
from gui.exports import choisir_sortie
from gui.trio import DialogueTrio

FILTRE = "Session Alignea (*.json)"


def _lire(chemin):
    """(ListeSequences, paramètres, fenêtres) d'un fichier de session."""
    sequences, parametres, fenetres = session.lire(chemin)
    return depuis_session(sequences, parametres), parametres, fenetres


def _ecrire(chemin, *etat):
    session.ecrire(chemin, session.vers_json(*etat))


class SessionMixin:
    # noms écrits dans les fichiers de session depuis la v0.1.2 : ne pas les changer
    DIALOGUES_SESSION = ("trio", "blast", "outils", "cours", "demo")

    def _etat_session(self):
        trio = getattr(self, "_trio", None)
        sequences = self.seqs
        parametres = {"mode": self.mode.currentText(),
                      **{k: v.value() for k, v in self.params.items()},
                      "fenetre": self.spin.value(), "seuil": self.seuil.value(),
                      "complement_inverse": self.chk_rc.isChecked(),
                      "liste": self.liste.vers_dict()}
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
        if chemin:
            self.lancer("Enregistrement de la session", _ecrire,
                        lambda _: self.statusBar().showMessage(f"Session enregistrée : {chemin}", 5000),
                        chemin, *self._etat_session())

    def ouvrir_session(self):
        chemin, _ = QFileDialog.getOpenFileName(self, "Ouvrir une session", "",
                                                FILTRE + ";;Tous (*)")
        if chemin:
            self.ouvrir_fichier_session(chemin)

    def ouvrir_fichier_session(self, chemin):
        """Lecture en arrière-plan, puis confirmation si la liste contient déjà des séquences."""
        if self._session_impossible():
            return
        self.lancer("Ouverture de la session", _lire, lambda lue: self._remplacer_par(chemin, lue), chemin)

    def _remplacer_par(self, chemin, lue):
        if not len(self.liste) or self.confirmer_remplacement(len(self.liste)):
            self._appliquer_session(chemin, *lue)

    def confirmer_remplacement(self, n):
        """Méthode séparée pour les tests."""
        boite = QMessageBox(QMessageBox.Question, "Ouvrir une session",
                            f"La session remplace la liste actuelle ({n} séquence{'s' * (n > 1)}), A, B et C comprises.",
                            QMessageBox.Cancel, self)
        ouvrir = boite.addButton("Remplacer", QMessageBox.AcceptRole)
        boite.setDefaultButton(ouvrir)
        boite.setWindowModality(Qt.WindowModal)
        boite.exec()
        return boite.clickedButton() is ouvrir

    def _session_impossible(self):
        if self._occupe or self.imports.tache is not None:
            message(self, "Session", "Un calcul ou une lecture est en cours : attends la fin.")
            return True
        return False

    def charger_session(self, chemin):
        """Ouvre une session tout de suite et sans confirmation (auto-vérification, tests)."""
        if self._session_impossible():
            return False
        try:
            lue = _lire(chemin)
        except (OSError, ValueError) as e:
            avertir(self, "Session", f"Lecture impossible : {e}")
            return False
        self._appliquer_session(chemin, *lue)
        return True

    def _appliquer_session(self, chemin, liste, p, fenetres):
        self._effacer_resultats()
        self.panneau.recherche.clear()
        self.panneau.demander_role(None)
        self.panneau.modele.remplacer(liste)
        self.panneau.dire("")
        self._roles_modifies()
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
            trio.longueur_region = None
        if "programmation_dynamique" in p:
            obtenir(self, "_cours", DialogueCours).page_pd.definir_probleme(
                probleme_depuis_dict(p["programmation_dynamique"]))
        if "longueur_region" in p:
            obtenir(self, "_trio", DialogueTrio).longueur_region = p["longueur_region"]
        for nom in self.DIALOGUES_SESSION:
            # avant la v0.3, C n'était visible que dans la fenêtre de comparaison
            if nom in fenetres or (nom == "trio" and liste.roles["C"] and "liste" not in p):
                dialogue = getattr(self, f"ouvrir_{nom}")()
                if fenetres.get(nom) and hasattr(dialogue, "onglets"):
                    montrer_onglet(dialogue.onglets, fenetres[nom])
        self.statusBar().showMessage(f"Session ouverte : {chemin}", 5000)

    def _effacer_resultats(self):
        """Les résultats affichés ne correspondraient plus aux séquences chargées."""
        self.analyse = self.contexte_dot = self.dernier = None
        self.figure.clear()
        self.canvas.draw_idle()
        self.sortie.clear()
        self.etat_resultat.setText("aucun résultat")
        self.zone.setCurrentIndex(0)
        self.maj_etat()
