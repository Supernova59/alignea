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

## v0.3
- **Liste des séquences** : la logique est dans `core/liste.py`, sans Qt ; `gui/liste.py` ne fait que l'afficher. A, B et C
  sont des rôles donnés à des lignes de la liste, et non des copies : il n'y a donc qu'un seul C.
- **Jamais de choix silencieux** : un fichier ne va directement dans A, B ou C que s'il contient une seule séquence. Si une
  séquence sur deux est inutilisable (vide), on ne choisit pas non plus celle qui reste.
- **Même nom, séquence différente** : la seconde devient `nom_2`. Un nom présent dans le même
  import (autre fichier, séquence ignorée ou ancienne session comprises) n'est jamais attribué à une autre : avec x, x et
  x_2, le second x devient x_3, où que soit x_2. Le nom d'origine reste en info-bulle. Même nom et même
  séquence : une seule ligne.
- **Séquences vides ou avec des caractères inattendus** : ignorées, avec leur nom et la raison.
- **BLAST et recherche NCBI** : la cible par défaut est la liste, pour ne pas remplacer A ou B par inattention.
- **Alignement multiple d'un fichier** : le fichier ouvert remplace la sélection comme source, et garde ses noms d'origine.
- **Sessions** : format 1 inchangé, la liste est dans `parametres`. Une ancienne version ouvre une session v0.3 et y
  retrouve A, B et C. Ouvrir une session remplace la liste, après confirmation si elle n'est pas vide.
- **Ligne de commande** : sans `--nom-a`, `align` garde la première séquence, pour ne pas casser les scripts, mais avertit.
- **Écran bas** : sous 300 points de haut, dotplot et alignement passent côte à côte ; empilés, le dotplot était illisible.
- **Test modifié** : `test_depot.py` attendait une question (A et B prises) et un refus (trois fichiers). La v0.3 demande
  l'inverse ; les deux attentes ont changé avec le comportement.
- **Résultats anciens** : signalés, jamais effacés. On compare le nom et le contenu des séquences ; remettre les mêmes
  fait disparaître l'avertissement. Pour l'arbre, l'ordre des séquences ne compte pas ; échanger A et B le compte pour
  l'alignement et la comparaison. Changer le barème ou le mode ne
  déclenche rien : l'avertissement ne porte que sur les séquences.
- **Vocabulaire** : aucun terme scolaire dans ce que voit l'utilisateur (`tests/test_vocabulaire.py` le vérifie). Les tests
  gardent les valeurs du cours. Les fichiers de session gardent la clé `cours`, nom interne d'une fenêtre depuis la
  v0.1.2 : la changer empêcherait de rouvrir cette fenêtre d'une version à l'autre.

## v0.4
- **Dotplot, calcul** : ligne par ligne, le compte d'une fenêtre se déduit de celui de la fenêtre précédente sur la même
  diagonale ; un bit par case. Même résultat que la v0.3 sur 6 000 tirages (l'ancien calcul est recopié dans les tests).
  Mesuré (Linux, séquences au hasard, fenêtre 8) :

  | Lettres | Calcul | Résultat gardé | Mémoire en plus, au maximum | v0.3 |
  |---|---|---|---|---|
  | 5 000 × 5 000 | 0,02 s | 3 Mo | 11 Mo | 0,05 s, 95 Mo |
  | 20 000 × 20 000 | 0,14 s | 50 Mo | 81 Mo | refusé |

  À 20 000 lettres, plus long blocage de la fenêtre pendant le calcul : 0,03 s ; un cran de zoom sur la vue entière,
  dessin compris : 0,05 s. NumPy libère le verrou de Python : un thread suffit, sans autre processus.
- **Limite** : 400 millions de cases, quelle que soit la forme. Un calcul de moins de 0,3 s ne montre pas « Annuler », pour ne
  rien faire clignoter.
- **Même échelle sur les deux axes** : la vue n'a qu'une échelle. Zoomer sur une zone allongée montre donc aussi
  ce qui l'entoure. Une case ne dépasse pas 40 pixels.
- **Une case est le début d'une fenêtre** : le trait rouge va de la première à la dernière case, et les positions écrites
  vont jusqu'à la dernière lettre de la dernière fenêtre.
- **Diagonale choisie** : la plus longue à moins de 8 pixels du clic. Une interruption est enjambée si moins d'une fenêtre de
  lettres reste à découvert, ou si elle fait moins de 2 pixels à ce zoom : ce qui paraît d'un seul trait est choisi en
  entier. Les bornes peuvent donc changer avec le zoom ; le % d'identité affiché dit ce qu'il en est. L'alignement montré
  est celui de la diagonale, sans gap.
- **Complément inverse** : l'axe, le survol et l'extraction donnent les positions de B d'origine, décroissantes le long de
  l'axe. Le survol écrit la lettre d'origine et son complément.
- **Place** : un résultat seul prend toute la zone ; à deux, 75 % pour le dotplot, ou côte à côte si la fenêtre est large ou
  basse. L'ancien partage enregistré est ignoré, sinon le dotplot resterait petit après la mise à jour.
- **Fenêtre basse** (moins de 640 px de haut) : dès qu'un résultat est affiché, les réglages se resserrent ; la rangée
  « Charger FASTA » et le titre de son cadre s'effacent (menu Fichier, liste et barre d'état les remplacent). À 1093 × 534, le
  dotplot passe de 240 à 327 px, et de 171 à 273 px avec des lignes de texte de 21 px au lieu de 14. Vérifié avec
  Inter et avec DejaVu seule ; le test impose trois hauteurs de ligne.
- **Détail de la diagonale** : à droite du dessin ou dessous, selon ce qui donne le plus grand dessin, au lieu d'un seuil de
  hauteur fixe : quelques pixels de police suffisaient à faire perdre 100 px au dotplot.
- **Extraction après un refus** : sont cochées les séquences plus longues que le côté du plus grand carré permis (20 000 pour
  un dotplot, 10 000 pour un alignement). Une séquence cochée mais laissée vide est gardée entière et ne bloque pas. Le
  morceau prend le rôle de sa séquence, sauf si une autre y a été mise entre-temps. Vaut aussi pour la significativité et
  la comparaison A/B/C, refusées pour la même raison. Les autres extractions ne changent aucun rôle.
- **Agrandir le résultat** : le dotplot d'abord ; une seconde fois, l'alignement, que cette commande agrandissait avant.
- **Extraction** : bornes saisies dans des champs de texte, car une case numérique corrigerait en silence. Les positions sont
  toujours celles de la séquence d'origine, début ≤ fin, même pour le complément inverse (`_rc`). Une région présente
  plusieurs fois propose sa première position et rappelle les autres.
- **Type d'un morceau** : il est deviné d'après les lettres. Un morceau de protéine qui n'a que A, C, G, T, U ou N
  passerait pour de l'ADN : l'aperçu prévient.
- **Comparaison A/B/C** : ses dotplots utilisent le nouveau calcul mais restent fixes ; seul celui de la fenêtre principale
  se zoome.
- **Tests modifiés** : `test_disposition.py` attendait 60/40 (75/25 demandé) et `test_limites.py` qu'on ne conseille pas un dotplot
  de 9 000 × 9 000, refusé jusqu'ici et accepté maintenant.
