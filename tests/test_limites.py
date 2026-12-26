import pytest

from core import limites
from core.limites import a_raccourcir, evaluer, pire_paire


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
    # le dotplot conseillé n'est jamais refusé : depuis la v0.4, sa limite dépasse celle de l'alignement
    assert "dotplot" in evaluer(9000, 9000)[1] and limites.CELLULES_DOTPLOT > limites.CELLULES_REFUS


def test_refus_du_dotplot():
    assert limites.CELLULES_DOTPLOT == 20_000 * 20_000
    texte = limites.refus_dotplot(30_000, 20_000)
    assert "30000 × 20000" in texte and "20 000 × 20 000" in texte and "Extrais une région" in texte


def test_pire_paire():
    assert pire_paire([10, 500, 30]) == (30, 500)


@pytest.mark.parametrize("longueurs, maximum, attendu", [
    ((60_000, 20_000), 400_000_000, [True, False]), ((60_000, 20_001), 400_000_000, [True, True]),
    ((60_000, 20_000), 100_000_000, [True, True]), ((400_000, 2_000), 400_000_000, [True, False]),
    ((50, 10_001, 10_000), 100_000_000, [False, True, False])])
def test_sequences_a_raccourcir(longueurs, maximum, attendu):
    assert a_raccourcir(longueurs, maximum) == attendu
