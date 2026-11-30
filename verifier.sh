#!/bin/bash
# Rapport de vérification : lance-le avant de me demander une relecture, puis colle rapport.txt
cd "$(dirname "$0")" || exit 1
source .venv/bin/activate 2>/dev/null
BRANCHE=$(git branch --show-current)
if [ "$BRANCHE" = "main" ]; then BASE="HEAD~1"; else BASE="main"; fi
{
echo "=== BRANCHE ET ÉTAT"; echo "branche : $BRANCHE (comparée à $BASE)"; git status -sb
echo; echo "=== DERNIERS COMMITS"; git log --oneline -n 8
echo; echo "=== FICHIERS MODIFIÉS"; git diff --stat "$BASE"...HEAD 2>/dev/null || git diff --stat "$BASE"
echo; echo "=== TESTS"; python -m pytest -q 2>&1 | tail -15
echo; echo "=== SECRETS POSSIBLES (doit être vide)"
git grep -nEi "(token|secret|password|api[_-]?key)[a-z_]*[[:space:]]*[=:][[:space:]]*['\"][^'\"]{8,}" -- . ':!*.md' ':!verifier.sh' | head
echo; echo "=== DIFF (400 premières lignes)"
git diff "$BASE"...HEAD 2>/dev/null | head -400
} > rapport.txt
echo "Rapport écrit dans rapport.txt ($(wc -l < rapport.txt) lignes)"
