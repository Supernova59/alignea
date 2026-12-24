import re
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from core import version


def test_version_semantique():
    assert re.fullmatch(r"\d+\.\d+\.\d+", version.VERSION)
    assert version.version_tuple("0.1.0") == (0, 1, 0, 0)
    assert version.version_tuple("2.3") == (2, 3, 0, 0)


def test_mentions_et_licence():
    assert version.LICENCE == "GPL-3.0-or-later"
    assert version.DEPOT.startswith("https://github.com/")
    texte = " ".join(version.AVERTISSEMENTS)
    for mot in ("pas un outil de diagnostic", "premier ATG", "Jukes-Cantor", "horloge moléculaire", "télémétrie"):
        assert mot in texte


def test_url_signalement():
    url = version.url_signalement()
    assert url.startswith(version.DEPOT + "/issues/new?")
    # rien d'autre que le formulaire et la version
    champs = parse_qs(urlsplit(url).query)
    assert champs == {"template": ["bug.yml"], "version": [version.VERSION]}
    # GitHub pré-remplit d'après l'id du champ : les deux doivent rester d'accord
    formulaire = Path(__file__).parent.parent / ".github" / "ISSUE_TEMPLATE" / "bug.yml"
    assert "id: version\n" in formulaire.read_text(encoding="utf-8")
