"""Sessions : séquences, paramètres et fenêtres ouvertes, dans un fichier JSON versionné.
Logique pure, sans Qt. Ni l'e-mail NCBI ni aucun chemin de fichier n'y est enregistré."""
import json
import math

from core.fichiers import TAILLE_MAX, verifier_taille
from core.liste import verifier_dict
from core.pas_a_pas import probleme_depuis_dict
from core.version import VERSION

FORMAT = "alignea-session"
VERSION_FORMAT = 1
CLES = ("A", "B", "C")
MODES = ("global", "semi-global", "local")
NOMBRES = ("match", "mismatch", "ouverture", "extension")


def vers_json(sequences, parametres, fenetres):
    """sequences : {"A": (id, séquence) ou None, …} ; parametres : mode, match, mismatch,
    ouverture, extension, fenetre, seuil, complement_inverse, longueur_region (régions communes),
    programmation_dynamique (voir core.pas_a_pas.probleme_vers_dict), liste (voir core.liste) ;
    fenetres : {nom du dialogue: onglet actif ou None}, pour les fenêtres ouvertes."""
    return json.dumps({
        "format": FORMAT,
        "version": VERSION_FORMAT,
        "application": VERSION,
        "sequences": {cle: {"id": e[0], "sequence": e[1]} for cle, e in sequences.items() if e},
        "parametres": parametres,
        "fenetres": fenetres,
    }, ensure_ascii=False, indent=2) + "\n"


def _exiger(condition, quoi):
    if not condition:
        raise ValueError(f"session invalide : {quoi}")


def _entier(v):
    return isinstance(v, int) and not isinstance(v, bool)


def depuis_json(texte):
    """(sequences, parametres, fenetres) ; ValueError au message lisible si le contenu n'est
    pas une session valide. Les clés inconnues sont ignorées, les paramètres absents omis."""
    try:
        d = json.loads(texte)
    except (json.JSONDecodeError, RecursionError):
        raise ValueError("ce n'est pas un fichier JSON lisible")
    if not isinstance(d, dict) or d.get("format") != FORMAT:
        raise ValueError("ce fichier n'est pas une session Alignea")
    version = d.get("version")
    _exiger(_entier(version) and version >= 1, "numéro de version")
    if version > VERSION_FORMAT:
        raise ValueError(f"session de format {version}, plus récent que cette application "
                         f"(format {VERSION_FORMAT}) : mets Alignea à jour")
    brutes, p, fenetres = (d.get(k, {}) for k in ("sequences", "parametres", "fenetres"))
    _exiger(all(isinstance(x, dict) for x in (brutes, p, fenetres)), "structure")

    sequences = dict.fromkeys(CLES)
    for cle in CLES:
        e = brutes.get(cle)
        if e is None:
            continue
        _exiger(isinstance(e, dict) and isinstance(e.get("id"), str)
                and isinstance(e.get("sequence"), str) and e["sequence"], f"séquence {cle}")
        sequences[cle] = (e["id"], e["sequence"])

    parametres = {}
    if "mode" in p:
        _exiger(p["mode"] in MODES, "mode d'alignement")
        parametres["mode"] = p["mode"]
    for cle in NOMBRES:
        if cle in p:
            _exiger((_entier(p[cle]) or isinstance(p[cle], float)) and math.isfinite(p[cle]), cle)
            parametres[cle] = p[cle]
    for cle in ("fenetre", "seuil"):
        if cle in p:
            _exiger(_entier(p[cle]) and 1 <= p[cle] <= 200, cle)
            parametres[cle] = p[cle]
    if "complement_inverse" in p:
        _exiger(isinstance(p["complement_inverse"], bool), "complement_inverse")
        parametres["complement_inverse"] = p["complement_inverse"]
    # ajoutés par la v0.2 ; le format reste 1, car les versions précédentes ignorent ces clés
    if "longueur_region" in p:
        _exiger(_entier(p["longueur_region"]) and 2 <= p["longueur_region"] <= 200, "longueur_region")
        parametres["longueur_region"] = p["longueur_region"]
    probleme = p.get("programmation_dynamique")
    if probleme is None and isinstance(p.get("pedagogie"), dict):
        # essais de la v0.2 : l'exercice enregistré est ignoré, le problème est gardé
        probleme = p["pedagogie"].get("probleme")
    if probleme is not None:
        try:
            probleme_depuis_dict(probleme)
        except ValueError as e:
            raise ValueError(f"session invalide : programmation dynamique, {e}")
        parametres["programmation_dynamique"] = probleme
    # ajoutée par la v0.3 ; A, B et C restent dans `sequences`, que lisent les versions précédentes
    if "liste" in p:
        try:
            verifier_dict(p["liste"])
        except ValueError as e:
            raise ValueError(f"session invalide : {e}")
        parametres["liste"] = p["liste"]
    for nom, onglet in fenetres.items():
        _exiger(onglet is None or isinstance(onglet, str), f"fenêtre {nom}")
    return sequences, parametres, fenetres


def lire(chemin, taille_max=TAILLE_MAX):
    verifier_taille(chemin, taille_max)
    try:
        with open(chemin, encoding="utf-8") as f:
            return depuis_json(f.read())
    except UnicodeDecodeError:
        raise ValueError("ce n'est pas un fichier JSON lisible")


def ecrire(chemin, texte, taille_max=TAILLE_MAX):
    """Écrit une session ; ValueError si elle serait trop grosse pour être rouverte."""
    octets = texte.encode("utf-8")
    if len(octets) > taille_max:
        raise ValueError(f"session trop volumineuse ({len(octets) / 1024 ** 2:.0f} Mo, maximum "
                         f"{taille_max / 1024 ** 2:.0f} Mo) : retire des séquences de la liste")
    with open(chemin, "wb") as f:
        f.write(octets)
