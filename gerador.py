#!/usr/bin/env python3
"""
Gerador da fonte sintética (Parte II.1).

Fonte sem memória, alfabeto {0, ..., k-1}, distribuição geométrica truncada:
    p_i = r^i (1 - r) / (1 - r^k)

Parâmetros a partir das matrículas:
    m = (matrícula1 + matrícula2) mod 100
    k = 4 + (m mod 5)
    r = 0,55 + 0,02 * (floor(m/5) mod 10)

Uso:
    python gerador.py MATRICULA1 MATRICULA2 [-n 5000000] [-o sintetica.bin] [--seed 2026]
"""

import argparse
import math
import random


def parametros(mat1, mat2):
    m = (mat1 + mat2) % 100
    k = 4 + (m % 5)
    r = 0.55 + 0.02 * ((m // 5) % 10)
    return m, k, r


def distribuicao(k, r):
    return [(r ** i) * (1 - r) / (1 - r ** k) for i in range(k)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mat1", type=int)
    ap.add_argument("mat2", type=int)
    ap.add_argument("-n", type=int, default=5_000_000, help="nº de bytes")
    ap.add_argument("-o", default="sintetica.bin")
    ap.add_argument("--seed", type=int, default=2026, help="semente (reprodutível)")
    args = ap.parse_args()

    m, k, r = parametros(args.mat1, args.mat2)
    p = distribuicao(k, r)
    H = -sum(pi * math.log2(pi) for pi in p)

    rng = random.Random(args.seed)
    amostras = rng.choices(range(k), weights=p, k=args.n)
    with open(args.o, "wb") as f:
        f.write(bytes(amostras))

    print(f"m = {m}   k = {k}   r = {r:.2f}")
    for i, pi in enumerate(p):
        print(f"  p_{i} = {pi:.6f}")
    print(f"Entropia teórica H(X) = {H:.6f} bits/símbolo")
    print(f"Arquivo gerado: {args.o} ({args.n} bytes, semente {args.seed})")


if __name__ == "__main__":
    main()
