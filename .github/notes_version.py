"""Extrait de CHANGELOG.md les notes d'un tag : python notes_version.py v0.1.2-rc1 notes.md

Vérifie d'abord que le tag correspond à core/version.py (v0.1.2 et v0.1.2-rc1 vont avec
VERSION = "0.1.2"). Section cherchée : [0.1.2-rc1], puis [0.1.2] ; une préversion peut se
contenter de [Unreleased]."""
import re
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent


def sections(changelog):
    """{titre entre crochets: contenu} des sections « ## [x] »."""
    morceaux = re.split(r"(?m)^## \[([^\]]+)\].*$", changelog)
    # les liens « [x]: https://… » de fin de fichier ne font pas partie des notes
    return {titre: re.sub(r"(?m)^\[[^\]]+\]: \S+\n?", "", texte).strip()
            for titre, texte in zip(morceaux[1::2], morceaux[2::2])}


def notes(tag, changelog, version):
    m = re.fullmatch(r"v(\d+\.\d+\.\d+)(.*)", tag)
    if not m:
        raise ValueError(f"tag inattendu : {tag} (attendu : v1.2.3 ou v1.2.3-rc1)")
    base, suffixe = m.groups()
    if base != version:
        raise ValueError(f"le tag {tag} ne correspond pas à VERSION = {version} (core/version.py)")
    trouvees = sections(changelog)
    for titre in [base + suffixe, base] + (["Unreleased"] if suffixe else []):
        if trouvees.get(titre):
            return trouvees[titre] + "\n"
    raise ValueError(f"aucune section [{base}] dans CHANGELOG.md")


if __name__ == "__main__":
    sys.path.insert(0, str(RACINE))
    from core.version import VERSION
    try:
        texte = notes(sys.argv[1], (RACINE / "CHANGELOG.md").read_text(encoding="utf-8"), VERSION)
    except ValueError as e:
        sys.exit(f"erreur : {e}")
    Path(sys.argv[2]).write_text(texte, encoding="utf-8")
