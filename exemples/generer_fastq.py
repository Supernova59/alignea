import random
rng = random.Random(1)
ADAPTATEUR = "AGATCGGAAGAGC"
lignes = []
for i in range(50):
    seq = "".join(rng.choice("ACGT") for _ in range(60))
    if i % 5 == 0:                                  # 10 reads contiennent l'adaptateur
        seq = seq[:35] + ADAPTATEUR + seq[48:]
    qual = "".join(chr(33 + (38 if j < 40 else max(2, 38 - 2 * (j - 39)))) for j in range(60))
    lignes += [f"@read{i}", seq, "+", qual]
open("exemples/demo.fastq", "w").write("\n".join(lignes) + "\n")
contigs = [5000, 3000, 2000, 1000, 500, 200]
with open("exemples/contigs.fasta", "w") as f:
    for k, n in enumerate(contigs):
        f.write(f">contig{k}\n" + "".join(rng.choice("ACGT") for _ in range(n)) + "\n")
