from core.comparaison import comparer
from gui.scenarios import SCENARIOS


def test_scores_attendus_des_scenarios():
    for sc in SCENARIOS:
        if sc["action"] != "aligner":
            continue
        r = comparer({"A": sc["A"][1], "B": sc["B"][1]}, mode=sc["mode"], **sc["params"])[0]
        assert r["score"] == sc["score"], sc["titre"]


def test_scenarios_bien_formes():
    for sc in SCENARIOS:
        assert sc["mode"] in ("global", "semi-global", "local")
        assert sc["action"] in ("aligner", "dotplot", "choisir")
        assert set(sc["params"]) == {"match", "mismatch", "ouverture", "extension"}
        assert sc["attendu"]


def test_scenario_de_la_liste():
    """m1 et m2 de la liste sont les séquences du scénario 1, dont le score est annoncé."""
    sc = next(s for s in SCENARIOS if s["action"] == "choisir")
    un = SCENARIOS[0]
    assert un["A"] in sc["liste"] and un["B"] in sc["liste"] and str(un["score"]) in sc["attendu"]
    assert (sc["params"], sc["mode"]) == (un["params"], un["mode"])
    m1 = [s for nom, s in sc["liste"] if nom == "m1"]
    assert len(m1) == len(set(m1)) == 2 and "m1_2" in sc["attendu"]
