import base64
import csv
import datetime
import io
import re
from html import unescape
from html.parser import HTMLParser

from core.alignement import aligner_complet
from core.annotation import chercher_orfs, profil_hydropathie
from core.comparaison import comparer
from core.exercice import Exercice
from core.motifs import chercher_motif
from core.pd import Probleme
from core.rapport import (rapport_html, table_alignement, table_blast, table_comparaison,
                          section_exercice, section_pd, section_regions, table_hydropathie, table_motifs,
                          table_orfs, vers_csv)
from core.regions import regions_communes
from core.version import VERSION


def _analyse(a="TTACGTT", b="GGACGGG", mode="local", id_a="a", id_b="b"):
    score, la, lb, pa, pb = aligner_complet(a, b, mode)
    return dict(id_a=id_a, seq_a=a, id_b=id_b, seq_b=b, mode=mode, bareme="ADN", score=score,
                ligne_a=la, ligne_b=lb, pos_a=pa, pos_b=pb)


def _relire(table):
    return list(csv.DictReader(io.StringIO(vers_csv(*table))))


def test_csv_alignement():
    ligne, = _relire(table_alignement(_analyse()))
    assert (ligne["score"], ligne["identite_pct"], ligne["colonnes"]) == ("3.0", "100.0", "3")
    assert (ligne["debut_a"], ligne["fin_a"]) == ("3", "5")     # base 1, fin incluse
    ligne, = _relire(table_alignement(_analyse("AAAA", "TTTT")))     # rien d'aligné
    assert ligne["debut_a"] == "" and ligne["colonnes"] == "0"


def test_csv_echappement():
    texte = vers_csv(["x", "y"], [['a,"b"\nc', "=1+1"], ["@x", "-"]])
    lignes = list(csv.reader(io.StringIO(texte)))
    assert lignes[1] == ['a,"b"\nc', "'=1+1"]       # guillemets relus, formule neutralisée
    assert lignes[2] == ["'@x", "-"]                # le brin « - » reste intact


def test_csv_des_autres_analyses():
    paire, = _relire(table_comparaison(comparer({"A": "ACGT", "B": "ACGA"})))
    assert paire["identite_pct"] == "75.0" and paire["similarite_pct"] == ""
    orf, = _relire(table_orfs("s", chercher_orfs("ATGAAATAA", 1, deux_brins=False)))
    assert (orf["debut"], orf["fin"], orf["proteine"]) == ("1", "9", "MK")
    motif = _relire(table_motifs("s", "C-x-C", chercher_motif("ACGCA", "C-x-C")))
    assert motif[0]["occurrence"] == "CGC"
    hydro = _relire(table_hydropathie("s", profil_hydropathie("IIIII", 3)))
    assert [h["position"] for h in hydro] == ["2", "3", "4"]
    hit, = _relire(table_blast([dict(accession="X1", titre="t", evalue=1e-5, identite=90.0,
                                     couverture=80.0, score=50, autre="ignoré")]))
    assert hit["accession"] == "X1" and float(hit["evalue"]) == 1e-5


class _Balises(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ouvertes, self.vues = [], []

    def handle_starttag(self, tag, attrs):
        self.vues.append((tag, dict(attrs)))
        if tag not in ("meta", "img", "hr"):
            self.ouvertes.append(tag)

    def handle_endtag(self, tag):
        assert self.ouvertes.pop() == tag


def test_rapport_complet_et_autonome():
    png = b"\x89PNG faux"
    html = rapport_html([("A", "a", "TTACGTT", "pb"), ("B", "b", "GGACGGG", "pb")], _analyse(),
                        [("Dotplot", "fenêtre 8", png)], datetime.datetime(2026, 12, 8, 14, 5))
    p = _Balises()
    p.feed(html)
    assert p.ouvertes == []                                          # balises équilibrées
    for attendu in (VERSION, "2026-12-08 14:05", "TTACGTT", "local", "A 3–5, B 3–5",
                    '<span class="i">ACG</span>', "fenêtre 8"):
        assert attendu in html
    sources = [a["src"] for t, a in p.vues if t == "img"]
    assert sources == ["data:image/png;base64," + base64.b64encode(png).decode()]
    assert not [t for t, _ in p.vues if t in ("script", "link")]


def test_rapport_echappe_les_identifiants():
    html = rapport_html([("A", "<script>x</script>", "ACGT", "pb")],
                        _analyse("ACGT", "ACGT", "global", "<b>a", "&b"),
                        [("<i>", "<u>", b"x")])
    assert "<script>" not in html and "<b>a" not in html and "<i>" not in html and "<u>" not in html


def test_rapport_sans_alignement():
    html = rapport_html([("A", "a", "ACGT", "pb")])
    assert "<h2>Alignement</h2>" not in html
    assert "Aucune région alignée" in rapport_html([], _analyse("AAAA", "TTTT"))


def test_rapport_alignement_multiple():
    html = rapport_html([], multiple=([("<a>", "AC-T"), ("b", "ACGT")], "MUSCLE 5.3"))
    p = _Balises()
    p.feed(html)
    assert p.ouvertes == [] and "<a>" not in html
    assert "<th>Outil</th><td>MUSCLE 5.3</td>" in html and "b    ACGT" in html


# ------------------------------------------------ v0.2 : sections pédagogiques et régions
def _texte(html):
    return re.sub(r"\s+", " ", unescape(re.sub(r"<[^>]+>", " ", html)))


def test_section_pd():
    p = Probleme("AG", "AC")                    # matrice posée à la main dans test_exercice.py
    html = section_pd(p)
    cellules = re.findall(r'<td class="(\w*)">(−?\d+)<', html)
    assert [v for _, v in cellules] == ["0", "−1", "−2", "−1", "1", "0", "−2", "0", "0"]
    assert [i for i, (classe, _) in enumerate(cellules) if classe == "ch"] == [0, 4, 8]
    assert "Départ : en global" in _texte(html) and "●" not in html
    page = rapport_html([("A", "a", "AG", "pb")], complements=[html])
    assert page.count("Programmation dynamique") == 1 and "http-equiv" not in page
    assert "aucun alignement local" in _texte(section_pd(Probleme("A", "C", "local")))


def test_section_exercice_ne_donne_pas_la_solution():
    e = Exercice(Probleme("AG", "AC"), "débutant", 3)
    e.ecrire((0, 1), 9)
    e.verifier_matrice()
    e.repondre(4, "<b>", "")
    html = section_exercice(e)
    assert re.findall(r'<td class="\w*">(−?\d*)<', html) == ["0", "9"] + [""] * 7
    assert "✗ erreur" in html and "n° 3" in html and "<b>" not in html
    assert "0 case sur 8" in _texte(html)


def test_section_regions():
    a = "TTTTTGGGGGCCCCC"                       # cas construit à la main dans test_regions.py
    regions = regions_communes(a, a, "AAGGGGGAA", 5)
    texte = _texte(section_regions(regions, {"A": "x<y", "B": "b", "C": "c"}, 5))
    assert "A, B et C 5 6–10 6–10 3–7 GGGGG" in texte and "A et B, segment absent de C 9 1–9 1–9 — TTTTTGGGG" in texte
    assert "A 6–10, B 6–10" in texte and "pas une contradiction" in texte
    assert "x<y" in texte and "au moins 5 lettres" in texte
    assert "2 autres régions" in _texte(section_regions(regions, dict(A="a", B="b", C="c"), 5, maximum=1))
    assert "Aucune région" in section_regions([], dict(A="a", B="b", C="c"), 5)
