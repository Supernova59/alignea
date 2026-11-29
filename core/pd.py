def matrice_pd(seq_a, seq_b, mode="global", match=1, mismatch=-1, indel=-1):
    """Programmation dynamique avec pénalité d'indel linéaire (comme dans le cours).
    Colonnes = séquence A, lignes = séquence B. mode : 'global' (Needleman-Wunsch)
    ou 'local' (Smith-Waterman, scores négatifs ramenés à 0).
    Retourne un dict : matrice, chemin (liste de (ligne, colonne) du retour arrière),
    ligne_a, ligne_b, score."""
    if mode not in ("global", "local"):
        raise ValueError("mode doit être 'global' ou 'local'")
    seq_a, seq_b = seq_a.upper(), seq_b.upper()
    n, m = len(seq_b), len(seq_a)
    S = [[0] * (m + 1) for _ in range(n + 1)]
    if mode == "global":
        for j in range(1, m + 1):
            S[0][j] = j * indel
        for i in range(1, n + 1):
            S[i][0] = i * indel
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            s = match if seq_b[i - 1] == seq_a[j - 1] else mismatch
            val = max(S[i - 1][j - 1] + s, S[i][j - 1] + indel, S[i - 1][j] + indel)
            S[i][j] = max(0, val) if mode == "local" else val

    if mode == "global":
        i, j = n, m
        score = S[n][m]
    else:
        score, i, j = max((S[a][b], a, b) for a in range(n + 1) for b in range(m + 1))
    chemin, la, lb = [(i, j)], [], []
    while i > 0 or j > 0:
        if mode == "local" and S[i][j] == 0:
            break
        if i > 0 and j > 0:
            s = match if seq_b[i - 1] == seq_a[j - 1] else mismatch
            if S[i][j] == S[i - 1][j - 1] + s:
                la.append(seq_a[j - 1]); lb.append(seq_b[i - 1]); i -= 1; j -= 1
                chemin.append((i, j)); continue
        if i > 0 and S[i][j] == S[i - 1][j] + indel:
            la.append("-"); lb.append(seq_b[i - 1]); i -= 1
        else:
            la.append(seq_a[j - 1]); lb.append("-"); j -= 1
        chemin.append((i, j))
    return {"matrice": S, "chemin": chemin[::-1], "score": score,
            "ligne_a": "".join(reversed(la)), "ligne_b": "".join(reversed(lb))}
