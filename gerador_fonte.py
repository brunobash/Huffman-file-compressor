#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
gerador_fonte.py -- fonte sintética sem memória com distribuição geométrica truncada.

    p_i = r^i (1 - r) / (1 - r^k),   i = 0, ..., k-1

Parâmetros a partir das matrículas da dupla:
    m = (soma das matrículas) mod 100
    k = 4 + (m mod 5)
    r = 0,55 + 0,02 * ((m div 5) mod 10)

Uso:
    python3 gerador_fonte.py MATRICULA1 MATRICULA2 [-n 5000000] [--seed S] [-o fonte_sintetica.bin]

A semente padrão é a soma das matrículas, então o arquivo é reproduzível a partir delas.
"""

import argparse
import math
import random
import sys
from collections import Counter
from itertools import accumulate

BLOCO = 1_000_000


def parametros(mat1, mat2):
    """Devolve (m, k, r) a partir das duas matrículas (inteiros)."""
    m = (mat1 + mat2) % 100
    k = 4 + (m % 5)
    r = 0.55 + 0.02 * ((m // 5) % 10)
    return m, k, r


def distribuicao(k, r):
    norma = 1.0 - r ** k
    return [(r ** i) * (1.0 - r) / norma for i in range(k)]


def entropia_teorica(k, r):
    """H(X) em bits, somando -p log2 p sobre a distribuição teórica."""
    return -sum(p * math.log2(p) for p in distribuicao(k, r))


def entropia_forma_fechada(k, r):
    """Mesma entropia pela forma fechada: H = -log2((1-r)/(1-r^k)) - E[i] log2 r."""
    esperanca = r / (1.0 - r) - k * r ** k / (1.0 - r ** k)
    return -math.log2((1.0 - r) / (1.0 - r ** k)) - esperanca * math.log2(r)


def variancia_autoinformacao(k, r):
    """Var[-log2 p(X)] (bits^2): usada para estimar o desvio-padrão de H-chapéu."""
    p = distribuicao(k, r)
    h = entropia_teorica(k, r)
    return sum(pi * math.log2(pi) ** 2 for pi in p) - h * h


def gerar(saida, n, k, r, seed):
    """Escreve n bytes i.i.d. em `saida`. Devolve o Counter de ocorrências."""
    rng = random.Random(seed)
    cum = list(accumulate(distribuicao(k, r)))
    simbolos = list(range(k))
    cont = Counter()
    restante = n
    with open(saida, "wb") as f:
        while restante:
            m = min(restante, BLOCO)
            bloco = bytes(rng.choices(simbolos, cum_weights=cum, k=m))
            cont.update(bloco)
            f.write(bloco)
            restante -= m
    return cont


def entropia_empirica(cont, n):
    return -sum((c / n) * math.log2(c / n) for c in cont.values())


def main(argv=None):
    ap = argparse.ArgumentParser(description="Gerador da fonte sintética (geométrica truncada).")
    ap.add_argument("matricula1", type=int)
    ap.add_argument("matricula2", type=int)
    ap.add_argument("-n", type=int, default=5_000_000, help="número de bytes (padrão 5000000)")
    ap.add_argument("--seed", type=int, default=None, help="semente (padrão: soma das matrículas)")
    ap.add_argument("-o", default="fonte_sintetica.bin", help="arquivo de saída")
    a = ap.parse_args(argv)

    m, k, r = parametros(a.matricula1, a.matricula2)
    seed = a.seed if a.seed is not None else a.matricula1 + a.matricula2
    cont = gerar(a.o, a.n, k, r, seed)
    h = entropia_teorica(k, r)
    hh = entropia_empirica(cont, a.n)

    print("m = %d   k = %d   r = %.2f   semente = %d" % (m, k, r, seed))
    print("p_i = " + ", ".join("%.6f" % p for p in distribuicao(k, r)))
    print("H(X) teórica   = %.9f bits/símbolo (forma fechada: %.9f)" % (h, entropia_forma_fechada(k, r)))
    print("H-chapéu empír.= %.9f bits/símbolo (n = %d)" % (hh, a.n))
    print("diferença      = %+.3e bits/símbolo" % (hh - h))
    print("arquivo        = %s" % a.o)
    return 0


if __name__ == "__main__":
    sys.exit(main())
