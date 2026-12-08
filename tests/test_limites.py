import pytest

from core import limites
from core.limites import evaluer, pire_paire


def test_seuils():
    assert limites.CELLULES_AVERTISSEMENT == 1e7 and limites.CELLULES_REFUS == 1e8


@pytest.mark.parametrize("a, b, attendu", [
    (0, 10, "ok"), (106, 104, "ok"), (2000, 5000, "ok"),        # 1e7 pile
    (2000, 5001, "avertir"), (10_000, 10_000, "avertir"),       # 1e8 pile
    (10_000, 10_001, "refuser"), (10 ** 6, 10 ** 6, "refuser"),
])
def test_evaluer(a, b, attendu):
    verdict, message = evaluer(a, b)
    assert verdict == attendu and bool(message) == (attendu != "ok")


def test_messages_proposent_une_issue():
    for texte in (evaluer(4000, 4000)[1], evaluer(20_000, 20_000)[1]):
        assert "local" in texte and "dotplot" in texte
    # entre la limite du dotplot et le refus : ne pas conseiller un dotplot qui serait refusé
    assert "dotplot" not in evaluer(9000, 9000)[1]


def test_pire_paire():
    assert pire_paire([10, 500, 30]) == (30, 500)
