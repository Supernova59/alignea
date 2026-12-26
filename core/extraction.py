"""Extraire un morceau d'une séquence. Logique pure, sans Qt. Positions en base 1, bornes comprises, toujours comptées
sur la séquence d'origine, même pour un complément inverse. Une position impossible est refusée avec une explication,
jamais corrigée."""
import re
from dataclasses import dataclass

from core.alignement import type_sequence
from core.liste import UNITES, Entree
from core.sequences import complement_inverse


@dataclass
class Demande:
    """Morceau à proposer : séquence source et positions préremplies (None : à saisir)."""
    nom: str
    sequence: str
    debut: int = None
    fin: int = None
    inverse: bool = False
    note: str = ""          # d'où viennent les positions
    role: str = ""          # A, B ou C : le morceau y prendra la place de la séquence (après un refus de taille)
    choisie: bool = True    # cochée à l'ouverture, si plusieurs morceaux sont proposés


def lire_position(texte, quoi):
    """Nombre entier saisi (« 1 200 » est accepté) ; ValueError expliquée sinon."""
    propre = re.sub(r"\s", "", texte)
    if not propre:
        raise ValueError(f"indique la position de {quoi}")
    if not re.fullmatch(r"[+-]?[0-9]+", propre):
        raise ValueError(f"la position de {quoi} doit être un nombre entier, pas « {texte.strip()} »")
    return int(propre)


def verifier(sequence, debut, fin, inverse=False):
    """ValueError expliquée si ce morceau n'existe pas."""
    n = len(sequence)
    unite = UNITES[type_sequence(sequence)]
    for quoi, position in (("début", debut), ("fin", fin)):
        if position < 1:
            raise ValueError(f"{quoi} {position} impossible : la première position est 1")
        if position > n:
            raise ValueError(f"{quoi} {position} impossible : la séquence s'arrête à {n} ({n} {unite})")
    if debut > fin:
        raise ValueError(f"le début ({debut}) est après la fin ({fin})"
                         + (" ; pour l'autre brin, garde début ≤ fin et demande le complément inverse"
                            if unite == "pb" else ""))
    if inverse and unite != "pb":
        raise ValueError("le complément inverse n'existe que pour l'ADN")


def nom_morceau(nom, debut, fin, inverse=False):
    return f"{nom}_{debut}-{fin}" + ("_rc" if inverse else "")


def extraire(nom, sequence, debut, fin, inverse=False):
    """Entree prête à rejoindre la liste. La séquence donnée n'est pas modifiée."""
    verifier(sequence, debut, fin, inverse)
    morceau = sequence[debut - 1:fin]
    origine = f"morceau de {nom}, positions {debut} à {fin}"
    if inverse:
        morceau, origine = complement_inverse(morceau), origine + ", complément inverse"
    return Entree(nom_morceau(nom, debut, fin, inverse), morceau, origine)


def apercu(sequence, bout=20):
    """Premières et dernières lettres ; la séquence entière si elle est courte."""
    if len(sequence) <= 2 * bout:
        return sequence
    return f"{sequence[:bout]} … {sequence[-bout:]}"


def remarque_type(sequence, morceau):
    """L'application devine ADN ou protéine d'après les lettres : prévenir si le morceau change de type."""
    if type_sequence(sequence) == type_sequence(morceau):
        return ""
    return "Ce morceau de protéine n'a que des lettres A, C, G, T, U ou N : il sera traité comme de l'ADN."
