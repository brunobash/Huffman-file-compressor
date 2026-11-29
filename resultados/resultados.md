## Tabela III.1 - resultados por arquivo

| Arquivo | Tam. original (B) | H (bits/símb.) | L (bits/símb.) | Cabeçalho (B) | Total compactado (B) | Taxa de compressão | L/H | Integridade |
|---|---|---|---|---|---|---|---|---|
| sintetica | 5000000 | 1.9142 | 1.9706 | 14 | 1231620 | 4.0597 | 1.0295 | OK (SHA-256 e byte a byte) |
| texto | 1340199 | 4.6210 | 4.6500 | 231 | 779224 | 1.7199 | 1.0063 | OK (SHA-256 e byte a byte) |
| bmp | 2273334 | 6.4754 | 6.5013 | 261 | 1847707 | 1.2304 | 1.0040 | OK (SHA-256 e byte a byte) |
| audio | 1168428 | 7.0125 | 7.0349 | 260 | 1027731 | 1.1369 | 1.0032 | OK (SHA-256 e byte a byte) |
| comprimido | 220766 | 7.9816 | 7.9978 | 260 | 220966 | 0.9991 | 1.0020 | OK (SHA-256 e byte a byte) |
| vazio | 0 | 0.0000 | 0.0000 | 1 | 1 | 0.0000 | n/d | OK (SHA-256 e byte a byte) |
| um_byte | 1 | 0.0000 | 0.0000 | 3 | 3 | 0.3333 | n/d | OK (SHA-256 e byte a byte) |
| repetido | 1000000 | 0.0000 | 0.0000 | 5 | 5 | 200000 | n/d | OK (SHA-256 e byte a byte) |
| quase256 | 1050426 | 7.9999 | 8.0000 | 260 | 1050686 | 0.9998 | 1.0000 | OK (SHA-256 e byte a byte) |

SHA-256 dos originais:

- sintetica: `2d71df888990c3e3fbf28e8f64d42e69d896f53a08eb9fbf0b4c73ba72e85c14`
- texto: `dc2d31f1326345a17ff8223b2060d653e43b4d1a3089bfcbb317a1a9303ab828`
- bmp: `126e608044e2bdb6c87f2e2a570112a2d7a0f81ea73a2a349ade866c8333ddbb`
- audio: `a1ad0a74f1782ecb8894a4ccad5dea68752c9f23d18b39366e24415b562eccad`
- comprimido: `0ad1ff688c2fdcfdcd7543cda45ea6693f6e8cf724310fac134b60892a1dcfbf`
- vazio: `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`
- um_byte: `bbeebd879e1dff6918546dc0c179fdde505f2a21591c9a9c96e36b054ec5af83`
- repetido: `e23c0cda5bcdecddec446b54439995c7260c8cdcf2953eec9f5cdb6948e5898d`
- quase256: `482aa663e4ec4ef6c56031adc326b71a87c2fdb67fb82566bfecf948622282f7`

## Item 1 - H <= L < H + 1 em todos os arquivos

| Arquivo | H | L | L - H (redundância) | H <= L < H+1 ? |
|---|---|---|---|---|
| sintetica | 1.9142 | 1.9706 | 0.0564 | sim |
| texto | 4.6210 | 4.6500 | 0.0290 | sim |
| bmp | 6.4754 | 6.5013 | 0.0259 | sim |
| audio | 7.0125 | 7.0349 | 0.0224 | sim |
| comprimido | 7.9816 | 7.9978 | 0.0162 | sim |
| vazio | 0.0000 | 0.0000 | 0.0000 | n/a (vazio) |
| um_byte | 0.0000 | 0.0000 | 0.0000 | sim |
| repetido | 0.0000 | 0.0000 | 0.0000 | sim |
| quase256 | 7.9999 | 8.0000 | 0.0001 | sim |

## Item 2 - fonte sintética

- m = 45, k = 4, r = 0.73
- p_i = 0.377086, 0.275273, 0.200949, 0.146693
- H(X) teórica = 1.914301903 bits/símbolo
- H empírica (arquivo, n = 5000000) = 1.914188968 bits/símbolo
- diferença H empírica - H teórica = -1.129e-04 bits/símbolo
- L = 1.970568; L - H(X) = 0.056266; L dentro de [H(X), H(X)+1)? sim
- Desvio-padrão esperado de H empírica = sqrt(Var[-log2 p(X)]/n) = 2.178e-04 (n = 5000000)
- Viés esperado do estimador (Miller-Madow) = -(k-1)/(2 n ln 2) = -4.328e-07 (n = 5000000)
- Para n = 1000: viés teórico -2.164e-03; desvio-padrão teórico 1.540e-02; Monte Carlo (2000 arquivos): média - H = -2.205e-03, desvio-padrão = 1.519e-02

## Item 3 - decomposição da perda, em bytes

total = N*H/8 (limite entrópico) + N*(L-H)/8 (redundância por comprimentos inteiros) + padding/8 + cabeçalho

| Arquivo | Total (B) | N*H/8 | Redundância N(L-H)/8 | Zero-padding (B) | Cabeçalho (B) | Soma conferida | 8/H | 8/L | Taxa obtida |
|---|---|---|---|---|---|---|---|---|---|
| sintetica | 1231620 | 1196368.10 | 35237.15 | 0.750 | 14 | 1231620.00 | 4.1793 | 4.0597 | 4.0597 |
| texto | 779224 | 774134.86 | 4857.52 | 0.625 | 231 | 779224.00 | 1.7312 | 1.7204 | 1.7199 |
| bmp | 1847707 | 1840082.06 | 7363.19 | 0.750 | 261 | 1847707.00 | 1.2355 | 1.2305 | 1.2304 |
| audio | 1027731 | 1024203.00 | 3267.38 | 0.625 | 260 | 1027731.00 | 1.1408 | 1.1372 | 1.1369 |
| comprimido | 220966 | 220258.89 | 447.11 | 0.000 | 260 | 220966.00 | 1.0023 | 1.0003 | 0.9991 |
| vazio | 1 | 0.00 | 0.00 | 0.000 | 1 | 1.00 | n/d | n/d | 0.0000 |
| um_byte | 3 | 0.00 | 0.00 | 0.000 | 3 | 3.00 | n/d | n/d | 0.3333 |
| repetido | 5 | 0.00 | 0.00 | 0.000 | 5 | 5.00 | n/d | n/d | 200000 |
| quase256 | 1050686 | 1050409.40 | 16.60 | 0.000 | 260 | 1050686.00 | 1.0000 | 1.0000 | 0.9998 |

Observação: a razão 8/H é o limite teórico da taxa; 8/L é o que se obteria se só faltasse corrigir cabeçalho e padding. A redundância L-H separa uma da outra.

## Item 4 - arquivo já comprimido

- tamanho original 220766 B, compactado 220966 B (MAIOR); H = 7.981623 bits/símbolo, L = 7.997826
- diferença = +200 B = cabeçalho 260 + padding 0.000 + redundância 447.11 - ganho entrópico 507.11

## Item 5 - símbolo único (repetido)

- N = 1000000, H = 0, L = 0 (código de comprimento 0), dados = 0 B, cabeçalho = 5 B, taxa = 200000
- taxa teórica: 8/H = infinito (H = 0). O mínimo prático para descrever (símbolo, N) são ~28 bits = 4 B, o que daria taxa máxima ~250000; usamos 5 B.

## Item 6 - BMP: Huffman x PNG

- BMP: 2273334 B; Huffman: 1847707 B (taxa 1.2304); PNG: 1280536 B (taxa 1.7753)
- H (ordem 0) = 6.4754; H(X_n|X_{n-1}) (ordem 1, primeiros 4 MB) = 5.4551 bits/símbolo

## Item 7 - ordenação por taxa de compressão (maior para menor)

| # | Arquivo | Taxa | H (ordem 0) | H(X_n|X_{n-1}) | k (símbolos distintos) |
|---|---|---|---|---|---|
| 1 | repetido | 200000 | 0.0000 | 0.0000 | 1 |
| 2 | sintetica | 4.0597 | 1.9142 | 1.9143 | 4 |
| 3 | texto | 1.7199 | 4.6210 | 3.4005 | 113 |
| 4 | bmp | 1.2304 | 6.4754 | 5.4551 | 256 |
| 5 | audio | 1.1369 | 7.0125 | 6.6270 | 256 |
| 6 | quase256 | 0.9998 | 7.9999 | 8.0002 | 256 |
| 7 | comprimido | 0.9991 | 7.9816 | 7.7652 | 256 |
| 8 | um_byte | 0.3333 | 0.0000 | n/d | 1 |
| 9 | vazio | 0.0000 | 0.0000 | n/d | 0 |

H(X_n|X_{n-1}) é só diagnóstico de memória: se for bem menor que H, há estrutura que um código de ordem 0 (o do projeto) não explora.
