# Choix de conception

- **Python + PySide6** : développement rapide, accès direct à Biopython, NumPy et matplotlib.
  Rust (PyO3) seulement si un goulot d'étranglement est mesuré.
- **Séparation `core/` et `gui/`** : la logique (parsing, alignement, dotplot) ne dépend
  pas de l'interface, elle est testable en ligne de commande avec pytest.
- **MVP** : charger deux FASTA, afficher un dotplot, aligner (global/local).
- **CI** : les tests de `core/` tournent à chaque push. PySide6 n'est pas installé
  en CI, donc `core/` ne doit jamais importer `gui/` ni PySide6.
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
