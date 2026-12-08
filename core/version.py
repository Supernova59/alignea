"""Identité d'Alignea : une seule source pour la version (reprise par la fenêtre
« À propos », alignea.spec pour les propriétés d'Alignea.exe, et le bot Discord)."""
from urllib.parse import urlencode

NOM = "Alignea"
VERSION = "0.1.2"
LICENCE = "GPL-3.0-or-later"
DEPOT = "https://github.com/Supernova59/alignea"

AVERTISSEMENTS = (
    "Outil pédagogique et exploratoire, pas un outil de diagnostic.",
    "Méthodes simplifiées : ORF par premier ATG, E-value approchée (K et λ fixes), "
    "Jukes-Cantor sur ADN uniquement, UPGMA suppose une horloge moléculaire.",
    "Aucune télémétrie. Seuls NCBI (recherche, BLAST) et Discord (présence, si activée) "
    "sont contactés.",
)


def url_signalement():
    """Formulaire GitHub de signalement (.github/ISSUE_TEMPLATE/bug.yml), version pré-remplie."""
    return f"{DEPOT}/issues/new?" + urlencode({"template": "bug.yml", "version": VERSION})


def version_tuple(version=VERSION):
    """(majeur, mineur, correctif, 0) pour les propriétés de fichier Windows."""
    parties = [int(p) for p in version.split(".")]
    return tuple((parties + [0, 0, 0, 0])[:4])
