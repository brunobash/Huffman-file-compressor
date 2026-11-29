#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Testes do compactador (unittest, só biblioteca padrão).

    python3 teste_huffman.py            # roda tudo
    python3 teste_huffman.py -v         # detalhado

O que é verificado:
  * ida e volta byte a byte (e SHA-256) nos 4 casos de borda e em muitos casos aleatórios;
  * H <= L < H + 1 em todo arquivo;
  * código prefixo-livre, soma de Kraft = 1 e consistência das tabelas canônicas;
  * decodificador rápido (LUT + via lenta + blocos) contra um decodificador de referência
    por bits, escrito separadamente aqui;
  * fronteiras de bloco: CHUNK é reduzido a valores minúsculos (1, 5, 7, 13 bytes);
  * palavras-código longas (> 12 bits, exercitam a via lenta) com frequências de Fibonacci;
  * arquivos corrompidos: todo prefixo truncado e todo byte extra devem dar erro limpo;
  * a linha de comando (códigos de saída e conteúdo da saída padrão).
"""

import hashlib
import os
import random
import subprocess
import sys
import tempfile
import unittest

import casos_borda
import gerador_fonte
import meucompactador as mc

AQUI = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(AQUI, "meucompactador.py")


def sha(b):
    return hashlib.sha256(b).hexdigest()


def referencia_decodifica(caminho_huff):
    """Decodificador de referência: lê o cabeçalho e decodifica bit a bit com um dicionário
    {palavra-código (str): símbolo}. Lento e simples, serve só para conferir o rápido."""
    with open(caminho_huff, "rb") as f:
        n, lengths = mc.read_header(f)
        resto = f.read()
    if n == 0:
        return b""
    if len(lengths) == 1:
        return bytes(lengths) * n
    # atribuição canônica reescrita aqui, de forma independente de mc.canonical_codes
    ordem = sorted(lengths, key=lambda s: (lengths[s], s))
    codigo, anterior, dic = 0, lengths[ordem[0]], {}
    for s in ordem:
        codigo <<= lengths[s] - anterior
        anterior = lengths[s]
        dic[format(codigo, "0%db" % lengths[s])] = s
        codigo += 1
    bits = "".join(format(b, "08b") for b in resto)
    saida, atual = bytearray(), ""
    for bit in bits:
        atual += bit
        if atual in dic:
            saida.append(dic[atual])
            atual = ""
            if len(saida) == n:
                break
    return bytes(saida)


class Base(unittest.TestCase):
    def ida_e_volta(self, dados, chunk=None, compara_ref=True):
        with tempfile.TemporaryDirectory() as d:
            src = os.path.join(d, "in.bin")
            huff = os.path.join(d, "in.bin.huff")
            out = os.path.join(d, "out.bin")
            with open(src, "wb") as f:
                f.write(dados)
            antigo = mc.CHUNK
            if chunk:
                mc.CHUNK = chunk
            try:
                st = mc.compress_file(src, huff)
                ds = mc.decompress_file(huff, out)
            finally:
                mc.CHUNK = antigo
            with open(out, "rb") as f:
                volta = f.read()
            self.assertEqual(volta, dados)
            self.assertEqual(ds["sha256"], sha(dados))
            self.assertEqual(st["sha256"], sha(dados))
            self.assertEqual(os.path.getsize(huff), st["total_bytes"])
            if dados:
                self.assertLessEqual(st["entropy"], st["avg_len"] + 1e-9)
                self.assertLess(st["avg_len"], st["entropy"] + 1.0)
            if compara_ref:
                self.assertEqual(referencia_decodifica(huff), dados)
            return st


class CasosDeBorda(Base):
    def test_vazio(self):
        st = self.ida_e_volta(b"")
        self.assertEqual(st["total_bytes"], 1)

    def test_um_byte(self):
        st = self.ida_e_volta(b"Z")
        self.assertEqual(st["total_bytes"], 3)      # assinatura + N + símbolo

    def test_simbolo_repetido_um_milhao(self):
        st = self.ida_e_volta(b"A" * 10 ** 6, compara_ref=False)
        self.assertEqual(st["header_bytes"], 5)     # assinatura + varint(3 bytes) + símbolo
        self.assertEqual(st["payload_bytes"], 0)
        self.assertEqual(st["entropy"], 0.0)
        self.assertEqual(st["avg_len"], 0.0)

    def test_simbolo_repetido_varios_n(self):
        for n in (1, 2, 7, 8, 9, 127, 128, 129, 16383, 16384, 100000):
            for chunk in (None, 3):
                self.ida_e_volta(b"\x00" * n, chunk=chunk)

    def test_256_quase_uniforme(self):
        dados = casos_borda.gerar_quase_uniforme(random.Random(1))
        st = self.ida_e_volta(dados, compara_ref=False)
        self.assertEqual(st["k"], 256)
        self.assertEqual(st["header_bytes"], 1 + 3 + 256)   # modo denso
        self.assertAlmostEqual(st["avg_len"], 8.0, places=2)

    def test_256_valores_uma_vez(self):
        st = self.ida_e_volta(bytes(range(256)))
        self.assertEqual(st["avg_len"], 8.0)

    def test_dois_simbolos(self):
        st = self.ida_e_volta(b"ab" * 1000)
        self.assertEqual(st["avg_len"], 1.0)

    def test_gerador_de_casos(self):
        with tempfile.TemporaryDirectory() as d:
            caminhos = casos_borda.gerar_casos(d)
            tams = [os.path.getsize(p) for p in caminhos]
            self.assertEqual(tams[0], 0)
            self.assertEqual(tams[1], 1)
            self.assertEqual(tams[2], 10 ** 6)


class Robustez(Base):
    def test_fuzz(self):
        rng = random.Random(20261128)
        for _ in range(400):
            k = rng.choice([2, 3, 4, 5, 8, 16, 50, 130, 256])
            alfabeto = rng.sample(range(256), k)
            pesos = [rng.paretovariate(rng.choice([0.5, 1.0, 2.0])) for _ in alfabeto]
            n = rng.choice([1, 2, 3, 10, 100, 1000, 3000])
            dados = bytes(rng.choices(alfabeto, weights=pesos, k=n))
            self.ida_e_volta(dados, chunk=rng.choice([None, 1, 2, 5, 7, 13]))

    def test_aleatorio_incompressivel(self):
        rng = random.Random(7)
        dados = bytes(rng.getrandbits(8) for _ in range(200000))
        st = self.ida_e_volta(dados, compara_ref=False)
        self.assertGreater(st["total_bytes"], len(dados) - 1000)   # praticamente não comprime

    def test_codigos_longos_fibonacci(self):
        fib = [1, 1]
        while len(fib) < 25:
            fib.append(fib[-1] + fib[-2])
        dados = bytearray()
        for sym, c in enumerate(fib):
            dados.extend(bytes([sym * 7 % 256]) * c)
        lista = list(dados)
        random.Random(3).shuffle(lista)
        dados = bytes(lista)
        for chunk in (None, 1, 5, 13, 1000):
            st = self.ida_e_volta(dados, chunk=chunk, compara_ref=(chunk is None))
        self.assertGreater(max(st["lengths"].values()), mc.LUT_BITS)   # via lenta exercitada

    def test_blocos_pequenos_em_arquivo_maior(self):
        rng = random.Random(11)
        dados = bytes(rng.choices(range(40), weights=[1.5 ** -i for i in range(40)], k=50000))
        for chunk in (1, 7, 64, 4096):
            self.ida_e_volta(dados, chunk=chunk, compara_ref=(chunk == 4096))


class PropriedadesDoCodigo(unittest.TestCase):
    def freq_aleatoria(self, rng):
        k = rng.randint(2, 256)
        return {s: rng.randint(1, 10 ** rng.randint(1, 6)) for s in rng.sample(range(256), k)}

    def test_prefixo_kraft_e_tabelas(self):
        rng = random.Random(5)
        for _ in range(200):
            freq = self.freq_aleatoria(rng)
            lengths = mc.huffman_lengths(freq)
            self.assertEqual(sorted(lengths), sorted(freq))
            mc.check_kraft(lengths)
            codes = mc.canonical_codes(lengths)
            palavras = [format(c, "0%db" % l) for c, l in codes.values()]
            self.assertEqual(len(set(palavras)), len(palavras))      # todas distintas
            for i, a in enumerate(palavras):
                for j, b in enumerate(palavras):
                    if i != j:
                        self.assertFalse(b.startswith(a), "%s é prefixo de %s" % (a, b))
            count, first_code, first_index, symbols = mc.canonical_tables(lengths)
            for sym, (c, l) in codes.items():
                rank = symbols.index(sym) - first_index[l]
                self.assertEqual(c, first_code[l] + rank)

    def test_huffman_e_otimo_contra_forca_bruta_pequena(self):
        # para 3 e 4 símbolos o comprimento médio ótimo é conhecido: confere com o clássico
        self.assertEqual(sorted(mc.huffman_lengths({0: 1, 1: 1, 2: 2}).values()), [1, 2, 2])
        self.assertEqual(sorted(mc.huffman_lengths({0: 1, 1: 1, 2: 1, 3: 1}).values()), [2, 2, 2, 2])
        self.assertEqual(sorted(mc.huffman_lengths({0: 8, 1: 4, 2: 2, 3: 1, 4: 1}).values()), [1, 2, 3, 4, 4])

    def test_limites_da_entropia(self):
        rng = random.Random(9)
        for _ in range(200):
            freq = self.freq_aleatoria(rng)
            n = sum(freq.values())
            h = mc.entropy(freq, n)
            lengths = mc.huffman_lengths(freq)
            L = sum(freq[s] * l for s, l in lengths.items()) / n
            self.assertLessEqual(h, L + 1e-12)
            self.assertLess(L, h + 1)


class Corrompidos(Base):
    def compactado(self, dados):
        with tempfile.TemporaryDirectory() as d:
            src, huff = os.path.join(d, "a"), os.path.join(d, "a.huff")
            with open(src, "wb") as f:
                f.write(dados)
            mc.compress_file(src, huff)
            with open(huff, "rb") as f:
                return f.read()

    def tenta(self, conteudo):
        with tempfile.TemporaryDirectory() as d:
            huff, out = os.path.join(d, "x.huff"), os.path.join(d, "x.out")
            with open(huff, "wb") as f:
                f.write(conteudo)
            with self.assertRaises(mc.HuffError):
                mc.decompress_file(huff, out)
            self.assertFalse(os.path.exists(out), "saída parcial deveria ter sido removida")

    def test_todo_prefixo_truncado_da_erro(self):
        for dados in (b"abracadabra" * 5, b"Z", b"A" * 300, bytes(range(256)) * 2):
            bruto = self.compactado(dados)
            for corte in range(len(bruto)):
                self.tenta(bruto[:corte])

    def test_byte_extra_da_erro(self):
        for dados in (b"abracadabra" * 5, b"Z", b"A" * 300, b""):
            bruto = self.compactado(dados)
            self.tenta(bruto + b"\x00")
            self.tenta(bruto + b"\xff\xff")

    def test_assinatura_invalida(self):
        bruto = bytearray(self.compactado(b"abracadabra"))
        bruto[0] = 0x00
        self.tenta(bytes(bruto))

    def test_tabela_que_viola_kraft(self):
        bruto = bytearray(self.compactado(b"aabbbcccc"))     # modo esparso, N=9 cabe em 1 byte
        # layout: [0]=assinatura [1]=N [2]=k-1 [3]=símbolo0 [4]=comprimento0 ...
        # aumentar um comprimento faz a soma de Kraft deixar de ser 1
        bruto[4] += 1
        self.tenta(bytes(bruto))

    def test_arquivo_vazio_nao_e_huff(self):
        self.tenta(b"")


class LinhaDeComando(unittest.TestCase):
    def roda(self, *args):
        env = dict(os.environ, PYTHONIOENCODING="utf-8")
        return subprocess.run([sys.executable, SCRIPT, *args], capture_output=True,
                              text=True, encoding="utf-8", env=env)

    def test_fluxo_completo(self):
        with tempfile.TemporaryDirectory() as d:
            src = os.path.join(d, "livro.txt")
            dados = ("Era uma vez um arquivo de texto em português. " * 400).encode("utf-8")
            with open(src, "wb") as f:
                f.write(dados)
            r = self.roda("-c", src)
            self.assertEqual(r.returncode, 0, r.stderr)
            for rotulo in ("Entropia estimada H", "Comprimento médio L", "Taxa de compressão"):
                self.assertIn(rotulo, r.stdout)
            huff = src + ".huff"
            self.assertTrue(os.path.isfile(huff))
            r = self.roda("-d", huff)
            self.assertEqual(r.returncode, 0, r.stderr)
            saida = os.path.join(d, "livro.dec.txt")
            with open(saida, "rb") as f:
                self.assertEqual(f.read(), dados)
            with open(src, "rb") as f:                       # original intacto
                self.assertEqual(f.read(), dados)
            self.assertIn(sha(dados), r.stdout)

    def test_opcao_o(self):
        with tempfile.TemporaryDirectory() as d:
            src, huff, out = (os.path.join(d, n) for n in ("a.bin", "b.huff", "c.bin"))
            with open(src, "wb") as f:
                f.write(b"xyzxyzxyz")
            self.assertEqual(self.roda("-c", src, "-o", huff).returncode, 0)
            self.assertEqual(self.roda("-d", huff, "-o", out).returncode, 0)
            with open(out, "rb") as f:
                self.assertEqual(f.read(), b"xyzxyzxyz")

    def test_erros_limpos(self):
        r = self.roda("-c", "/caminho/que/nao/existe")
        self.assertEqual(r.returncode, 1)
        self.assertIn("erro:", r.stderr)
        self.assertNotIn("Traceback", r.stderr)
        with tempfile.TemporaryDirectory() as d:
            lixo = os.path.join(d, "lixo.huff")
            with open(lixo, "wb") as f:
                f.write(b"isto nao e um arquivo huffman")
            r = self.roda("-d", lixo)
            self.assertEqual(r.returncode, 1)
            self.assertNotIn("Traceback", r.stderr)
        self.assertEqual(self.roda().returncode, 2)          # uso incorreto


class GeradorDaFonte(unittest.TestCase):
    def test_parametros(self):
        self.assertEqual(gerador_fonte.parametros(30, 7)[0], 37)
        m, k, r = gerador_fonte.parametros(30, 7)            # m=37 -> k=4+2=6, 37//5=7 -> r=0.69
        self.assertEqual((m, k), (37, 6))
        self.assertAlmostEqual(r, 0.69)
        m, k, r = gerador_fonte.parametros(99, 0)            # m=99 -> k=8, 99//5=19 -> 9 -> 0.73
        self.assertEqual((m, k), (99, 8))
        self.assertAlmostEqual(r, 0.73)
        m, k, r = gerador_fonte.parametros(100, 0)           # m=0 -> k=4, r=0.55
        self.assertEqual((m, k), (0, 4))
        self.assertAlmostEqual(r, 0.55)

    def test_distribuicao_e_entropia(self):
        for m in range(100):
            _, k, r = gerador_fonte.parametros(m, 0)
            self.assertTrue(4 <= k <= 8)
            self.assertTrue(0.55 - 1e-12 <= r <= 0.73 + 1e-12)
            self.assertAlmostEqual(sum(gerador_fonte.distribuicao(k, r)), 1.0, places=12)
            self.assertAlmostEqual(gerador_fonte.entropia_teorica(k, r),
                                   gerador_fonte.entropia_forma_fechada(k, r), places=12)

    def test_huffman_na_fonte_sintetica(self):
        with tempfile.TemporaryDirectory() as d:
            m, k, r = gerador_fonte.parametros(30, 7)
            f = os.path.join(d, "fonte.bin")
            n = 300000
            cont = gerador_fonte.gerar(f, n, k, r, seed=1)
            self.assertEqual(os.path.getsize(f), n)
            h = gerador_fonte.entropia_teorica(k, r)
            self.assertLess(abs(gerador_fonte.entropia_empirica(cont, n) - h), 0.01)
            st = mc.compress_file(f, f + ".huff")
            self.assertLessEqual(h - 0.01, st["avg_len"])
            self.assertLess(st["avg_len"], h + 1)
            mc.decompress_file(f + ".huff", f + ".out")
            with open(f, "rb") as a, open(f + ".out", "rb") as b:
                self.assertEqual(a.read(), b.read())


if __name__ == "__main__":
    unittest.main()
