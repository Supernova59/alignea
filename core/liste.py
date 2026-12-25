"""Liste des séquences de l'application : ajout sans doublon, rôles A, B et C, retrait. Logique pure, sans Qt.

Règles :
- même nom et même séquence (majuscules et minuscules confondues) : la séquence n'est pas ajoutée une seconde fois ;
- même nom mais séquence différente : les deux sont gardées, la seconde devient « nom_2 » (sans espace, pour rester
  valable dans un FASTA ou un Newick) et `nom_lu` garde le nom d'origine. Si « nom_2 » est porté par une autre séquence
  de la liste ou du même import, où qu'elle soit dans le fichier, on prend le premier numéro libre ;
- A, B et C désignent des séquences de la liste ; une même séquence peut avoir plusieurs rôles."""
import hashlib
import os
import re
from collections import namedtuple
from dataclasses import dataclass

from core.alignement import type_sequence
from core.genbank import lire_sequences

ROLES = ("A", "B", "C")
SANS_NOM = "sans_nom"
INATTENDU = re.compile(r"[^A-Za-z*.\-]")
UNITES = {"nucleotide": "pb", "proteine": "aa"}
TYPES = {"nucleotide": "ADN", "proteine": "protéine"}


@dataclass(eq=False)
class Entree:
    """Séquence de la liste. Deux entrées ne sont égales que si c'est la même (comparaison d'identité)."""
    nom: str
    sequence: str
    origine: str = ""
    nom_lu: str = ""

    def __post_init__(self):
        self.nom_lu = self.nom_lu or self.nom
        # calculés ici, donc dans le thread qui lit le fichier
        self.type = type_sequence(self.sequence)
        self.empreinte = hashlib.blake2b(self.sequence.upper().encode(), digest_size=16).digest()

    @property
    def longueur(self):
        return f"{len(self.sequence)} {UNITES[self.type]}"

    @property
    def paire(self):
        """(identifiant, séquence), la forme attendue par les calculs."""
        return self.nom, self.sequence

    @property
    def cle(self):
        """Dit si un résultat porte bien sur cette séquence : même nom et même contenu."""
        return self.nom, self.empreinte

    @property
    def description(self):
        lignes = [self.nom, f"{self.longueur}, {TYPES[self.type]}"]
        if self.origine:
            lignes.append(f"Origine : {self.origine}")
        if self.nom != self.nom_lu:
            lignes.append(f"Nom d'origine : {self.nom_lu} (déjà pris par une séquence différente)")
        return "\n".join(lignes)


# entrees : celles de la liste qui correspondent à la demande, dans l'ordre, déjà présentes comprises
Bilan = namedtuple("Bilan", "entrees nouvelles renommees")
# entrees : Entree prêtes à ajouter ; refusees : [(nom, raison)] ; erreur : texte ou None
Lecture = namedtuple("Lecture", "chemin entrees refusees erreur")


def nature_melangee(entrees):
    """Y a-t-il à la fois de l'ADN et des protéines ?"""
    return len({e.type for e in entrees}) > 1


def preparer(paires, origine=""):
    """[(nom, séquence)] → (entrées, [(nom, raison)] des séquences inutilisables)."""
    entrees, refusees = [], []
    for nom, sequence in paires:
        nom = nom or SANS_NOM
        intrus = INATTENDU.search(sequence)
        if not sequence:
            refusees.append((nom, "séquence vide"))
        elif intrus:
            refusees.append((nom, f"caractère inattendu « {intrus.group()} »"))
        else:
            entrees.append(Entree(nom, sequence, origine))
    return entrees, refusees


def lire_fichier(chemin, origine=None):
    """Lecture d'un fichier FASTA, GenBank ou EMBL. Ne lève pas d'exception : voir Lecture.erreur."""
    nom = os.path.basename(chemin)
    entrees, refusees, erreur = [], [], None
    try:
        entrees, refusees = preparer(lire_sequences(chemin), origine or f"fichier {nom}")
        if not entrees:
            erreur = ("aucune séquence utilisable : {} ({})".format(*refusees[0]) if refusees
                      else "aucune séquence trouvée")
    except UnicodeDecodeError:
        erreur = "ce n'est pas un fichier texte"
    except Exception as e:                      # Biopython explique en anglais, sur plusieurs paragraphes
        erreur = ("ce n'est pas un fichier FASTA, GenBank ou EMBL" if "FASTA file" in str(e)
                  else str(e).split("\n")[0])
    return Lecture(chemin, entrees, refusees, erreur)


def lire_fichiers(chemins, origine=None):
    return [lire_fichier(c, origine) for c in chemins]


class ListeSequences:
    def __init__(self):
        self.entrees = []
        self.roles = dict.fromkeys(ROLES)
        self._connues = {}          # (nom lu, empreinte) → entrée
        self._noms = {}             # nom affiché → entrée
        self._suffixes = {}         # nom lu → dernier numéro essayé

    def __len__(self):
        return len(self.entrees)

    # ------------------------------------------------ ajout et retrait
    def ajouter(self, entrees, reserves=()):
        """Ajoute des Entree à la fin de la liste ; voir Bilan. Un nom porté par une séquence de `entrees` n'est jamais
        attribué à une autre ; reserves : autres noms du même import (autres fichiers, séquences ignorées)."""
        entrees = list(entrees)
        reserves = {e.nom for e in entrees}.union(reserves)
        presentes, nouvelles, renommees = [], [], []
        for e in entrees:
            cle = (e.nom_lu, e.empreinte)
            deja = self._connues.get(cle)
            if deja is not None:
                presentes.append(deja)
                continue
            if e.nom in self._noms:
                e.nom = self._nom_libre(e.nom_lu, reserves)
                renommees.append(e)
            self._connues[cle] = self._noms[e.nom] = e
            self.entrees.append(e)
            nouvelles.append(e)
            presentes.append(e)
        return Bilan(list(dict.fromkeys(presentes)), nouvelles, renommees)

    def _nom_libre(self, nom, reserves):
        n = self._suffixes.get(nom, 1) + 1
        while f"{nom}_{n}" in self._noms or f"{nom}_{n}" in reserves:
            n += 1
        self._suffixes[nom] = n
        return f"{nom}_{n}"

    def retirer(self, entrees):
        """Retire des entrées et libère leurs rôles. À confirmer avant si utilisees() n'est pas vide."""
        partantes = set(entrees)
        self.entrees = [e for e in self.entrees if e not in partantes]
        for e in partantes:
            self._connues.pop((e.nom_lu, e.empreinte), None)
            self._noms.pop(e.nom, None)
            self._suffixes.pop(e.nom_lu, None)
        for role, e in self.roles.items():
            if e in partantes:
                self.roles[role] = None

    # ------------------------------------------------ rôles et recherche
    def definir(self, role, entree):
        """Donne le rôle A, B ou C à une entrée de la liste (None : rôle libre)."""
        if role not in ROLES:
            raise ValueError(f"rôle inconnu : {role}")
        if entree is not None and self._noms.get(entree.nom) is not entree:
            raise ValueError("cette séquence n'est pas dans la liste")
        self.roles[role] = entree

    def roles_de(self, entree):
        return [r for r in ROLES if self.roles[r] is entree]

    def utilisees(self, entrees):
        """[(rôle, entrée)] des entrées qui servent de A, B ou C."""
        concernees = set(entrees)
        return [(r, e) for r, e in self.roles.items() if e in concernees]

    def trouver(self, nom):
        """Entrée de ce nom affiché, ou None."""
        return self._noms.get(nom)

    # ------------------------------------------------ sessions
    def vers_dict(self):
        """Contenu enregistré dans une session (core/session.py)."""
        rangs = {e: i for i, e in enumerate(self.entrees)}
        return {"sequences": [{"nom": e.nom, "nom_lu": e.nom_lu, "origine": e.origine, "sequence": e.sequence}
                              for e in self.entrees],
                "roles": {r: rangs[e] for r, e in self.roles.items() if e is not None}}


def verifier_dict(d):
    """Lève ValueError si `d` n'a pas la forme donnée par ListeSequences.vers_dict."""
    valide = isinstance(d, dict) and isinstance(d.get("sequences"), list) and isinstance(d.get("roles", {}), dict)
    if valide:
        n = len(d["sequences"])
        valide = all(isinstance(e, dict) and all(isinstance(e.get(c, ""), str) for c in ("nom_lu", "origine"))
                     and all(isinstance(e.get(c), str) and e[c] for c in ("nom", "sequence"))
                     for e in d["sequences"]) and all(
            r in ROLES and isinstance(i, int) and not isinstance(i, bool) and 0 <= i < n
            for r, i in d.get("roles", {}).items())
    if not valide:
        raise ValueError("liste des séquences illisible")


def depuis_session(sequences, parametres):
    """ListeSequences d'une session lue par core.session. Avant la v0.3, une session ne contient que A, B et C."""
    liste = ListeSequences()
    d = parametres.get("liste")
    if d is None:
        reserves = {paire[0] for paire in sequences.values() if paire}
        for role in ROLES:
            if sequences.get(role):
                nom, sequence = sequences[role]
                liste.definir(role, liste.ajouter([Entree(nom or SANS_NOM, sequence, "session")], reserves).entrees[0])
        return liste
    # une par une : le rang d'une entrée reste celui de la session, même si le fichier contient un doublon
    reserves = {e["nom"] for e in d["sequences"]}
    placees = [liste.ajouter([Entree(e["nom"], e["sequence"], e.get("origine", ""), e.get("nom_lu", ""))],
                             reserves).entrees[0]
               for e in d["sequences"]]
    for role, i in d.get("roles", {}).items():
        liste.definir(role, placees[i])
    return liste
