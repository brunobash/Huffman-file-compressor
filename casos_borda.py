#!/usr/bin/env python3
"""
Gera os 4 arquivos de casos de borda (Parte I, item 4) na pasta indicada.

Uso: python casos_borda.py [pasta]   (padrão: corpus/)
"""

import os
import random
import sys

pasta = sys.argv[1] if len(sys.argv) > 1 else "corpus"
os.makedirs(pasta, exist_ok=True)
rng = random.Random(2026)

# (a) arquivo vazio
open(os.path.join(pasta, "borda_vazio.bin"), "wb").close()

# (b) um único byte
with open(os.path.join(pasta, "borda_um_byte.bin"), "wb") as f:
    f.write(b"A")

# (c) um único símbolo repetido 10^6 vezes
with open(os.path.join(pasta, "borda_simbolo_unico.bin"), "wb") as f:
    f.write(b"A" * 10**6)

# (d) os 256 valores com frequências muito próximas (4000 +- 5 cada)
dados = []
for v in range(256):
    dados += [v] * (4000 + rng.randint(-5, 5))
rng.shuffle(dados)
with open(os.path.join(pasta, "borda_256_uniforme.bin"), "wb") as f:
    f.write(bytes(dados))

print(f"Casos de borda gerados em {pasta}/")
