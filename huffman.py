#!/usr/bin/env python3
"""
Compactador/descompactador de arquivos por codificação de Huffman.
ENE0211 - Teoria da Informação (UnB)

Uso:
    python huffman.py -c arquivo            -> gera arquivo.huff
    python huffman.py -d arquivo.huff       -> gera arquivo (sem .huff)
    python huffman.py -d arquivo.huff -o saida.bin

Modelo de fonte: binária sem memória, agrupada em blocos de 8 bits,
ou seja, cada BYTE é um símbolo do alfabeto {0, 1, ..., 255}.

Formato do arquivo .huff (cabeçalho + dados):
    | campo                     | tamanho     |
    | assinatura "HUF1"         | 4 bytes     |
    | N = tamanho original      | 8 bytes     |  (big-endian)
    | n = nº de símbolos usados | 2 bytes     |  (0 a 256)
    | pares (símbolo, compr.)   | 2*n bytes   |  (1 byte cada)
    | dados codificados         | resto       |  (zero-padding no fim)
    Cabeçalho total = 14 + 2n bytes.

Usamos CÓDIGO CANÔNICO: o cabeçalho guarda só o comprimento de cada
palavra-código; compactador e descompactador geram exatamente os mesmos
códigos a partir desses comprimentos.

Caso degenerado (um único símbolo distinto, inclui o arquivo de 1 byte):
a árvore de Huffman tem só uma folha, que é a raiz -> palavra-código
de comprimento 0. Adotamos isso literalmente: nenhum bit de dados é
gravado; o cabeçalho (símbolo + N) basta para reconstruir o arquivo.
Assim L = 0 = Ĥ e a desigualdade Ĥ <= L < Ĥ + 1 continua valendo.
"""

import sys
import heapq
import math
import argparse

ASSINATURA = b"HUF1"


# ---------------------------------------------------------------------
# 1) Estatísticas da fonte
# ---------------------------------------------------------------------
def contar_frequencias(dados):
    """Conta quantas vezes cada byte (0..255) aparece."""
    freq = [0] * 256
    for b in dados:
        freq[b] += 1
    return freq


def entropia(freq, N):
    """Ĥ = -Σ p_i log2 p_i  (bits/símbolo), com p_i = freq_i / N."""
    if N == 0:
        return 0.0
    H = 0.0
    for f in freq:
        if f > 0:
            p = f / N
            H -= p * math.log2(p)
    return H


# ---------------------------------------------------------------------
# 2) Árvore de Huffman -> comprimento de cada palavra-código
# ---------------------------------------------------------------------
def comprimentos_huffman(freq):
    """
    Monta a árvore de Huffman e devolve {símbolo: comprimento}.
    Nó folha = int (o símbolo); nó interno = tupla (esq, dir).
    O 'contador' serve de desempate na heap, para nunca comparar nós.
    """
    heap = []
    contador = 0
    for s in range(256):
        if freq[s] > 0:
            heap.append((freq[s], contador, s))
            contador += 1
    if not heap:
        return {}                      # arquivo vazio
    heapq.heapify(heap)

    # junta sempre os dois nós de menor frequência
    while len(heap) > 1:
        f1, _, n1 = heapq.heappop(heap)
        f2, _, n2 = heapq.heappop(heap)
        heapq.heappush(heap, (f1 + f2, contador, (n1, n2)))
        contador += 1

    raiz = heap[0][2]

    # percorre a árvore: profundidade da folha = comprimento do código
    comprimentos = {}
    pilha = [(raiz, 0)]
    while pilha:
        no, prof = pilha.pop()
        if isinstance(no, tuple):
            pilha.append((no[0], prof + 1))
            pilha.append((no[1], prof + 1))
        else:
            comprimentos[no] = prof    # raiz-folha (1 símbolo) -> 0
    return comprimentos


# ---------------------------------------------------------------------
# 3) Código canônico a partir dos comprimentos
# ---------------------------------------------------------------------
def codigos_canonicos(comprimentos):
    """
    Ordena por (comprimento, símbolo) e numera em sequência:
    o próximo código = (código anterior + 1) deslocado à esquerda
    quando o comprimento aumenta. Devolve {símbolo: (valor, comprimento)}.
    """
    codigos = {}
    codigo = 0
    comp_anterior = 0
    for s, comp in sorted(comprimentos.items(), key=lambda x: (x[1], x[0])):
        codigo <<= (comp - comp_anterior)
        codigos[s] = (codigo, comp)
        codigo += 1
        comp_anterior = comp
    return codigos


# ---------------------------------------------------------------------
# 4) Compactação
# ---------------------------------------------------------------------
def compactar(caminho_entrada, caminho_saida):
    with open(caminho_entrada, "rb") as f:
        dados = f.read()
    N = len(dados)

    freq = contar_frequencias(dados)
    comprimentos = comprimentos_huffman(freq)
    codigos = codigos_canonicos(comprimentos)

    # --- cabeçalho ---
    cab = bytearray(ASSINATURA)
    cab += N.to_bytes(8, "big")
    cab += len(comprimentos).to_bytes(2, "big")
    for s in sorted(comprimentos):
        cab.append(s)
        cab.append(comprimentos[s])

    # --- dados: escrita bit a bit ---
    # tabela símbolo -> string de bits ('' para comprimento 0)
    tabela = [""] * 256
    for s, (valor, comp) in codigos.items():
        tabela[s] = format(valor, "0{}b".format(comp)) if comp > 0 else ""
    bits = "".join(map(tabela.__getitem__, dados))
    total_bits = len(bits)

    padding = (-total_bits) % 8          # zeros para fechar o último byte
    bits += "0" * padding
    corpo = int(bits, 2).to_bytes(len(bits) // 8, "big") if bits else b""

    with open(caminho_saida, "wb") as f:
        f.write(cab)
        f.write(corpo)

    # --- métricas ---
    H = entropia(freq, N)
    L = (sum(freq[s] * comprimentos[s] for s in comprimentos) / N) if N else 0.0
    tam_comp = len(cab) + len(corpo)
    return {
        "N": N,
        "H": H,
        "L": L,
        "cabecalho": len(cab),
        "bits_dados": total_bits,
        "padding_bits": padding,
        "tam_compactado": tam_comp,
        "taxa": N / tam_comp,
        "simbolos": len(comprimentos),
    }


# ---------------------------------------------------------------------
# 5) Descompactação
# ---------------------------------------------------------------------
def descompactar(caminho_entrada, caminho_saida):
    with open(caminho_entrada, "rb") as f:
        conteudo = f.read()

    if conteudo[:4] != ASSINATURA:
        raise ValueError("Arquivo não está no formato .huff deste programa")

    N = int.from_bytes(conteudo[4:12], "big")
    n = int.from_bytes(conteudo[12:14], "big")
    pos = 14
    comprimentos = {}
    for _ in range(n):
        comprimentos[conteudo[pos]] = conteudo[pos + 1]
        pos += 2
    dados = conteudo[pos:]

    # casos especiais
    if N == 0:                                   # arquivo vazio
        saida = b""
    elif n == 1:                                 # símbolo único: 0 bits
        unico = next(iter(comprimentos))
        saida = bytes([unico]) * N
    else:
        # reconstrói o MESMO código canônico do compactador
        codigos = codigos_canonicos(comprimentos)
        decod = {(comp, valor): s for s, (valor, comp) in codigos.items()}

        saida = bytearray()
        valor, comp = 0, 0
        bits = format(int.from_bytes(dados, "big"), "0{}b".format(len(dados) * 8))
        for b in bits:
            valor = (valor << 1) | (b == "1")
            comp += 1
            s = decod.get((comp, valor))
            if s is not None:                    # chegou a uma folha
                saida.append(s)
                valor, comp = 0, 0
                if len(saida) == N:              # o resto é padding
                    break
        if len(saida) != N:
            raise ValueError("Arquivo corrompido: faltaram símbolos")

    with open(caminho_saida, "wb") as f:
        f.write(saida)
    return N


# ---------------------------------------------------------------------
# Linha de comando
# ---------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser(description="Compactador de Huffman")
    modo = ap.add_mutually_exclusive_group(required=True)
    modo.add_argument("-c", metavar="ARQUIVO", help="compactar")
    modo.add_argument("-d", metavar="ARQUIVO.huff", help="descompactar")
    ap.add_argument("-o", metavar="SAIDA", help="caminho de saída (opcional)")
    args = ap.parse_args()

    if args.c:
        saida = args.o or args.c + ".huff"
        r = compactar(args.c, saida)
        print(f"Arquivo compactado: {saida}")
        print(f"Entropia estimada  Ĥ = {r['H']:.6f} bits/símbolo")
        print(f"Comprimento médio  L = {r['L']:.6f} bits/símbolo")
        print(f"Taxa de compressão   = {r['taxa']:.6f}  "
              f"({r['N']} -> {r['tam_compactado']} bytes)")
        print(f"Cabeçalho: {r['cabecalho']} bytes | "
              f"padding: {r['padding_bits']} bits")
    else:
        if args.o:
            saida = args.o
        elif args.d.endswith(".huff"):
            saida = args.d[:-5]
        else:
            saida = args.d + ".out"
        N = descompactar(args.d, saida)
        print(f"Arquivo descompactado: {saida} ({N} bytes)")


if __name__ == "__main__":
    main()
