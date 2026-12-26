# Journal des modifications

Format : [Keep a Changelog](https://keepachangelog.com/fr/1.1.0/) ;
versions : [SemVer](https://semver.org/lang/fr/).

## [Unreleased]

## [0.4.0] - 2026-12-26

### Ajouté
- Dotplot : zoom à la molette sur le pointeur, déplacement, zoom sur une zone, retour à la vue entière ; positions et
  lettres au survol. Tout se fait aussi au clavier.
- Dotplot : un clic sur une diagonale la met en évidence, avec ses positions en A et en B et son alignement. Les deux
  morceaux s'extraient vers la liste.
- Extraire un morceau d'une séquence (début, fin, complément inverse), avec un aperçu : depuis la liste, une diagonale, une
  région commune, un ORF, ou le message qui refuse des séquences trop longues.
- Après un refus « trop longues », seules les séquences à raccourcir sont cochées, et le morceau extrait prend la place de
  la sienne (A, B ou C). La séquence entière reste dans la liste.
- Ligne de commande : `extraire`, sortie en FASTA.
- Export du dotplot : vue entière ou zone affichée.
- Le calcul d'un dotplot peut être annulé.

### Modifié
- Dotplot jusqu'à 400 millions de cases (20 000 × 20 000) au lieu de 25 millions, avec bien moins de mémoire.
- Le dotplot occupe plus de place : toute la zone s'il est seul, les trois quarts avec un alignement, ou côte à côte
  si la fenêtre est large. La taille choisie dans une version précédente est oubliée une fois.
- Sur un écran de portable, les réglages se resserrent quand un résultat est affiché ; la rangée « Charger FASTA »
  s'efface alors (menu Fichier ou liste).
- « Agrandir le résultat » montre le dotplot en grand, sans les réglages ; une seconde fois, l'alignement.
- Avec « B en complément inverse », l'axe de B montre les positions de la séquence d'origine.

## [0.3.0] - 2026-12-25

### Ajouté
- Liste des séquences à gauche de la fenêtre principale : fichiers ouverts ou déposés (autant qu'on veut), NCBI et
  BLAST. Nom, longueur, type et rôle (A, B, C) ; origine en info-bulle ; recherche par nom ; repliable.
- A, B et C se choisissent dans la liste, à la souris ou au clavier (touches A, B, C ; Suppr pour retirer).
- Traduction et ORF : la protéine s'ajoute à la liste, avec un nom qui dit d'où elle vient.
- Alignement multiple et phylogénie à partir des séquences sélectionnées dans la liste.
- Ligne de commande : `align --nom-a` et `--nom-b` choisissent une séquence par son nom.
- Les sessions enregistrent la liste. Celles des versions précédentes s'ouvrent toujours.

### Modifié
- Un fichier de plusieurs séquences ne donne plus seulement la première : elles vont toutes dans la liste, et
  l'utilisateur choisit. En ligne de commande, `align` prend encore la première mais avertit (sortie d'erreur).
- Une seule séquence C pour toute l'application (comparaison et phylogénie).
- Les résultats BLAST et de la recherche NCBI vont par défaut dans la liste, et non plus dans B ou A.
- Déposer un fichier quand A et B sont prises ne pose plus de question : il va dans la liste.
- Ouvrir une session demande confirmation si la liste n'est pas vide.
- Fichiers et sessions sont lus en arrière-plan.
- « Scénarios » (menu Analyses) devient « Exemples » dans le menu Aide, avec des titres qui décrivent le calcul.
- Quand A, B ou C change, les résultats affichés (fenêtre principale, comparaison A/B/C, phylogénie) restent, avec un
  avertissement qui nomme les séquences comparées et demande de relancer.
- L'alignement affiché rappelle les noms des deux séquences comparées.
- La fenêtre tient sur un écran de portable (1366 × 768 à 125 %) : dotplot et alignement s'y placent côte à côte.

### Corrigé
- Une ligne de pixels parasites pouvait apparaître au bord du dotplot.

## [0.2.0] - 2026-12-24

### Ajouté
- Programmation dynamique pas à pas : remplissage de la matrice puis retour arrière, avec lecture automatique,
  trois vitesses et navigation au clavier. Chaque étape montre les cases lues, le calcul et une explication.
- Mode semi-global dans la matrice, et choix entre tous les chemins optimaux (200 affichés au plus, nombre
  exact toujours indiqué).
- Comparaison A/B/C : onglet « Régions communes » (aux trois, ou à deux avec un segment absent de la
  troisième), positions exactes, chevauchements expliqués, carte, export CSV et figure. Possible aussi sur des
  séquences trop longues pour être alignées (3 millions de lettres au plus pour les trois).
- Rapport HTML : matrice expliquée et régions communes. Les sessions gardent la matrice.
- README en anglais.

### Modifié
- Dotplots (fenêtre principale, A/B/C, exports) : A en colonnes et B en lignes, position 1 en haut à gauche, même
  échelle sur les deux axes, comme la matrice de programmation dynamique.
- La matrice se met à jour dès qu'une séquence ou le barème change (plus de bouton « Calculer »).
- Matrice BLOSUM automatique : celle dont l'indice est le plus proche du % d'identité (70 % donne BLOSUM62, 50 %
  BLOSUM45), au lieu de seuils à 45 et 70 %.
- Matrice de programmation dynamique : les cases s'agrandissent quand elle est petite.
- Comparaison A/B/C : l'unité (pb ou aa) de C est affichée.
- Tests automatiques de l'interface, et construction de l'exe Windows à chaque proposition de modification.

## [0.1.3] - 2026-12-24

### Ajouté
- Menu Aide > « Signaler un problème… » : ouvre le formulaire GitHub, version pré-remplie (rien n'est
  envoyé automatiquement). Formulaires de bug et d'idée sur le dépôt.
- Alignement multiple sans installation sous Windows : MUSCLE 5.3 est inclus dans le zip. Clustal Omega
  et MAFFT restent prioritaires s'ils sont installés.
- L'outil d'alignement multiple et sa version sont indiqués dans le résultat, le FASTA exporté et le
  rapport HTML, qui contient désormais l'alignement multiple.

### Modifié
- Tests automatiques sous Python 3.10 et 3.11 ; mise à jour hebdomadaire des actions GitHub (Dependabot).
- README : lien direct vers la dernière version.
- docs/windows.md : lien vers clustal.org retiré (le domaine a changé de mains), autres façons d'installer
  Clustal Omega.

### Corrigé
- Plantage possible (« deallocating None ») après une longue utilisation, dû à un défaut de PySide6 6.12.0 avec
  Python 3.10 et 3.11, dont celui de l'exécutable Windows. Passage à PySide6 6.12.1.

## [0.1.2] - 2026-12-08

### Ajouté
- Tests de justesse : alignements comparés à Biopython et à un algorithme de Gotoh indépendant.
- Intégration continue et publication automatique du zip Windows sur tag, avec son SHA-256.
- Captures d'écran dans le README.
- Exports : rapport HTML autonome, CSV (alignement, comparaison A/B/C, ORF, motifs, hydropathie,
  BLAST), figure d'hydropathie en PNG ou SVG.
- Sessions : séquences, paramètres et fenêtres ouvertes dans un fichier JSON (menu Fichier).
- Glisser-déposer d'un ou deux fichiers de séquences, ou d'une session, sur la fenêtre principale.
- Grandes séquences : confirmation avant un alignement de plus de 10 millions de cellules, refus
  au-delà de 100 millions (l'ancienne limite était de 25 millions, sans conseil).

### Modifié
- L'application s'appelle désormais **Alignea** (auparavant Seqora). Réglages et cache sont
  repris au premier lancement ; `seqora_cli.py` devient `alignea_cli.py`.

### Corrigé
- Alignement : un score nul et un alignement vide étaient affichés, sans erreur, quand une
  protéine contenait un résidu absent de la matrice (sélénocystéine U…), quand aucun résidu
  n'était apparié en global ou semi-global, ou avec une séquence vide.
- L'interface ne gèle plus pendant un grand alignement (calcul dans un processus séparé).
- Comparaison A/B/C : étiquette de l'axe horizontal du dotplot coupée.

## [0.1.1] - 2026-12-01

### Ajouté
- Licence GPL-3.0-or-later, licences des composants tiers, fenêtre « À propos ».
- Confirmation avant l'envoi d'une séquence au NCBI (BLAST).
- Fenêtre d'erreur avec informations de diagnostic, et journal dans le dossier de cache.
- Documentation : vérifier l'empreinte SHA-256 du téléchargement.

### Sécurité
- Accessions NCBI validées, fichiers limités à 200 Mo, XML de BLAST lu avec defusedxml
  (inclus dans l'exécutable).

### Corrigé
- Windows : identité propre dans la barre des tâches (icône et regroupement).

## [0.1.0] - 2026-11-30

Première version publiée, sous le nom Seqora.

### Ajouté
- Alignement de deux séquences (global, semi-global, local), dotplot, comparaison A/B/C,
  significativité par mélange.
- Motifs Prosite, traduction et ORF (GFF3), hydropathie, E-value, FASTQ et N50, lecture
  FASTA/GenBank/EMBL, alignement multiple (Clustal Omega, MAFFT), phylogénie (UPGMA, NJ, bootstrap).
- Recherche et téléchargement NCBI avec cache, BLAST annulable.
- Interface avec menus, thèmes clair et sombre, outils de calcul et scénarios.
- Ligne de commande, bot Discord, Rich Presence.
- Application Windows autonome (PyInstaller).

[Unreleased]: https://github.com/Supernova59/alignea/compare/v0.4.0...HEAD
[0.4.0]: https://github.com/Supernova59/alignea/compare/v0.3.0...v0.4.0
[0.3.0]: https://github.com/Supernova59/alignea/compare/v0.2.0...v0.3.0
[0.2.0]: https://github.com/Supernova59/alignea/compare/v0.1.3...v0.2.0
[0.1.3]: https://github.com/Supernova59/alignea/compare/v0.1.2...v0.1.3
[0.1.2]: https://github.com/Supernova59/alignea/compare/v0.1.1...v0.1.2
[0.1.1]: https://github.com/Supernova59/alignea/compare/v0.1.0...v0.1.1
[0.1.0]: https://github.com/Supernova59/alignea/releases/tag/v0.1.0
