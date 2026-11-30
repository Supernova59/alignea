import re

from core import version


def test_version_semantique():
    assert re.fullmatch(r"\d+\.\d+\.\d+", version.VERSION)
    assert version.version_tuple("0.1.0") == (0, 1, 0, 0)
    assert version.version_tuple("2.3") == (2, 3, 0, 0)


def test_mentions_et_licence():
    assert version.LICENCE == "GPL-3.0-or-later"
    assert version.DEPOT.startswith("https://github.com/")
    texte = " ".join(version.AVERTISSEMENTS)
    for mot in ("pédagogique", "premier ATG", "Jukes-Cantor", "horloge moléculaire", "télémétrie"):
        assert mot in texte
