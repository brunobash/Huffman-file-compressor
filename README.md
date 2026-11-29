# Compactador de arquivos usando Codificação de Huffman — ENE0211 Teoria da Informação

**Integrantes:**
- Nome Bruno Vinícius Costa Andrade — 222014438
- Jonathan Castro Pacífico — 222014438

## Requisitos
Python 3.8 ou superior. Apenas biblioteca padrão (`heapq`, `math`, `hashlib`, `argparse`, `random`, `csv`).

## Arquivos
| Arquivo | Função |
| --- | --- |
| `huffman.py` | Compactador/descompactador (modos `-c` e `-d`) |
| `gerador.py` | Gera a fonte sintética geométrica truncada a partir das matrículas |
| `casos_borda.py` | Gera os 4 arquivos de casos de borda |
| `rodar_testes.py` | Roda todo o corpus, verifica SHA-256 e gera `resultados.csv` |

## Uso
```
python huffman.py -c livro.txt              # gera livro.txt.huff
python huffman.py -d livro.txt.huff         # gera livro.txt
python huffman.py -d livro.txt.huff -o copia.txt
```

## Reproduzindo o corpus
```
python casos_borda.py corpus
python gerador.py MATRICULA1 MATRICULA2 -o corpus/sintetica.bin   # semente fixa 2026
# copiar para corpus/: texto (fonte: ...), foto.bmp, audio.wav, arquivo comprimido
python rodar_testes.py corpus
```
Fontes dos arquivos reais: (preencher obra/link do texto, como a foto e o áudio foram obtidos).

