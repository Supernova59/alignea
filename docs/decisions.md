# Choix de conception

- **Python + PySide6** : développement rapide, accès direct à Biopython, NumPy et matplotlib.
  Rust (PyO3) seulement si un goulot d'étranglement est mesuré.
- **Séparation `core/` et `gui/`** : la logique (parsing, alignement, dotplot) ne dépend
  pas de l'interface, elle est testable en ligne de commande avec pytest.
- **MVP** : charger deux FASTA, afficher un dotplot, aligner (global/local).
- **CI** : les tests de `core/` (`tests/`) tournent à chaque push. PySide6 n'est pas installé
  dans ce job, donc `core/` ne doit jamais importer `gui/` ni PySide6. Un second job lance l'interface
  sans écran (`tests_gui/`), et un troisième construit l'exe Windows sur chaque PR.
- **À prévoir** : cache local des requêtes NCBI.

## v0.2 : mode pédagogique
- **Un seul moteur** (`core/pd.py`) pour les trois modes ; `matrice_pd` garde ses résultats. Le mode
  semi-global rend gratuits les gaps des deux extrémités, comme l'alignement de la fenêtre principale.
- **Tous les chemins optimaux** : au plus 200 sont listés, mais leur nombre exact est toujours donné
  (compté par programmation dynamique, sans les parcourir). En local, un chemin s'arrête au premier 0.
- **Vérification indépendante** : les tests énumèrent tous les alignements de courtes séquences et les
  notent colonne par colonne ; Biopython sert de seconde référence pour les scores.
- **Exercice** (`core/exercice.py`) : tout chemin ou alignement optimal est accepté. Tolérances : en local,
  le 0 final peut manquer ; en semi-global, longer le bord est accepté.
- **Une erreur est expliquée, jamais corrigée d'office** : les causes sont annoncées « probables », la
  réponse n'apparaît que si l'étudiant la demande, et le bilan en tient compte.
- **Tirage reproductible** : niveau + numéro d'exercice, avec `random.random()` seulement, la seule méthode
  dont la suite est garantie d'une version de Python à l'autre.
- **Pas de dépendance ajoutée** : les tests d'interface utilisent `PySide6.QtTest`, pas pytest-qt.
- **Rien par la couleur seule** : symboles (●, •, ✓, ✗, ↯), cadres pleins ou pointillés, hachures sur la carte.
- **Régions communes** (`core/regions.py`) : mots identiques d'au moins L lettres, et non un alignement multiple.
  Le critère s'explique en deux phrases, traite les trois séquences de la même façon et ne dépend d'aucun
  programme externe. Sa limite est affichée : une seule différence coupe une région en deux.
  Une position peut être dans une région des trois et dans une région de deux séquences : on l'explique (libellé
  « A et B, segment absent de C », positions concernées, remarque dans le CSV) au lieu de masquer le chevauchement.
- **Choix de la matrice BLOSUM** : indice le plus proche du % d'identité, la règle du cours ; à égale distance (53,5
  et 71 %), BLOSUM62, la matrice du premier alignement.
- **Tests** : `test_cours_pdf.py` contient les valeurs lues dans le cours, avec la page ; `test_cours.py` des cas de
  TP dont les valeurs sont calculées, présentés comme tels.
- **Sessions** : le format reste 1. Les nouvelles clés sont dans `parametres`, où les anciennes versions ignorent
  ce qu'elles ne connaissent pas ; les sessions s'ouvrent donc dans les deux sens.
- **Rapport** : une section n'est jointe au rapport principal que si elle porte sur les mêmes séquences A et B. En
  exercice, le rapport contient la copie et le bilan, jamais la solution non demandée.
- **Découpage** : `gui/pd.py` est séparé en `matrice`, `derouler` et `exercice` ; `gui/fenetre.py` et
  `gui/outils2.py` n'ont pas été touchés, la v0.2 n'en avait pas besoin.
