"""Exports d'une analyse : tableaux CSV et rapport HTML autonome (logique pure, sans Qt ni
matplotlib : les figures arrivent déjà en PNG)."""
import base64
import csv
import io
from html import escape
from itertools import groupby

from core.comparaison import pourcentage_identite
from core.export import milieu_alignement
from core import pedagogie as pg
from core.msa import texte_alignement
from core.regions import CLES, EXPLICATION, NOMS, chevauchement, texte_positions
from core.version import DEPOT, NOM, VERSION


# ---------------------------------------------------------------- CSV
def _cellule(valeur):
    """Un identifiant commençant par = ou @ serait exécuté comme une formule par un tableur."""
    if isinstance(valeur, str) and valeur[:1] in ("=", "@"):
        return "'" + valeur
    return "" if valeur is None else valeur


def vers_csv(entetes, lignes):
    """CSV standard (virgule, point décimal) : lisible par pandas, R et les tableurs."""
    sortie = io.StringIO()
    redacteur = csv.writer(sortie, lineterminator="\n")
    redacteur.writerow(entetes)
    redacteur.writerows([_cellule(v) for v in ligne] for ligne in lignes)
    return sortie.getvalue()


def table_alignement(r):
    """(en-têtes, lignes) d'un alignement ; r : voir rapport_html."""
    (da, fa), (db, fb) = r["pos_a"], r["pos_b"]
    return (["id_a", "longueur_a", "id_b", "longueur_b", "mode", "bareme", "score",
             "identite_pct", "colonnes", "debut_a", "fin_a", "debut_b", "fin_b"],
            [[r["id_a"], len(r["seq_a"]), r["id_b"], len(r["seq_b"]), r["mode"], r["bareme"],
              r["score"], round(pourcentage_identite(r["ligne_a"], r["ligne_b"]), 2),
              len(r["ligne_a"])]
             + ([da + 1, fa, db + 1, fb] if r["ligne_a"] else [None] * 4)])


def table_comparaison(resultats):
    """(en-têtes, lignes) des paires de core.comparaison.comparer."""
    return (["a", "b", "score", "identite_pct", "similarite_pct", "colonnes", "bareme"],
            [[r["a"], r["b"], r["score"], round(r["identite"], 2),
              None if r["similarite"] is None else round(r["similarite"], 2),
              len(r["ligne_a"]), r["bareme"]] for r in resultats])


def table_orfs(ident, orfs):
    cles = ["brin", "cadre", "debut", "fin", "longueur_aa", "proteine"]
    return ["sequence"] + cles, [[ident] + [o[c] for c in cles] for o in orfs]


def table_motifs(ident, motif, trouves):
    cles = ["brin", "debut", "fin", "sequence"]
    return (["id", "motif", "brin", "debut", "fin", "occurrence"],
            [[ident, motif] + [t[c] for c in cles] for t in trouves])


def table_hydropathie(ident, profil):
    return ["sequence", "position", "score"], [[ident, p, round(s, 4)] for p, s in profil]


def table_blast(hits):
    cles = ["accession", "titre", "evalue", "identite", "couverture", "score"]
    return (["accession", "description", "evalue", "identite_pct", "couverture_pct", "score"],
            [[h[c] for c in cles] for h in hits])


# ---------------------------------------------------------------- rapport HTML
STYLE = """
:root{--fond:#fff;--texte:#1d1f23;--discret:#5f6670;--bord:#c9ced6;--id:#1f7a3a;--diff:#c0362f;--gap:#9a6200}
@media (prefers-color-scheme:dark){:root{--fond:#1f2125;--texte:#e6e8eb;--discret:#a2a8b1;--bord:#41454d;--id:#5fcf83;--diff:#ff8a82;--gap:#f0b44c}}
body{font:16px/1.5 system-ui,sans-serif;max-width:960px;margin:2rem auto;padding:0 1rem;background:var(--fond);color:var(--texte)}
table{border-collapse:collapse}th,td{border:1px solid var(--bord);padding:.3rem .7rem;text-align:left}
pre{font:14px/1.35 ui-monospace,Consolas,monospace;overflow-x:auto;border:1px solid var(--bord);padding:.8rem}
pre.seq{white-space:pre-wrap;overflow-wrap:anywhere}
.i{color:var(--id)}.d{color:var(--diff)}.g{color:var(--gap)}
img{max-width:100%;background:#fff}figure{margin:1rem 0}figcaption,footer{color:var(--discret);font-size:.9rem}
table.pd{margin-top:1rem}table.pd td,table.pd th{text-align:center;min-width:2.6rem}td.ch{outline:3px solid var(--id);outline-offset:-3px;font-weight:bold}
td .f{color:var(--discret);font-size:.75rem;display:block;line-height:1}td.faux{outline:3px solid var(--diff);outline-offset:-3px}
@media print{body{margin:0}pre{white-space:pre-wrap}}
"""


def _ligne_coloree(sequence, milieu):
    """Résidus regroupés par nature (i : identité, d : différence, g : gap)."""
    nature = lambda cm: "g" if cm[0] == "-" else "i" if cm[1] == "|" else "d"   # noqa: E731
    return "".join(f'<span class="{n}">{escape("".join(c for c, _ in groupe))}</span>'
                   for n, groupe in groupby(zip(sequence, milieu), nature))


def _alignement_html(la, lb, largeur=60):
    milieu = milieu_alignement(la, lb)
    blocs = []
    for i in range(0, len(la), largeur):
        a, m, b = la[i:i + largeur], milieu[i:i + largeur], lb[i:i + largeur]
        blocs.append(f"{_ligne_coloree(a, m)}\n{m}\n{_ligne_coloree(b, m)}")
    return "<pre>" + "\n\n".join(blocs) + "</pre>"


def _tableau(paires):
    return "<table>" + "".join(f"<tr><th>{escape(str(k))}</th><td>{escape(str(v))}</td></tr>"
                               for k, v in paires) + "</table>"


# ---------------------------------------------------------------- sections pédagogiques et régions
_FLECHES = {pg.DIAGONALE: "↖", pg.HAUT: "↑", pg.GAUCHE: "←"}


def _matrice_html(p, contenu):
    """contenu(i, j) : (valeur, texte sous la valeur, classe CSS)."""
    lignes = ["<tr><th></th>" + "".join(f"<th>{escape(pg.titre_colonne(p, j))}</th>"
                                       for j in range(len(p.a) + 1)) + "</tr>"]
    for i in range(len(p.b) + 1):
        cases = []
        for j in range(len(p.a) + 1):
            valeur, note, classe = contenu(i, j)
            cases.append(f'<td class="{classe}">{valeur}<span class="f">{note}</span></td>')
        lignes.append(f"<tr><th>{escape(pg.titre_ligne(p, i))}</th>{''.join(cases)}</tr>")
    return '<div style="overflow-x:auto"><table class="pd">' + "".join(lignes) + "</table></div>"


def _bareme_pd(p):
    return [("Mode", p.mode), ("Barème", f"match {p.match}, mismatch {p.mismatch}, indel {p.indel}")]


def _paragraphes(etapes):
    return "<ol>" + "".join(f"<li>{escape(e['texte']).replace(chr(10), '<br>')}</li>" for e in etapes) + "</ol>"


def section_pd(p, chemin=None):
    """Matrice complète, chemin, alignement, puis chaque calcul expliqué."""
    total = p.nombre_chemins
    chemin = (chemin or p.resultat["chemin"]) if total else []
    marquees = set(chemin)

    def contenu(i, j):
        fleches = "".join(_FLECHES.get(d, "") for d in p.origines(i, j))
        return pg.nombre(p.matrice[i][j]), fleches + (" •" if (i, j) in marquees else ""), (
            "ch" if (i, j) in marquees else "")
    morceaux = ["<h2>Programmation dynamique</h2>",
                _tableau([*_bareme_pd(p), ("Score", pg.nombre(p.resultat["score"])),
                          ("Chemins optimaux", total)]),
                _matrice_html(p, contenu),
                "<p>Les flèches indiquent d'où vient chaque valeur. Les cases marquées • et encadrées forment "
                "le chemin de l'alignement.</p>"]
    if chemin:
        morceaux.append(_alignement_html(*p.alignement(chemin)))
    morceaux += ["<details><summary>Remplissage de la matrice, case par case</summary>",
                 _paragraphes(pg.etapes_remplissage(p)), "</details>",
                 "<details open><summary>Retour arrière, étape par étape</summary>",
                 _paragraphes([{"texte": e["texte"].replace(" On passe à la case marquée ●.",
                                                            f" On passe à la case {pg.nom_case(p, *e['case'])}.")}
                               for e in pg.etapes_traceback(p, chemin or None)]), "</details>"]
    return "\n".join(morceaux)


def section_exercice(e):
    """Copie de l'étudiant et bilan. Les cases fausses sont signalées, pas corrigées."""
    p, etats = e.probleme, e.etats()
    signes = {pg.JUSTE: "✓", pg.FAUX: "✗ erreur", pg.REPORT: "↯ report"}

    def contenu(i, j):
        if not (i or j):
            return "0", "", ""
        case, valeur = (i, j), e.valeurs.get((i, j))
        note = "donnée" if case in e.donnees else signes.get(etats.get(case), "")
        return ("" if valeur is None else pg.nombre(valeur)), note, (
            "faux" if etats.get(case) in (pg.FAUX, pg.REPORT) else "")
    origine = [("Exercice", f"niveau {e.niveau}, n° {e.graine}")] if e.niveau else []
    reponses = []
    if e.score is not None:
        reponses.append(("Score donné", pg.nombre(e.score)))
    if e.ligne_a or e.ligne_b:
        reponses += [("Ligne A donnée", e.ligne_a), ("Ligne B donnée", e.ligne_b)]
    return "\n".join(["<h2>Exercice de programmation dynamique</h2>", _tableau(origine + _bareme_pd(p)),
                      _matrice_html(p, contenu), _tableau(reponses) if reponses else "",
                      "<h3>Bilan</h3>", f"<pre>{escape(chr(10).join(e.bilan()))}</pre>"])


def section_regions(regions, identifiants, longueur_min, maximum=200):
    """Critère et positions des régions communes de core.regions.regions_communes."""
    entetes = ["Commune à", "Longueur", *(f"Positions en {k}" for k in CLES), "Segment"]
    lignes = [[NOMS[r["categorie"]], r["longueur"],
               *(texte_positions(r["positions"][k]) for k in CLES), r["mot"]] for r in regions[:maximum]]
    return "\n".join([
        "<h2>Régions communes</h2>",
        "<p>" + " ; ".join(f"{k} : {escape(identifiants[k])}" for k in CLES) + "</p>",
        "<p>" + escape(EXPLICATION.format(n=longueur_min)).replace("\n", "<br>") + "</p>",
        f"<p>{escape(chevauchement(regions))}</p>" if chevauchement(regions) else "",
        '<div style="overflow-x:auto"><table><tr>' + "".join(f"<th>{h}</th>" for h in entetes) + "</tr>"
        + "".join("<tr>" + "".join(f"<td>{escape(str(v))}</td>" for v in x) + "</tr>" for x in lignes)
        + "</table></div>" if lignes else "<p>Aucune région commune de cette longueur.</p>",
        f"<p>{len(regions) - maximum} autres régions ne sont pas affichées (voir l'export CSV).</p>"
        if len(regions) > maximum else ""])


def rapport_html(sequences, alignement=None, figures=(), date=None, multiple=None,
                 complements=()):
    """Page HTML autonome (aucune ressource externe).
    sequences : [(nom, identifiant, séquence, unité)] ; date : datetime.
    alignement : dict id_a, seq_a, id_b, seq_b, mode, bareme, score, ligne_a, ligne_b,
    pos_a, pos_b (positions de core.alignement.aligner_complet), ou None.
    figures : [(titre, légende, octets PNG)].
    multiple : (alignement multiple, outil) de core.msa.aligner_et_decrire, ou None.
    complements : morceaux HTML déjà prêts (section_pd, section_exercice, section_regions)."""
    morceaux = [f"<h1>Rapport d'analyse {NOM}</h1>",
                _tableau([("Application", f"{NOM} {VERSION}")]
                         + ([("Date", date.strftime("%Y-%m-%d %H:%M"))] if date else [])),
                "<h2>Séquences</h2>"]
    for nom, ident, seq, unite in sequences:
        morceaux.append(f"<details><summary><b>{escape(nom)}</b> : {escape(ident)} "
                        f"({len(seq)} {escape(unite)})</summary>"
                        f'<pre class="seq">{escape(seq)}</pre></details>')
    if alignement:
        r = alignement
        la, lb = r["ligne_a"], r["ligne_b"]
        paires = [("Mode", r["mode"]), ("Barème", r["bareme"]), ("Score", f"{r['score']:g}"),
                  ("Identité", f"{pourcentage_identite(la, lb):.1f} % sur {len(la)} colonnes")]
        if r["mode"] == "local" and la:
            (da, fa), (db, fb) = r["pos_a"], r["pos_b"]
            paires.append(("Région alignée", f"A {da + 1}–{fa}, B {db + 1}–{fb}"))
        morceaux += ["<h2>Alignement</h2>",
                     f"<p>{escape(r['id_a'])} contre {escape(r['id_b'])}</p>", _tableau(paires),
                     _alignement_html(la, lb) if la else "<p>Aucune région alignée.</p>"]
    if multiple:
        lignes, outil = multiple
        morceaux += ["<h2>Alignement multiple</h2>", _tableau([("Outil", outil)]),
                     f"<pre>{escape(texte_alignement(lignes, outil))}</pre>"]
    morceaux += complements
    for titre, legende, png in figures:
        donnees = base64.b64encode(png).decode("ascii")
        morceaux.append(f"<h2>{escape(titre)}</h2><figure>"
                        f'<img alt="{escape(titre)}" src="data:image/png;base64,{donnees}">'
                        f"<figcaption>{escape(legende)}</figcaption></figure>")
    morceaux.append(f'<footer><hr><p>Produit par <a href="{DEPOT}">{NOM} {VERSION}</a>. '
                    "Outil pédagogique et exploratoire, pas un outil de diagnostic.</p></footer>")
    return ('<!doctype html>\n<html lang="fr"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width, initial-scale=1">'
            f"<title>Rapport {NOM}</title><style>{STYLE}</style></head><body>\n"
            + "\n".join(morceaux) + "\n</body></html>\n")
