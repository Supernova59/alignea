"""Entrées du menu « Analyses » et leur cible (dialogue, onglet). Logique pure, sans Qt,
testée dans tests/test_menus.py. Les titres d'onglets doivent être ceux des dialogues
(gui/outils.py, gui/didactique.py)."""

# onglets de chaque dialogue à onglets, dans l'ordre des dialogues
ONGLETS = {
    "outils": ("Motifs (Prosite)", "Significativité", "Traduction / ORF", "Hydropathie",
               "Alignement multiple", "Recherche NCBI", "Phylogénie"),
    "cours": ("Programmation dynamique", "E-value / bit-score", "Barème ADN", "Séquençage"),
}
DIALOGUES = ("trio", "blast", "outils", "cours", "demo")

# groupes séparés par un séparateur ; (clé, libellé, dialogue, onglet ou None)
GROUPES = (
    (("trio", "&Comparer A/B/C…", "trio", None),
     ("blast", "&BLAST…", "blast", None),
     ("recherche_ncbi", "&Recherche NCBI…", "outils", "Recherche NCBI")),
    (("motifs", "&Motifs Prosite…", "outils", "Motifs (Prosite)"),
     ("orf", "&Traduction / ORF…", "outils", "Traduction / ORF"),
     ("hydropathie", "&Hydropathie…", "outils", "Hydropathie")),
    (("significativite", "&Significativité…", "outils", "Significativité"),
     ("msa", "Alignement m&ultiple…", "outils", "Alignement multiple"),
     ("phylogenie", "&Phylogénie…", "outils", "Phylogénie")),
    (("sequencage", "Sé&quençage (FASTQ / N50)…", "cours", "Séquençage"),),
    (("pd", "Programmation d&ynamique…", "cours", "Programmation dynamique"),
     ("evalue", "&E-value…", "cours", "E-value / bit-score"),
     ("bareme", "Barème &ADN…", "cours", "Barème ADN"),
     ("demo", "Scé&narios…", "demo", None)),
)


def entrees():
    """Toutes les entrées, dans l'ordre du menu."""
    return [e for groupe in GROUPES for e in groupe]


def cible(cle):
    """(dialogue, onglet) ouvert par l'entrée `cle` ; onglet vaut None sans onglets."""
    for c, _, dialogue, onglet in entrees():
        if c == cle:
            return dialogue, onglet
    raise ValueError(f"entrée de menu inconnue : {cle}")
