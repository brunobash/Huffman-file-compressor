#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
analise.py -- gera os números da Parte III (tabela III.1 e insumos da análise III.2).

Para cada arquivo do corpus: compacta, descompacta, confere a integridade (SHA-256 e comparação
byte a byte) e calcula H, L, cabeçalho, total, taxa, L/H e a decomposição das perdas em bytes.

Uso:
    python3 analise.py [--matriculas M1 M2] [--png ARQ.png] [--saida DIR] ROTULO=CAMINHO ...

Exemplo:
    python3 analise.py --matriculas 190012345 190054321 --png foto.png \\
        sintetica=fonte_sintetica.bin texto=dom_casmurro.txt bmp=foto.bmp audio=voz.wav \\
        comprimido=foto.jpg vazio=casos_borda/01_vazio.bin um_byte=casos_borda/02_um_byte.bin \\
        repetido=casos_borda/03_simbolo_repetido_1e6.bin quase256=casos_borda/04_256_quase_uniforme.bin

Rótulos especiais:
    sintetica  -> compara a entropia teórica H(X) (precisa de --matriculas) com a empírica
    bmp        -> compara a taxa obtida com a do PNG informado em --png

Gera DIR/resultados.md e DIR/resultados.csv (padrão DIR = resultados).
"""

import argparse
import csv
import filecmp
import math
import os
import random
import sys
import tempfile
import time
from collections import Counter

import gerador_fonte
import meucompactador as mc


# ----------------------------------------------------------------------------------------
def entropia_cond1_dados(d):
    """H(X_n | X_{n-1}) = H(par) - H(primeiro do par), com correção de Miller-Madow.

    O estimador "plug-in" é enviesado para baixo quando há muitas células para poucas amostras
    (até 65536 pares possíveis): sem a correção, uma fonte SEM memória pareceria ter memória.
    A correção soma (K-1)/(2 N ln 2) a cada entropia, com K = células observadas."""
    if len(d) < 2:
        return None
    pares = Counter(zip(d, d[1:]))
    marg = Counter()
    for (a, _), c in pares.items():
        marg[a] += c
    tot = len(d) - 1
    cor = 1.0 / (2 * tot * math.log(2))
    h_par = -sum((c / tot) * math.log2(c / tot) for c in pares.values()) + (len(pares) - 1) * cor
    h_marg = -sum((c / tot) * math.log2(c / tot) for c in marg.values()) + (len(marg) - 1) * cor
    return max(0.0, h_par - h_marg)


def entropia_cond1(path, limite=4 * 1024 * 1024):
    """H(X_n | X_{n-1}) estimada nos primeiros `limite` bytes (bits/símbolo).
    Serve só para discutir memória da fonte; o compactador NÃO usa este modelo."""
    with open(path, "rb") as f:
        return entropia_cond1_dados(f.read(limite))


def analisar_arquivo(rotulo, caminho, tmp):
    huff = os.path.join(tmp, "x.huff")
    saida = os.path.join(tmp, "x.out")
    t0 = time.perf_counter()
    st = mc.compress_file(caminho, huff)
    t1 = time.perf_counter()
    ds = mc.decompress_file(huff, saida)
    t2 = time.perf_counter()
    ok_hash = st["sha256"] == ds["sha256"]
    ok_bytes = filecmp.cmp(caminho, saida, shallow=False)
    n, H, L = st["n"], st["entropy"], st["avg_len"]
    return {
        "rotulo": rotulo, "caminho": caminho, "n": n, "k": st["k"], "H": H, "L": L,
        "header": st["header_bytes"], "payload": st["payload_bytes"], "pad_bits": st["pad_bits"],
        "total": st["total_bytes"], "ratio": st["ratio"],
        "L_sobre_H": (L / H) if H > 0 else None,
        "ratio_8H": (8 / H) if H > 0 else None,
        "ratio_8L": (8 / L) if L > 0 else None,
        "ideal_bytes": n * H / 8, "redund_bytes": n * (L - H) / 8, "pad_bytes": st["pad_bits"] / 8,
        "ok_int": ok_hash and ok_bytes, "sha256": st["sha256"],
        "H1": entropia_cond1(caminho), "t_comp": t1 - t0, "t_desc": t2 - t1,
    }


# ----------------------------------------------------------------------------------------
def f4(x):
    return "n/d" if x is None else "%.4f" % x


def fr(x):
    if x is None:
        return "n/d"
    return "%.0f" % x if x >= 1000 else "%.4f" % x


def md_table(cab, linhas):
    out = ["| " + " | ".join(cab) + " |", "|" + "|".join("---" for _ in cab) + "|"]
    out += ["| " + " | ".join(str(c) for c in l) + " |" for l in linhas]
    return "\n".join(out)


def simula_entropia(k, r, n, tentativas, seed=1):
    """Monte Carlo: média e desvio-padrão de H-chapéu com n amostras da fonte sintética."""
    rng = random.Random(seed)
    cum = []
    acc = 0.0
    for p in gerador_fonte.distribuicao(k, r):
        acc += p
        cum.append(acc)
    vals = []
    for _ in range(tentativas):
        c = Counter(rng.choices(range(k), cum_weights=cum, k=n))
        vals.append(gerador_fonte.entropia_empirica(c, n))
    media = sum(vals) / len(vals)
    dp = math.sqrt(sum((v - media) ** 2 for v in vals) / (len(vals) - 1))
    return media, dp


# ----------------------------------------------------------------------------------------
def main(argv=None):
    ap = argparse.ArgumentParser(description="Análise do corpus (Parte III).")
    ap.add_argument("itens", nargs="+", metavar="ROTULO=CAMINHO")
    ap.add_argument("--matriculas", nargs=2, type=int, metavar=("M1", "M2"))
    ap.add_argument("--png", help="PNG da mesma imagem do rótulo 'bmp'")
    ap.add_argument("--saida", default="resultados")
    a = ap.parse_args(argv)

    itens = []
    for it in a.itens:
        if "=" not in it:
            ap.error("use ROTULO=CAMINHO (recebido: %r)" % it)
        rot, cam = it.split("=", 1)
        if not os.path.isfile(cam):
            ap.error("arquivo não encontrado: %s" % cam)
        itens.append((rot, cam))

    linhas = []
    with tempfile.TemporaryDirectory() as tmp:
        for rot, cam in itens:
            print("analisando %-12s %s" % (rot, cam), file=sys.stderr)
            linhas.append(analisar_arquivo(rot, cam, tmp))

    md = []
    # ---- III.1 -----------------------------------------------------------------------
    md.append("## Tabela III.1 - resultados por arquivo\n")
    md.append(md_table(
        ["Arquivo", "Tam. original (B)", "H (bits/símb.)", "L (bits/símb.)", "Cabeçalho (B)",
         "Total compactado (B)", "Taxa de compressão", "L/H", "Integridade"],
        [[r["rotulo"], r["n"], f4(r["H"]), f4(r["L"]), r["header"], r["total"], fr(r["ratio"]),
          f4(r["L_sobre_H"]), "OK (SHA-256 e byte a byte)" if r["ok_int"] else "FALHOU"]
         for r in linhas]))
    md.append("\nSHA-256 dos originais:\n")
    for r in linhas:
        md.append("- %s: `%s`" % (r["rotulo"], r["sha256"]))

    # ---- III.2 item 1 -----------------------------------------------------------------
    md.append("\n## Item 1 - H <= L < H + 1 em todos os arquivos\n")
    md.append(md_table(
        ["Arquivo", "H", "L", "L - H (redundância)", "H <= L < H+1 ?"],
        [[r["rotulo"], f4(r["H"]), f4(r["L"]), f4(r["L"] - r["H"]),
          ("n/a (vazio)" if r["n"] == 0 else
           "sim" if (r["H"] - 1e-9 <= r["L"] < r["H"] + 1) else "NÃO - investigar")]
         for r in linhas]))

    # ---- III.2 item 2 (sintética) ------------------------------------------------------
    sint = [r for r in linhas if r["rotulo"].lower() == "sintetica"]
    if sint and a.matriculas:
        r = sint[0]
        m, k, rr = gerador_fonte.parametros(*a.matriculas)
        h = gerador_fonte.entropia_teorica(k, rr)
        var = gerador_fonte.variancia_autoinformacao(k, rr)
        n = r["n"]
        md.append("\n## Item 2 - fonte sintética\n")
        md.append("- m = %d, k = %d, r = %.2f" % (m, k, rr))
        md.append("- p_i = " + ", ".join("%.6f" % p for p in gerador_fonte.distribuicao(k, rr)))
        md.append("- H(X) teórica = %.9f bits/símbolo" % h)
        md.append("- H empírica (arquivo, n = %d) = %.9f bits/símbolo" % (n, r["H"]))
        md.append("- diferença H empírica - H teórica = %+.3e bits/símbolo" % (r["H"] - h))
        md.append("- L = %.6f; L - H(X) = %.6f; L dentro de [H(X), H(X)+1)? %s"
                  % (r["L"], r["L"] - h, "sim" if h <= r["L"] < h + 1 else "NÃO"))
        md.append("- Desvio-padrão esperado de H empírica = sqrt(Var[-log2 p(X)]/n) = %.3e (n = %d)"
                  % (math.sqrt(var / n), n))
        md.append("- Viés esperado do estimador (Miller-Madow) = -(k-1)/(2 n ln 2) = %.3e (n = %d)"
                  % (-(k - 1) / (2 * n * math.log(2)), n))
        for n2 in (1000,):
            mm, dp = simula_entropia(k, rr, n2, 2000)
            md.append("- Para n = %d: viés teórico %.3e; desvio-padrão teórico %.3e; "
                      "Monte Carlo (2000 arquivos): média - H = %+.3e, desvio-padrão = %.3e"
                      % (n2, -(k - 1) / (2 * n2 * math.log(2)), math.sqrt(var / n2), mm - h, dp))
    elif sint:
        md.append("\n(Item 2: informe --matriculas M1 M2 para calcular H(X) teórica.)")

    # ---- III.2 item 3 (decomposição) -----------------------------------------------------
    md.append("\n## Item 3 - decomposição da perda, em bytes\n")
    md.append("total = N*H/8 (limite entrópico) + N*(L-H)/8 (redundância por comprimentos inteiros)"
              " + padding/8 + cabeçalho\n")
    md.append(md_table(
        ["Arquivo", "Total (B)", "N*H/8", "Redundância N(L-H)/8", "Zero-padding (B)",
         "Cabeçalho (B)", "Soma conferida", "8/H", "8/L", "Taxa obtida"],
        [[r["rotulo"], r["total"], "%.2f" % r["ideal_bytes"], "%.2f" % r["redund_bytes"],
          "%.3f" % r["pad_bytes"], r["header"],
          "%.2f" % (r["ideal_bytes"] + r["redund_bytes"] + r["pad_bytes"] + r["header"]),
          fr(r["ratio_8H"]), fr(r["ratio_8L"]), fr(r["ratio"])] for r in linhas]))
    md.append("\nObservação: a razão 8/H é o limite teórico da taxa; 8/L é o que se obteria se só "
              "faltasse corrigir cabeçalho e padding. A redundância L-H separa uma da outra.")

    # ---- III.2 item 4 (arquivo comprimido) -----------------------------------------------
    comp = [r for r in linhas if r["rotulo"].lower().startswith("comprim")]
    if comp:
        r = comp[0]
        md.append("\n## Item 4 - arquivo já comprimido\n")
        md.append("- tamanho original %d B, compactado %d B (%s); H = %.6f bits/símbolo, L = %.6f"
                  % (r["n"], r["total"], "MAIOR" if r["total"] > r["n"] else "menor", r["H"], r["L"]))
        md.append("- diferença = %+d B = cabeçalho %d + padding %.3f + redundância %.2f - ganho entrópico %.2f"
                  % (r["total"] - r["n"], r["header"], r["pad_bytes"], r["redund_bytes"],
                     r["n"] - r["ideal_bytes"]))

    # ---- III.2 item 5 (símbolo único) ----------------------------------------------------
    for r in linhas:
        if r["k"] == 1 and r["n"] > 1:
            bits_min = math.ceil(math.log2(r["n"] + 1)) + 8
            md.append("\n## Item 5 - símbolo único (%s)\n" % r["rotulo"])
            md.append("- N = %d, H = 0, L = 0 (código de comprimento 0), dados = %d B, cabeçalho = %d B, "
                      "taxa = %s" % (r["n"], r["payload"], r["header"], fr(r["ratio"])))
            md.append("- taxa teórica: 8/H = infinito (H = 0). O mínimo prático para descrever (símbolo, N) "
                      "são ~%d bits = %d B, o que daria taxa máxima ~%.0f; usamos %d B."
                      % (bits_min, math.ceil(bits_min / 8), r["n"] / math.ceil(bits_min / 8), r["total"]))

    # ---- III.2 item 6 (BMP x PNG) ---------------------------------------------------------
    bmp = [r for r in linhas if r["rotulo"].lower() == "bmp"]
    if bmp and a.png:
        r = bmp[0]
        tpng = os.path.getsize(a.png)
        md.append("\n## Item 6 - BMP: Huffman x PNG\n")
        md.append("- BMP: %d B; Huffman: %d B (taxa %.4f); PNG: %d B (taxa %.4f)"
                  % (r["n"], r["total"], r["ratio"], tpng, r["n"] / tpng))
        md.append("- H (ordem 0) = %.4f; H(X_n|X_{n-1}) (ordem 1, primeiros 4 MB) = %s bits/símbolo"
                  % (r["H"], f4(r["H1"])))
    elif bmp:
        md.append("\n(Item 6: informe --png para comparar com o PNG da mesma imagem.)")

    # ---- III.2 item 7 (ranking) -----------------------------------------------------------
    md.append("\n## Item 7 - ordenação por taxa de compressão (maior para menor)\n")
    md.append(md_table(
        ["#", "Arquivo", "Taxa", "H (ordem 0)", "H(X_n|X_{n-1})", "k (símbolos distintos)"],
        [[i + 1, r["rotulo"], fr(r["ratio"]), f4(r["H"]), f4(r["H1"]), r["k"]]
         for i, r in enumerate(sorted(linhas, key=lambda x: -x["ratio"]))]))
    md.append("\nH(X_n|X_{n-1}) é só diagnóstico de memória: se for bem menor que H, há estrutura que "
              "um código de ordem 0 (o do projeto) não explora.")

    texto = "\n".join(md) + "\n"
    os.makedirs(a.saida, exist_ok=True)
    with open(os.path.join(a.saida, "resultados.md"), "w", encoding="utf-8") as f:
        f.write(texto)
    campos = ["rotulo", "caminho", "n", "k", "H", "L", "H1", "header", "payload", "pad_bits", "total",
              "ratio", "L_sobre_H", "ratio_8H", "ratio_8L", "ideal_bytes", "redund_bytes",
              "pad_bytes", "ok_int", "sha256", "t_comp", "t_desc"]
    with open(os.path.join(a.saida, "resultados.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=campos, extrasaction="ignore")
        w.writeheader()
        w.writerows(linhas)
    print(texto)
    falhas = [r["rotulo"] for r in linhas if not r["ok_int"]]
    if falhas:
        print("ATENÇÃO: integridade falhou em: %s" % ", ".join(falhas), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
