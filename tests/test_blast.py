import io
import pytest
from core import blast


def _hsp(qf, qt, hf, ht, ident, alen, ev, bits=100.0, score=200, qseq="MSHY", hseq="MSHY", mid="MSHY"):
    return (f"<Hsp><Hsp_num>1</Hsp_num><Hsp_bit-score>{bits}</Hsp_bit-score><Hsp_score>{score}</Hsp_score>"
            f"<Hsp_evalue>{ev}</Hsp_evalue><Hsp_query-from>{qf}</Hsp_query-from><Hsp_query-to>{qt}</Hsp_query-to>"
            f"<Hsp_hit-from>{hf}</Hsp_hit-from><Hsp_hit-to>{ht}</Hsp_hit-to><Hsp_query-frame>0</Hsp_query-frame>"
            f"<Hsp_hit-frame>0</Hsp_hit-frame><Hsp_identity>{ident}</Hsp_identity>"
            f"<Hsp_positive>{ident}</Hsp_positive><Hsp_gaps>0</Hsp_gaps><Hsp_align-len>{alen}</Hsp_align-len>"
            f"<Hsp_qseq>{qseq}</Hsp_qseq><Hsp_hseq>{hseq}</Hsp_hseq><Hsp_midline>{mid}</Hsp_midline></Hsp>")


def _hit(num, acc, titre, longueur, hsp):
    return (f"<Hit><Hit_num>{num}</Hit_num><Hit_id>{acc}</Hit_id><Hit_def>{titre}</Hit_def>"
            f"<Hit_accession>{acc}</Hit_accession><Hit_len>{longueur}</Hit_len><Hit_hsps>{hsp}</Hit_hsps></Hit>")


def _xml(hits=""):
    return ('<?xml version="1.0"?><BlastOutput><BlastOutput_program>blastp</BlastOutput_program>'
            '<BlastOutput_query-ID>Query_1</BlastOutput_query-ID><BlastOutput_query-def>q</BlastOutput_query-def>'
            '<BlastOutput_query-len>100</BlastOutput_query-len><BlastOutput_param><Parameters>'
            '<Parameters_expect>0.01</Parameters_expect></Parameters></BlastOutput_param>'
            '<BlastOutput_iterations><Iteration><Iteration_iter-num>1</Iteration_iter-num>'
            f'<Iteration_hits>{hits}</Iteration_hits></Iteration></BlastOutput_iterations></BlastOutput>')


DEUX_HITS = (_hit(1, "P10599", "Thioredoxin", 105, _hsp(1, 100, 5, 104, 80, 100, "2.5e-60"))
             + _hit(2, "P0AA25", "Thioredoxin 1", 109, _hsp(20, 69, 10, 59, 25, 50, "1e-10", mid="MS Y")))


def test_analyser_deux_hits():
    h = blast.analyser_xml(io.StringIO(_xml(DEUX_HITS)))
    assert [x["accession"] for x in h] == ["P10599", "P0AA25"]
    assert h[0]["evalue"] == 2.5e-60 and h[0]["identite"] == 80.0 and h[0]["couverture"] == 100.0
    assert h[1]["couverture"] == 50.0 and h[1]["debut_cible"] == 10 and h[1]["fin_cible"] == 59
    assert h[1]["titre"] == "Thioredoxin 1" and h[1]["longueur"] == 109



def test_analyser_description_fusionnee():
    titre = ("Homo sapiens TXN mRNA &gt;gi|1894803099|ref|NM_001244938.2| "
             "Homo sapiens thioredoxin, transcript variant 2")
    h = blast.analyser_xml(io.StringIO(_xml(_hit(1, "NM_003329", titre, 500,
                                                 _hsp(1, 100, 1, 100, 100, 100, "0")))))
    assert h[0]["titre"] == "Homo sapiens TXN mRNA"

def test_analyser_maximum_et_vide():
    assert len(blast.analyser_xml(io.StringIO(_xml(DEUX_HITS)), maximum=1)) == 1
    assert blast.analyser_xml(io.StringIO(_xml())) == []


def test_xml_illisible():
    with pytest.raises(RuntimeError):
        blast.analyser_xml(io.StringIO("<html>erreur</html>"))


# extraits de vraies réponses du BLAST web (CMD=Put puis CMD=Get&FORMAT_OBJECT=SearchInfo)
SOUMISSION = """<input name="RID" value="GVJ9TJUE014" type="hidden" />
<!--QBlastInfoBegin
    RID = GVJ9TJUE014
    RTOE = 14
QBlastInfoEnd
-->"""
ETAT = """<!--
                QBlastInfoBegin
	                Status={}
                QBlastInfoEnd
                -->"""
PRET = ETAT.format("READY") + "\nQBlastInfoBegin\n\tThereAreHits=yes\nQBlastInfoEnd"


def test_analyser_soumission():
    assert blast.analyser_soumission(SOUMISSION) == ("GVJ9TJUE014", 14)
    assert blast.analyser_soumission("    RID = ABC123\n") == ("ABC123", 0)
    with pytest.raises(ValueError, match="Message ID#24 Error: Failed to read"):
        blast.analyser_soumission('<ul class="msg"><li class="error"><p class="error">'
                                  "Message ID#24 Error: Failed to read the Blast query</p>")
    with pytest.raises(RuntimeError):
        blast.analyser_soumission("<html>maintenance</html>")


def test_analyser_etat():
    assert blast.analyser_etat(ETAT.format("WAITING")) == "attente"
    assert blast.analyser_etat(PRET) == "pret"
    assert blast.analyser_etat(ETAT.format("READY") + "\n\tThereAreHits=no\n") == "vide"
    assert blast.analyser_etat(ETAT.format("READY")) == "vide"
    assert blast.analyser_etat(ETAT.format("FAILED")) == "echec"
    assert blast.analyser_etat(ETAT.format("UNKNOWN")) == "inconnu"
    assert blast.analyser_etat("<html>page inattendue</html>") == "inconnu"


def test_pauses():
    gen = blast.pauses(14)
    assert [next(gen) for _ in range(4)] == [20, 60, 60, 60]   # au plus 1 interrogation / min
    assert next(blast.pauses(45)) == 45
    assert next(blast.pauses(600)) == 60


def _faux_ncbi(monkeypatch, reponses):
    """Remplace le réseau par une liste de réponses ; renvoie (requêtes, pauses)."""
    requetes, attentes = [], []
    reponses = iter(reponses)

    def requete(parametres, envoyer=False):
        requetes.append((parametres, envoyer))
        return next(reponses)

    def patienter(secondes, annule, pas=0.5):
        attentes.append(secondes)
        if annule is not None and annule():
            raise blast.Annulation("annulée")

    monkeypatch.setattr(blast, "_requete", requete)
    monkeypatch.setattr(blast, "_patienter", patienter)
    return requetes, attentes


def test_lancer_blast_en_deux_temps(monkeypatch):
    requetes, attentes = _faux_ncbi(monkeypatch, [SOUMISSION, ETAT.format("WAITING"),
                                                  PRET, _xml(DEUX_HITS)])
    h = blast.lancer_blast("MSHY IELTEE\nNFES", programme="blastp", e_value=0.001, maximum=5)
    assert len(h) == 2 and h[0]["accession"] == "P10599"
    put, envoyer = requetes[0]
    assert envoyer and put["CMD"] == "Put" and put["PROGRAM"] == "blastp"
    assert put["DATABASE"] == "swissprot" and put["QUERY"] == "MSHYIELTEENFES"
    assert put["EXPECT"] == 0.001 and put["HITLIST_SIZE"] == 5
    assert [r[0].get("FORMAT_OBJECT") for r in requetes[1:3]] == ["SearchInfo"] * 2
    assert requetes[1][0]["RID"] == "GVJ9TJUE014"
    assert requetes[3][0]["FORMAT_TYPE"] == "XML"
    assert [a for a in attentes if a] == [20, 60]


def test_lancer_blast_sans_hit_ni_xml(monkeypatch):
    requetes, _ = _faux_ncbi(monkeypatch, [SOUMISSION, ETAT.format("READY")])
    assert blast.lancer_blast("MSHYIELTEENFES") == []
    assert len(requetes) == 2                       # pas de téléchargement du XML


def test_lancer_blast_echec_et_rid_inconnu(monkeypatch):
    for etat in ("FAILED", "UNKNOWN"):
        _faux_ncbi(monkeypatch, [SOUMISSION, ETAT.format(etat)])
        with pytest.raises(RuntimeError):
            blast.lancer_blast("MSHYIELTEENFES")


def test_lancer_blast_annulation(monkeypatch):
    drapeau = {"annule": False}
    reponses = iter([SOUMISSION, ETAT.format("WAITING"), ETAT.format("WAITING")])
    requetes = []

    def requete(parametres, envoyer=False):
        requetes.append(parametres)
        if len(requetes) == 2:
            drapeau["annule"] = True                 # l'utilisateur clique « Annuler »
        return next(reponses)

    monkeypatch.setattr(blast, "_requete", requete)
    monkeypatch.setattr(blast, "PREMIERE_ATTENTE", (0, 0))
    with pytest.raises(blast.Annulation):
        blast.lancer_blast("MSHYIELTEENFES", annule=lambda: drapeau["annule"])
    assert len(requetes) == 2                        # plus aucune interrogation après


def test_patienter_reagit_vite_a_l_annulation():
    import time
    debut = time.monotonic()
    with pytest.raises(blast.Annulation):
        blast._patienter(30, lambda: time.monotonic() - debut > 0.2, pas=0.05)
    assert time.monotonic() - debut < 1


def test_annulee_avant_soumission(monkeypatch):
    requetes, _ = _faux_ncbi(monkeypatch, [])
    with pytest.raises(blast.Annulation):
        blast.lancer_blast("MSHYIELTEENFES", annule=lambda: True)
    assert requetes == []


def test_lancer_blast_validations():
    cas = [("MSHYIELTEENFES", "blastz", None), ("MSHYIELTEENFES", "blastp", "nt"),
           ("MSHY", "blastp", None), ("ACGTACGTACGT", "blastp", None),
           ("MSHYIELTEENFES", "blastn", None), ("MSHYIELTEENFES", "blastx", None),
           ("ACGTACGTACGT", "tblastn", None), ("MSHYIELTEENFES", "tblastx", None),
           ("MSHYIELTEENFES", "tblastn", "swissprot")]
    for sequence, programme, base in cas:
        with pytest.raises(ValueError):
            blast.lancer_blast(sequence, programme, base)


def test_bases_par_defaut():
    assert blast.PROGRAMMES["blastn"] == ("refseq_rna", "refseq_genomic", "nt")
    assert blast.PROGRAMMES["blastp"][:2] == ("swissprot", "nr")


def test_lancer_tblastn_tblastx(monkeypatch):
    requetes, _ = _faux_ncbi(monkeypatch, [SOUMISSION, PRET, _xml(DEUX_HITS)] * 2)
    blast.lancer_blast("MSHYIELTEENFES", programme="tblastn")
    blast.lancer_blast("ACGTACGTACGTAA", programme="tblastx", base="nt")
    puts = [(r["PROGRAM"], r["DATABASE"], r["QUERY"]) for r, envoyer in requetes if envoyer]
    assert puts == [("tblastn", "refseq_rna", "MSHYIELTEENFES"),
                    ("tblastx", "nt", "ACGTACGTACGTAA")]
