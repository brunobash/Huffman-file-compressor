# Compactador de arquivos por codificação de Huffman

Projeto de ENE0211 – Teoria da Informação (Prof. Daniel Guerreiro e Silva).

| Integrante | Matrícula |
|---|---|
| Bruno Vinícius Costa Andrade | 222014438 |
| Jonathan Castro Pacífico | 242004107 |

## Requisitos

- Python 3 (desenvolvido e testado com Python 3.13; só usa recursos de versões anteriores,
  mas versões abaixo da 3.13 não foram testadas).
- **Nenhuma biblioteca externa**: apenas a biblioteca padrão (`argparse`, `hashlib`, `heapq`,
  `collections`, `math`, `random`, `unittest`...). O algoritmo de Huffman é implementado no
  próprio código; `heapq` é usado somente como fila de prioridade.
- Não há etapa de compilação.

## Uso

```
./meucompactador -c OLivroDoDesassossegoFernandoPessoa.pdf # gera OLivroDoDesassossegoFernandoPessoa.pdf.huff
./meucompactador -d OLivroDoDesassossegoFernandoPessoa.huff # gera OLivroDoDesassossegoFernandoPessoa.dec.pdf
```

`./meucompactador` é um atalho para `python3 meucompactador.py` (em Windows, use diretamente
`python meucompactador.py -c livro.txt`).

- `-c ARQUIVO` compacta. Saída padrão: `ARQUIVO.huff`.
- `-d ARQUIVO.huff` descompacta. Saída padrão: o nome sem `.huff` com `.dec` antes da extensão
  (`livro.txt.huff` → `livro.dec.txt`). Isso evita sobrescrever o original e permite comparar
  `livro.txt` com `livro.dec.txt`.
- `-o SAIDA` (opcional, nos dois modos) escolhe o caminho de saída.
- Em caso de erro (arquivo inexistente, arquivo `.huff` corrompido ou truncado) o programa
  escreve `erro: ...` na saída de erros, retorna código 1 e remove qualquer saída parcial.

### Saída do modo compactação

```
Arquivo original    : exemplo.txt (9 bytes)
Arquivo compactado  : exemplo.txt.huff (11 bytes)
SHA-256 (original)  : bb75426c...
Símbolos distintos  : 3
Entropia estimada H : 1.530493 bits/símbolo
Comprimento médio L : 1.555556 bits/símbolo
Taxa de compressão  : 0.818182 (original / compactado)
Detalhe             : cabeçalho 9 B + dados 2 B (zero-padding: 2 bits)
```

- **H**: entropia estimada, com p(b) = ocorrências de b / N, em blocos de 8 bits (bits/símbolo).
- **L**: comprimento médio do código = (bits da área de dados, sem padding) / N. Não inclui
  cabeçalho nem zero-padding.
- **Taxa**: tamanho original / tamanho do arquivo `.huff` inteiro (cabeçalho incluído).

## Formato do arquivo `.huff`

Guardamos apenas os **comprimentos** das palavras-código; o código é **canônico** (palavras do
mesmo comprimento recebem valores consecutivos em ordem de símbolo), então o decodificador
reconstrói exatamente as mesmas palavras sem precisar da árvore nem das frequências.

| Campo | Tamanho | Conteúdo |
|---|---|---|
| assinatura+modo | 1 B | `0xA0 \| modo` |
| N | varint (1 a 10 B) | tamanho do original em bytes (base 128, byte menos significativo primeiro) |
| tabela | depende do modo | ver abaixo |
| dados | ⌈N·L/8⌉ B | códigos concatenados, MSB primeiro, zeros à direita até completar o byte |

| Modo | Quando | Tabela |
|---|---|---|
| 0 (vazio) | N = 0 | não há N, nem tabela, nem dados (arquivo de 1 byte) |
| 3 (único) | 1 símbolo distinto | 1 B com o símbolo; sem dados |
| 1 (esparso) | k ≤ 127 | 1 B com k−1, depois k pares (símbolo, comprimento) |
| 2 (denso) | k ≥ 128 | 256 B: comprimento de cada símbolo (0 = ausente) |

Tamanho do cabeçalho: `1 + |varint(N)| + (1 + 2k)` no modo esparso, `1 + |varint(N)| + 256` no
denso, `1 + |varint(N)| + 1` no modo único, e 1 byte no vazio.

Exemplo real (`aabbbcccc`, 9 bytes): `a1 09 02 61 02 62 02 63 01 | af c0`. Códigos: `c=0`, `a=10`,
`b=11`. Dados: `10 10 11 11 11 0 0 0 0` + 2 bits de padding = `1010 1111 1100 0000`.

## Decisões de projeto

- **N no cabeçalho.** Não há símbolo de fim de arquivo; o padding de zeros seria indistinguível
  de palavras-código. O decodificador para após N símbolos.
- **Código canônico.** O decodificador não precisa reproduzir o desempate do compactador; só
  depende dos comprimentos. Mesma ideia do formato DEFLATE.
- **Decodificação.** Tabela de consulta (LUT) com janela de T = min(Lmax, 12) bits: se a janela
  começa com uma palavra de até T bits, a tabela dá (símbolo, comprimento) de uma vez; palavras
  mais longas caem na decodificação canônica por comprimento (`first_code`, `count`).
  Arquivos grandes são lidos em blocos de 1 MiB, carregando os bits que sobram entre blocos.
- **Validação ao ler.** Assinatura, soma de Kraft igual a 1 (a tabela precisa formar um código
  completo), truncamento, bytes extras e padding diferente de zeros resultam em erro explícito.

### Caso degenerado: um único símbolo repetido (10⁶ vezes)

O algoritmo produz uma árvore com um único nó, a própria folha, logo o código do símbolo tem
**comprimento 0** (H = L = 0). Não existe aresta para rotular com 0 ou 1. A solução usual, forçar
1 bit por símbolo, gastaria N bits sem transmitir informação, já que a fonte é determinística.
Adotamos comprimento 0: modo 3, área de dados vazia, tudo no cabeçalho (símbolo e N). Para 10⁶
repetições o arquivo tem 5 bytes (taxa 200 000). Isso respeita H ≤ L < H + 1 (0 ≤ 0 < 1).

### Outros casos de borda

- **Arquivo vazio:** gera um arquivo de 1 byte (modo 0); a descompactação devolve 0 byte.
- **Arquivo de 1 byte:** modo 3, 3 bytes de saída (a "compactação" aumenta o arquivo, inevitável).
- **256 valores quase equiprováveis:** modo denso (cabeçalho de 260 B), todas as palavras com 8
  bits (L ≈ 8): praticamente não comprime.

## Gerador da fonte sintética

```
python3 gerador_fonte.py MATRICULA1 MATRICULA2 [-n 5000000] [--seed S] [-o fonte_sintetica.bin]
```

Calcula `m = (soma das matrículas) mod 100`, `k = 4 + (m mod 5)`,
`r = 0,55 + 0,02·((⌊m/5⌋) mod 10)`, gera 5·10⁶ bytes independentes com
`p_i = r^i (1−r)/(1−r^k)` e imprime m, k, r, H(X) teórica (soma e forma fechada) e a entropia
empírica. A semente padrão é a soma das matrículas, então o arquivo é reproduzível.

## Casos de borda e corpus

```
python3 casos_borda.py casos_borda      # os 4 casos obrigatórios da Parte I, item 4
```

Arquivos reais do corpus:

- **Texto em português**: O Livro do Desassossego, Fernando Pessoa, https://www.dominiopublico.gov.br/download/texto/vo000008.pdf, Data do download: 29/11/2026;
- **Imagem BMP 24 bits**: Fotografia própria registrada de uma área urbana durante o dia, apresentando vegetação (árvores e grama), cachorro de estimação do Jonathan e céu parcialmente nublado. 
  - Tamanho exato do arquivo: 2.273.418 bytes (~2,17 MiB).Resolução calculada: Considerando o cabeçalho padrão BMP/DIB de 54 bytes e 3 bytes por pixel (24 bits/pixel, RGB sem compressão), a área de dados possui $2.273.364\text{ bytes} = 757.788\text{ pixels}$, correspondendo à resolução $1005 \times 754$ pixels ($1005 \times 754 \times 3 + 54 = 2.273.418\text{ bytes}$).Como foi gerada/convertida: Obtida originalmente a partir de captura fotográfica digital (foto.jpg) e convertida para o formato Windows Bitmap (BMP) de 24 bits sem compressão (BI_RGB) (e também exportada como PNG para comparação);
- **Áudio WAV PCM**: Áudio WAV PCM (audio_pcm.wav): Gravação de áudio própria sem compressão em formato RIFF/WAVE (Microsoft PCM linear), com tamanho total de 1.168.428 bytes (1.168.384 bytes de dados de amostras), duração de 13,25 s, taxa de amostragem de 44.100 Hz, resolução de 16 bits por amostra e 1 canal (mono).
- **Arquivo já comprimido(MP3)**: Christmas Comming - PeacockMusic, Fonte: https://pixabay.com/pt/music/
- **Fonte sintética e casos de borda**: gerados pelos scripts acima.

## Testes

```
python3 teste_huffman.py -v
```

## Verificação de integridade

O compactador imprime o SHA-256 do original e o descompactador o da saída:

```
./meucompactador -c livro.txt        # SHA-256 (original) : ...
./meucompactador -d livro.txt.huff   # SHA-256 (saída)    : ...   (devem ser iguais)
cmp livro.txt livro.dec.txt && echo idênticos        # Windows: fc /b livro.txt livro.dec.txt
sha256sum livro.txt livro.dec.txt                    # Windows: certutil -hashfile ARQ SHA256
```

## Tabela de resultados e análises

```
python3 analise.py --matriculas M1 M2 --png foto.png \
    sintetica=fonte_sintetica.bin texto=livro.txt bmp=foto.bmp audio=voz.wav \
    comprimido=foto.jpg vazio=casos_borda/01_vazio.bin um_byte=casos_borda/02_um_byte.bin \
    repetido=casos_borda/03_simbolo_repetido_1e6.bin quase256=casos_borda/04_256_quase_uniforme.bin
```

Compacta e descompacta cada arquivo, confere a integridade e grava `resultados/resultados.md`
e `resultados/resultados.csv` com a tabela III.1, a decomposição das perdas em bytes e os
insumos dos itens 1 a 7 da análise. `H(X_n|X_{n-1})` é só diagnóstico de memória da fonte
(estimador com correção de Miller–Madow, primeiros 4 MiB); o compactador usa o modelo de ordem 0.

## Arquivos

| Arquivo | Função |
|---|---|
| `meucompactador.py`, `meucompactador` | compactador/descompactador (CLI) e atalho |
| `gerador_fonte.py` | fonte sintética geométrica truncada |
| `casos_borda.py` | gera os 4 casos de borda |
| `analise.py` | tabela de resultados e análises |
| `teste_huffman.py` | testes automatizados |
