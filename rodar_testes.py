#!/usr/bin/env python3
"""
Roda o compactador em todos os arquivos de uma pasta, verifica a
integridade (SHA-256 do original == SHA-256 do descompactado) e gera
a tabela de resultados (Parte III.1) + decomposição das perdas (III.2, item 3).

Uso: python rodar_testes.py [pasta_corpus]    (padrão: corpus/)
Saídas: resultados.csv e a tabela impressa na tela.
"""

import csv
import hashlib
import os
import sys

from huffman import compactar, descompactar


def sha256(caminho):
    h = hashlib.sha256()
    with open(caminho, "rb") as f:
        for bloco in iter(lambda: f.read(1 << 20), b""):
            h.update(bloco)
    return h.hexdigest()


pasta = sys.argv[1] if len(sys.argv) > 1 else "corpus"
saida_dir = "saida_testes"
os.makedirs(saida_dir, exist_ok=True)

linhas = []
for nome in sorted(os.listdir(pasta)):
    orig = os.path.join(pasta, nome)
    if not os.path.isfile(orig):
        continue
    comp = os.path.join(saida_dir, nome + ".huff")
    rest = os.path.join(saida_dir, nome + ".restaurado")

    r = compactar(orig, comp)
    descompactar(comp, rest)
    ok = sha256(orig) == sha256(rest)

    N, H, L = r["N"], r["H"], r["L"]
    desig = (H - 1e-12 <= L < H + 1) if N else True
    linhas.append({
        "arquivo": nome,
        "tamanho_original_B": N,
        "H_hat": round(H, 6),
        "L": round(L, 6),
        "cabecalho_B": r["cabecalho"],
        "tamanho_compactado_B": r["tam_compactado"],
        "taxa": round(r["taxa"], 6),
        "L_sobre_H": round(L / H, 6) if H > 0 else "",
        # decomposição das perdas (pergunta 3), em bytes
        "ideal_N*H/8_B": round(N * H / 8, 2),
        "perda_redundancia_B": round(N * (L - H) / 8, 2),
        "perda_padding_B": r["padding_bits"] / 8,
        "perda_cabecalho_B": r["cabecalho"],
        "H<=L<H+1": desig,
        "SHA256_ok": ok,
    })

with open("resultados.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(linhas[0].keys()))
    w.writeheader()
    w.writerows(linhas)

# impressão resumida
cab = f"{'arquivo':28} {'N (B)':>10} {'Ĥ':>9} {'L':>9} {'cab':>5} {'comp (B)':>10} {'taxa':>9} {'L/Ĥ':>8} {'Ĥ≤L<Ĥ+1':>9} {'SHA':>5}"
print(cab)
print("-" * len(cab))
for l in linhas:
    lh = f"{l['L_sobre_H']:.4f}" if l["L_sobre_H"] != "" else "-"
    print(f"{l['arquivo'][:28]:28} {l['tamanho_original_B']:>10} {l['H_hat']:>9.4f} "
          f"{l['L']:>9.4f} {l['cabecalho_B']:>5} {l['tamanho_compactado_B']:>10} "
          f"{l['taxa']:>9.4f} {lh:>8} {str(l['H<=L<H+1']):>9} "
          f"{'OK' if l['SHA256_ok'] else 'FALHA':>5}")
print("\nTabela completa (com decomposição das perdas) em resultados.csv")
