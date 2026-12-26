"""Alignea est une boîte à outils : aucun vocabulaire scolaire dans ce que l'utilisateur peut lire."""
import ast
import re
from pathlib import Path

import pytest

RACINE = Path(__file__).parent.parent
SCOLAIRE = re.compile(r"(?<!en )\bcours\b(?! d)|(?-i:\bT[PD]s?\b)|exercice|scolaire|\bélève|étudiant|pédagog|didacti|enseign|"
                      r"\bexamen|\bleçon|\bcourses?\b|student|teach|homework|classroom|exercise", re.IGNORECASE)
# noms internes jamais affichés : clés des sessions et des réglages, attributs
INTERNES = {"cours", "_cours", "pedagogie"}
CODE = [*RACINE.glob("core/*.py"), *RACINE.glob("gui/*.py"), *RACINE.glob("bot/*.py"),
        RACINE / "alignea_cli.py", RACINE / "main.py"]


def textes(chemin):
    """Chaînes du programme, sans les docstrings."""
    arbre = ast.parse(chemin.read_text(encoding="utf-8"))
    docs = {id(n.value) for n in ast.walk(arbre) if isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant)}
    return [n.value for n in ast.walk(arbre)
            if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in docs]


def test_le_motif_reconnait_ce_qu_il_doit():
    for texte in ("Cas de TP : x", "comme dans le cours", "Exercices", "outils du cours", "a course"):
        assert SCOLAIRE.search(texte), texte
    for texte in ("Calcul en cours…", "en cours d'exécution", "HTTP", "<td>", "of course_id"):
        assert not SCOLAIRE.search(texte), texte


def test_programme():
    assert len(CODE) > 40
    trouves = [(c.name, t) for c in CODE for t in textes(c) if t not in INTERNES and SCOLAIRE.search(t)]
    assert trouves == []


@pytest.mark.parametrize("nom", ["README.md", "README.en.md", "CHANGELOG.md", "docs/windows.md"])
def test_documentation(nom):
    lignes = (RACINE / nom).read_text(encoding="utf-8").splitlines()
    assert [ligne for ligne in lignes if SCOLAIRE.search(ligne)] == []


def test_aide_de_la_ligne_de_commande(capsys):
    from alignea_cli import main
    for commande in ([], ["align"], ["orf"], ["motif"], ["evalue"], ["extraire"], ["fastq-clean"], ["n50"]):
        with pytest.raises(SystemExit):
            main([*commande, "-h"])
        aide = capsys.readouterr().out
        assert "usage" in aide and not SCOLAIRE.search(aide)
