# Choix de conception

- **Vision** : Alignea est un outil pour faire de la bio-informatique plus facilement, pas un logiciel de cours.
  En cas de doute, choisir ce qui fait gagner du temps et rend le résultat exact et lisible.
- **Python + PySide6** : développement rapide, accès direct à Biopython, NumPy et matplotlib.
  Rust (PyO3) seulement si un goulot d'étranglement est mesuré.
- **Séparation `core/` et `gui/`** : la logique (parsing, alignement, dotplot) ne dépend
  pas de l'interface, elle est testable en ligne de commande avec pytest.
- **MVP** : charger deux FASTA, afficher un dotplot, aligner (global/local).
- **CI** : les tests de `core/` (`tests/`) tournent à chaque push. PySide6 n'est pas installé
  dans ce job, donc `core/` ne doit jamais importer `gui/` ni PySide6. Un second job lance l'interface
  sans écran (`tests_gui/`), et un troisième construit l'exe Windows sur chaque PR.
- **À prévoir** : cache local des requêtes NCBI.

## v0.2
- **Mode exercice retiré** (2026-12-24) avant toute publication : il relevait du logiciel de cours. La matrice, son calcul
  détaillé et le pas à pas restent, car ils servent à vérifier un alignement. Une session d'essai qui contient un
  exercice s'ouvre : l'exercice est ignoré, les séquences et le barème sont gardés.
- **Un seul moteur** (`core/pd.py`) pour les trois modes ; `matrice_pd` garde ses résultats. Le mode
  semi-global rend gratuits les gaps des deux extrémités, comme l'alignement de la fenêtre principale.
- **Tous les chemins optimaux** : au plus 200 sont listés, mais leur nombre exact est toujours donné
  (compté par programmation dynamique, sans les parcourir). En local, un chemin s'arrête au premier 0.
- **Vérification indépendante** : les tests énumèrent tous les alignements de courtes séquences et les
  notent colonne par colonne ; Biopython sert de seconde référence pour les scores.
- **Pas de dépendance ajoutée** : les tests d'interface utilisent `PySide6.QtTest`, pas pytest-qt.
- **Rien par la couleur seule** : symboles (●, •), cadres pleins ou pointillés, hachures sur la carte.
- **Régions communes** (`core/regions.py`) : mots identiques d'au moins L lettres, et non un alignement multiple.
  Le critère s'explique en deux phrases, traite les trois séquences de la même façon et ne dépend d'aucun
  programme externe. Sa limite est affichée : une seule différence coupe une région en deux.
  Une position peut être dans une région des trois et dans une région de deux séquences : on l'explique (libellé
  « A et B, segment absent de C », positions concernées, remarque dans le CSV) au lieu de masquer le chevauchement.
  Calcul par tableau des suffixes (doublement, NumPy) : 0,1 s pour 3 × 20 000 lettres, contre 13 s auparavant, avec des
  résultats identiques sur 11 000 tirages. Plafonds : 3 millions de lettres au total (530 Mo) et un million de
  positions. Si les séquences sont trop longues à aligner, la longueur minimale proposée augmente (log du nombre de
  paires de positions, plus 2) : avec 10 lettres, le hasard donnerait des milliers de régions.
- **Dotplot** : même orientation que la matrice (A en colonnes, B en lignes, 1 en haut à gauche) et même échelle sur les
  deux axes, pour qu'une diagonale à 45° signifie toujours « sans gap ». Une séquence bien plus courte que l'autre donne
  donc un dessin étroit.
- **Choix de la matrice BLOSUM** : indice le plus proche du % d'identité, la règle du cours ; à égale distance (53,5
  et 71 %), BLOSUM62, la matrice du premier alignement.
- **Tests** : `test_cours_pdf.py` contient les valeurs lues dans le cours, avec la page ; `test_cours.py` des cas de
  TP dont les valeurs sont calculées, présentés comme tels.
- **Sessions** : le format reste 1. Les nouvelles clés sont dans `parametres`, où les anciennes versions ignorent
  ce qu'elles ne connaissent pas ; les sessions s'ouvrent donc dans les deux sens.
- **Rapport** : une section n'est jointe au rapport principal que si elle porte sur les mêmes séquences A et B.
- **Découpage** : `gui/pd.py` est séparé en `matrice` et `derouler` ; `gui/fenetre.py` et
  `gui/outils2.py` n'ont pas été touchés, la v0.2 n'en avait pas besoin.
