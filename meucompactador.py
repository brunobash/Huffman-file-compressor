#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
meucompactador.py -- compactador/descompactador de arquivos por codificação de Huffman.
ENE0211 - Teoria da Informação (projeto).

Uso:
    python3 meucompactador.py -c ARQUIVO [-o SAIDA]      compacta   (gera ARQUIVO.huff)
    python3 meucompactador.py -d ARQUIVO.huff [-o SAIDA] descompacta (gera ARQUIVO.dec.ext)

Somente biblioteca padrão. O algoritmo de Huffman é implementado aqui (fusão repetida dos dois
nós de menor peso); usa-se `heapq` apenas como fila de prioridade, não existe nenhuma função
pronta de Huffman na biblioteca padrão.

Modelo de fonte: o arquivo é tratado como fonte sem memória sobre o alfabeto de 256 símbolos
(bytes); as probabilidades são as frequências relativas observadas no próprio arquivo.

--------------------------------------------------------------------------------------------
FORMATO DO ARQUIVO .huff
--------------------------------------------------------------------------------------------
byte 0 : 0xA0 | modo           (nibble alto = assinatura 0xA; nibble baixo = modo)

  modo 0 (vazio)    : nada mais. O original tinha 0 byte.
  modo 3 (único)    : varint N, 1 byte com o símbolo. Sem área de dados.
                      Caso degenerado: só existe 1 símbolo distinto (ver "Caso degenerado").
  modo 1 (esparso)  : varint N, 1 byte (k-1), k pares (símbolo, comprimento) em ordem crescente
                      de símbolo, e a área de dados.
  modo 2 (denso)    : varint N, 256 bytes com o comprimento do código de cada símbolo
                      (0 = símbolo ausente), e a área de dados.
                      O compactador escolhe o modo 1 quando 1+2k < 256 (k <= 127), senão o 2.

  varint            : inteiro sem sinal, base 128, byte menos significativo primeiro; o bit 7 de
                      cada byte indica "tem mais bytes".
  N                 : número de bytes do arquivo original. É necessário porque o preenchimento
                      final com zeros é indistinguível de palavras-código (não há símbolo de EOF).
  área de dados     : concatenação, símbolo a símbolo, das palavras-código canônicas (MSB
                      primeiro), completada com zeros à direita até um múltiplo de 8 bits.

Guardamos só os COMPRIMENTOS das palavras-código, não as frequências nem a árvore. Com o código
canônico (palavras de mesmo comprimento recebem valores consecutivos, ordenadas por símbolo) os
comprimentos bastam para o decodificador reconstruir exatamente as mesmas palavras-código.

--------------------------------------------------------------------------------------------
CASO DEGENERADO (um único símbolo distinto, repetido N vezes)
--------------------------------------------------------------------------------------------
A árvore de Huffman tem um único nó (a raiz é a própria folha), portanto o código do símbolo
tem comprimento 0 e H = L = 0. A alternativa usual (forçar 1 bit por símbolo) desperdiçaria N
bits sem transmitir informação alguma, pois a fonte é determinística. Adotamos o comprimento 0:
a área de dados fica vazia e toda a informação vai no cabeçalho (símbolo + N). Assim vale
H <= L < H + 1 também neste caso (0 <= 0 < 1).
"""

import argparse
import hashlib
import heapq
import math
import os
import sys
from collections import Counter

EXT = ".huff"
CHUNK = 1 << 20          # tamanho dos blocos de leitura (bytes); os testes reduzem este valor
MAGIC = 0xA0
MODE_EMPTY, MODE_SPARSE, MODE_DENSE, MODE_SINGLE = 0, 1, 2, 3
LUT_BITS = 12            # janela da tabela de decodificação rápida


class HuffError(Exception):
    """Erro de uso, de formato ou de dados corrompidos."""


# ----------------------------------------------------------------------------------------
# Estatísticas da fonte
# ----------------------------------------------------------------------------------------
def count_bytes(path):
    """Lê o arquivo byte a byte (em blocos) e devolve (frequências, N, SHA-256 hex)."""
    freq = Counter()
    sha = hashlib.sha256()
    n = 0
    with open(path, "rb") as f:
        while True:
            chunk = f.read(CHUNK)
            if not chunk:
                break
            freq.update(chunk)
            sha.update(chunk)
            n += len(chunk)
    return freq, n, sha.hexdigest()


def entropy(freq, n):
    """Entropia estimada H = -sum p log2 p (bits/símbolo, símbolos de 8 bits)."""
    if n == 0:
        return 0.0
    h = -sum((c / n) * math.log2(c / n) for c in freq.values())
    return max(0.0, h)   # evita -0.0 quando há um único símbolo


# ----------------------------------------------------------------------------------------
# Código de Huffman
# ----------------------------------------------------------------------------------------
def huffman_lengths(freq):
    """Comprimentos das palavras-código de Huffman. freq: {símbolo: contagem>0}, >= 2 símbolos."""
    # itens do heap: (peso, desempate, nó). O desempate é único, então nós nunca são comparados.
    # Folhas usam o próprio símbolo (0..255); nós internos usam contador >= 256.
    heap = [(c, s, s) for s, c in sorted(freq.items())]
    heapq.heapify(heap)
    ordem = 256
    while len(heap) > 1:
        w1, _, n1 = heapq.heappop(heap)
        w2, _, n2 = heapq.heappop(heap)
        heapq.heappush(heap, (w1 + w2, ordem, (n1, n2)))
        ordem += 1
    raiz = heap[0][2]
    lengths = {}
    pilha = [(raiz, 0)]
    while pilha:
        no, prof = pilha.pop()
        if isinstance(no, tuple):
            pilha.append((no[0], prof + 1))
            pilha.append((no[1], prof + 1))
        else:
            lengths[no] = prof
    return lengths


def canonical_codes(lengths):
    """Atribui o código canônico. Devolve {símbolo: (valor, comprimento)}."""
    codes = {}
    code = 0
    prev = None
    for sym, l in sorted(lengths.items(), key=lambda x: (x[1], x[0])):
        if prev is not None:
            code <<= (l - prev)
        prev = l
        codes[sym] = (code, l)
        code += 1
    return codes


def canonical_tables(lengths):
    """Tabelas do decodificador canônico: (count, first_code, first_index, símbolos ordenados)."""
    lmax = max(lengths.values())
    count = [0] * (lmax + 2)
    for l in lengths.values():
        count[l] += 1
    symbols = [s for s, _ in sorted(lengths.items(), key=lambda x: (x[1], x[0]))]
    first_code = [0] * (lmax + 2)
    first_index = [0] * (lmax + 2)
    code = 0
    idx = 0
    for l in range(1, lmax + 1):
        code = (code + count[l - 1]) << 1
        first_code[l] = code
        first_index[l] = idx
        idx += count[l]
    return count, first_code, first_index, symbols


def check_kraft(lengths):
    """O código deve ser completo: soma de 2^-l igual a 1 (aritmética inteira exata)."""
    lmax = max(lengths.values())
    if sum(1 << (lmax - l) for l in lengths.values()) != (1 << lmax):
        raise HuffError("tabela de comprimentos inválida (não forma um código completo)")


# ----------------------------------------------------------------------------------------
# Cabeçalho
# ----------------------------------------------------------------------------------------
def encode_varint(n):
    out = bytearray()
    while True:
        b = n & 0x7F
        n >>= 7
        if n:
            out.append(b | 0x80)
        else:
            out.append(b)
            return bytes(out)


def build_header(n, lengths):
    if n == 0:
        return bytes([MAGIC | MODE_EMPTY])
    k = len(lengths)
    if k == 1:
        (sym,) = lengths
        return bytes([MAGIC | MODE_SINGLE]) + encode_varint(n) + bytes([sym])
    if max(lengths.values()) > 255:
        raise HuffError("comprimento de palavra-código acima de 255 bits (impossível na prática)")
    if 1 + 2 * k < 256:
        body = bytes([k - 1]) + b"".join(bytes([s, lengths[s]]) for s in sorted(lengths))
        mode = MODE_SPARSE
    else:
        table = bytearray(256)
        for s, l in lengths.items():
            table[s] = l
        body = bytes(table)
        mode = MODE_DENSE
    return bytes([MAGIC | mode]) + encode_varint(n) + body


def _read_exact(f, n):
    b = f.read(n)
    if len(b) != n:
        raise HuffError("arquivo truncado (cabeçalho incompleto)")
    return b


def _read_varint(f):
    n = 0
    shift = 0
    for _ in range(10):
        b = _read_exact(f, 1)[0]
        n |= (b & 0x7F) << shift
        if not b & 0x80:
            return n
        shift += 7
    raise HuffError("cabeçalho inválido (varint longo demais)")


def read_header(f):
    """Lê o cabeçalho. Devolve (N, {símbolo: comprimento}). Único símbolo => {sym: 0}."""
    first = _read_exact(f, 1)[0]
    if first & 0xF0 != MAGIC:
        raise HuffError("não é um arquivo gerado por este compactador (assinatura inválida)")
    mode = first & 0x0F
    if mode == MODE_EMPTY:
        return 0, {}
    n = _read_varint(f)
    if n == 0:
        raise HuffError("cabeçalho inválido (N = 0 fora do modo vazio)")
    if mode == MODE_SINGLE:
        return n, {_read_exact(f, 1)[0]: 0}
    if mode == MODE_SPARSE:
        k = _read_exact(f, 1)[0] + 1
        raw = _read_exact(f, 2 * k)
        lengths = {}
        for i in range(k):
            s, l = raw[2 * i], raw[2 * i + 1]
            if s in lengths or l == 0:
                raise HuffError("tabela de comprimentos inválida")
            lengths[s] = l
    elif mode == MODE_DENSE:
        raw = _read_exact(f, 256)
        lengths = {s: l for s, l in enumerate(raw) if l}
    else:
        raise HuffError("modo desconhecido no cabeçalho")
    if len(lengths) < 2:
        raise HuffError("tabela de comprimentos inválida (menos de 2 símbolos)")
    check_kraft(lengths)
    return n, lengths


# ----------------------------------------------------------------------------------------
# Compactação
# ----------------------------------------------------------------------------------------
def compress_file(src, dst):
    """Compacta src em dst. Devolve um dicionário com as estatísticas."""
    freq, n, sha = count_bytes(src)                      # passagem 1: contagem
    if n == 0:
        lengths = {}
    elif len(freq) == 1:
        lengths = {next(iter(freq)): 0}                  # caso degenerado: código de tamanho 0
    else:
        lengths = huffman_lengths(freq)
    header = build_header(n, lengths)
    total_bits = sum(freq[s] * l for s, l in lengths.items())
    pad_bits = (-total_bits) % 8

    try:
        with open(src, "rb") as fin, open(dst, "wb") as fout:
            fout.write(header)
            if len(lengths) >= 2:                        # passagem 2: codificação bit a bit
                codes = canonical_codes(lengths)
                table = [""] * 256
                for s, (code, l) in codes.items():
                    table[s] = format(code, "0%db" % l)
                buf = ""                                 # bits ainda não gravados (< 8)
                written_bits = 0
                while True:
                    chunk = fin.read(CHUNK)
                    if not chunk:
                        break
                    bits = buf + "".join(map(table.__getitem__, chunk))
                    nfull = len(bits) & ~7
                    if nfull:
                        fout.write(int(bits[:nfull], 2).to_bytes(nfull // 8, "big"))
                        written_bits += nfull
                    buf = bits[nfull:]
                written_bits += len(buf)
                if buf:                                  # zero-padding até completar o byte
                    fout.write(int(buf + "0" * (8 - len(buf)), 2).to_bytes(1, "big"))
                if written_bits != total_bits:
                    raise HuffError("o arquivo mudou durante a compactação")
    except BaseException:
        _remove_quietly(dst)
        raise

    payload_bytes = (total_bits + pad_bits) // 8
    total_bytes = len(header) + payload_bytes
    return {
        "n": n,
        "k": len(freq),
        "entropy": entropy(freq, n),
        "avg_len": (total_bits / n) if n else 0.0,
        "header_bytes": len(header),
        "payload_bytes": payload_bytes,
        "pad_bits": pad_bits,
        "total_bytes": total_bytes,
        "ratio": n / total_bytes,
        "sha256": sha,
        "lengths": lengths,
        "freq": freq,
    }


# ----------------------------------------------------------------------------------------
# Descompactação
# ----------------------------------------------------------------------------------------
def _to_bits(chunk):
    return bin(int.from_bytes(chunk, "big"))[2:].zfill(8 * len(chunk))


def _decode_payload(fin, n, lengths):
    """Gerador de blocos de bytes decodificados. Lê a área de dados em blocos de CHUNK bytes.

    Decodificação rápida: tabela (LUT) indexada pelos próximos T bits, T = min(Lmax, 12).
    Se a janela começa com uma palavra de até T bits, a LUT dá (símbolo, comprimento) direto.
    Caso contrário (palavra mais longa que T), usa-se a decodificação canônica por comprimento.
    """
    codes = canonical_codes(lengths)
    lmax = max(lengths.values())
    T = min(lmax, LUT_BITS)
    lut = {}
    for sym, (code, l) in codes.items():
        if l <= T:
            base = code << (T - l)
            for ext in range(1 << (T - l)):
                lut[format(base + ext, "0%db" % T)] = (sym, l)
    lut_get = lut.get
    count, first_code, first_index, symbols = canonical_tables(lengths)

    def decode_slow(bits, pos):
        for l in range(T + 1, lmax + 1):
            off = int(bits[pos:pos + l], 2) - first_code[l]
            if 0 <= off < count[l]:
                return symbols[first_index[l] + off], l
        raise HuffError("sequência de bits inválida (arquivo corrompido)")

    remaining = n
    carry = ""
    chunk = fin.read(CHUNK)
    if not chunk:
        raise HuffError("arquivo truncado (área de dados ausente)")
    while chunk:
        nxt = fin.read(CHUNK)
        last = not nxt
        bits = carry + _to_bits(chunk)
        nreal = len(bits)
        if last:
            bits += "0" * lmax            # bits virtuais: toda janela fica completa
            lim = nreal - 1               # decodifica enquanto houver bit real a consumir
        else:
            lim = nreal - lmax            # só decodifica se a palavra cabe inteira no bloco
        out = bytearray()
        append = out.append
        pos = 0
        while remaining and pos <= lim:
            e = lut_get(bits[pos:pos + T])
            if e is None:
                e = decode_slow(bits, pos)
            sym, l = e
            append(sym)
            pos += l
            remaining -= 1
        if out:
            yield bytes(out)
        if last:
            if remaining:
                raise HuffError("arquivo truncado (dados terminaram antes de N símbolos)")
            if pos > nreal:
                raise HuffError("arquivo truncado (última palavra-código incompleta)")
            sobra = bits[pos:nreal]
            if len(sobra) >= 8 or "1" in sobra:
                raise HuffError("dados extras ou preenchimento inválido após o fim da mensagem")
        else:
            if remaining == 0:
                raise HuffError("dados extras após o fim da mensagem")
            carry = bits[pos:nreal]
        chunk = nxt


def _decoded_blocks(fin, n, lengths, payload_bytes):
    if n == 0:
        if payload_bytes:
            raise HuffError("dados extras após o cabeçalho")
        return
    if len(lengths) == 1:                              # caso degenerado: sem área de dados
        if payload_bytes:
            raise HuffError("dados extras após o cabeçalho")
        (sym,) = lengths
        bloco = bytes([sym]) * min(n, CHUNK)
        faltam = n
        while faltam:
            m = min(faltam, len(bloco))
            yield bloco[:m]
            faltam -= m
        return
    yield from _decode_payload(fin, n, lengths)


def decompress_file(src, dst):
    """Descompacta src em dst. Devolve estatísticas (inclui o SHA-256 da saída)."""
    size = os.path.getsize(src)
    sha = hashlib.sha256()
    written = 0
    try:
        with open(src, "rb") as fin:
            n, lengths = read_header(fin)
            header_bytes = fin.tell()
            payload_bytes = size - header_bytes
            with open(dst, "wb") as fout:
                for block in _decoded_blocks(fin, n, lengths, payload_bytes):
                    fout.write(block)
                    sha.update(block)
                    written += len(block)
    except BaseException:
        _remove_quietly(dst)
        raise
    if written != n:
        _remove_quietly(dst)
        raise HuffError("tamanho da saída diferente do declarado no cabeçalho")
    return {"n": n, "header_bytes": header_bytes, "payload_bytes": payload_bytes,
            "total_bytes": size, "sha256": sha.hexdigest()}


# ----------------------------------------------------------------------------------------
# Linha de comando
# ----------------------------------------------------------------------------------------
def _remove_quietly(path):
    try:
        os.remove(path)
    except OSError:
        pass


def default_output_decompress(path):
    """livro.txt.huff -> livro.dec.txt  (nunca sobrescreve o original)."""
    base = path[:-len(EXT)] if path.endswith(EXT) else path
    root, ext = os.path.splitext(base)
    return root + ".dec" + ext


def _check_paths(src, dst):
    if not os.path.isfile(src):
        raise HuffError("arquivo não encontrado: %s" % src)
    if os.path.exists(dst) and os.path.samefile(src, dst):
        raise HuffError("a saída não pode ser o próprio arquivo de entrada")


def _fmt(x):
    return "%.6f" % x


def main(argv=None):
    ap = argparse.ArgumentParser(
        prog="meucompactador",
        description="Compactador/descompactador de arquivos por codificação de Huffman.")
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("-c", metavar="ARQUIVO", help="compacta ARQUIVO (gera ARQUIVO.huff)")
    g.add_argument("-d", metavar="ARQUIVO", help="descompacta ARQUIVO.huff")
    ap.add_argument("-o", metavar="SAIDA", help="caminho do arquivo de saída (opcional)")
    args = ap.parse_args(argv)

    try:
        if args.c is not None:
            src = args.c
            dst = args.o or src + EXT
            _check_paths(src, dst)
            st = compress_file(src, dst)
            print("Arquivo original    : %s (%d bytes)" % (src, st["n"]))
            print("Arquivo compactado  : %s (%d bytes)" % (dst, st["total_bytes"]))
            print("SHA-256 (original)  : %s" % st["sha256"])
            print("Símbolos distintos  : %d" % st["k"])
            if st["n"]:
                print("Entropia estimada H : %s bits/símbolo" % _fmt(st["entropy"]))
                print("Comprimento médio L : %s bits/símbolo" % _fmt(st["avg_len"]))
            else:
                print("Entropia estimada H : n/d (arquivo vazio)")
                print("Comprimento médio L : n/d (arquivo vazio)")
            print("Taxa de compressão  : %s (original / compactado)" % _fmt(st["ratio"]))
            print("Detalhe             : cabeçalho %d B + dados %d B (zero-padding: %d bits)"
                  % (st["header_bytes"], st["payload_bytes"], st["pad_bits"]))
        else:
            src = args.d
            dst = args.o or default_output_decompress(src)
            _check_paths(src, dst)
            st = decompress_file(src, dst)
            print("Arquivo compactado  : %s (%d bytes)" % (src, st["total_bytes"]))
            print("Arquivo gerado      : %s (%d bytes)" % (dst, st["n"]))
            print("SHA-256 (saída)     : %s" % st["sha256"])
    except (HuffError, OSError) as e:
        print("erro: %s" % e, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
