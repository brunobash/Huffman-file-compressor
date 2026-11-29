#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
casos_borda.py -- gera os quatro casos de borda obrigatórios (Parte I, item 4).

    01_vazio.bin                  0 byte
    02_um_byte.bin                1 byte
    03_simbolo_repetido_1e6.bin   um único símbolo repetido 10^6 vezes
    04_256_quase_uniforme.bin     os 256 valores de byte com frequências muito próximas
                                  (4096 +/- 96 ocorrências cada, ordem embaralhada; ~1 MiB)

Uso:  python3 casos_borda.py [DIRETORIO]      (padrão: ./casos_borda)
"""

import os
import random
import sys


def gerar_quase_uniforme(rng, base=4096, jitter=96):
    contagens = [base + rng.randint(-jitter, jitter) for _ in range(256)]
    dados = bytearray()
    for sym, c in enumerate(contagens):
        dados.extend(bytes([sym]) * c)
    lista = list(dados)
    rng.shuffle(lista)
    return bytes(lista)


def gerar_casos(diretorio, seed=2026):
    os.makedirs(diretorio, exist_ok=True)
    rng = random.Random(seed)
    arquivos = {
        "01_vazio.bin": b"",
        "02_um_byte.bin": b"Z",
        "03_simbolo_repetido_1e6.bin": b"A" * 1_000_000,
        "04_256_quase_uniforme.bin": gerar_quase_uniforme(rng),
    }
    caminhos = []
    for nome, dados in arquivos.items():
        p = os.path.join(diretorio, nome)
        with open(p, "wb") as f:
            f.write(dados)
        caminhos.append(p)
    return caminhos


if __name__ == "__main__":
    destino = sys.argv[1] if len(sys.argv) > 1 else "casos_borda"
    for p in gerar_casos(destino):
        print("%s  (%d bytes)" % (p, os.path.getsize(p)))
