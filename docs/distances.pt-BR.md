# O que cada distância faz, em imagens

[English](distances.md) · **Português** · [日本語](distances.ja.md)

← [JXL Photo](../README.pt-BR.md) · [Todas as páginas (em inglês)](README.md)

Quanto dá para clarear as sombras de uma foto antes que a compressão apareça? Para responder, convertemos dez fotos de 16 bits para JPEG XL (JXL) em várias distâncias, clareamos cada uma e comparamos o resultado com o TIFF original clareado do mesmo jeito. A distância é o ajuste de compressão do JXL: quanto maior ela é, menor fica o arquivo e mais ele pode se afastar do original. Na distância 0,1, que é a recomendada, dá para clarear cerca de 4 stops e, mesmo com as duas imagens lado a lado a 100%, a maioria das pessoas não percebe a diferença.

Quando se passa desse ponto, a foto não estraga de repente. Ela começa perdendo o grão mais fino (o ruído natural da foto), o que deixa as áreas escuras um pouco mais lisas, e só bem depois aparecem os blocos que costumamos associar a uma compressão pesada.

Por isso, vale desconfiar quando a sombra parece mais limpa do que no TIFF. Isso pode acontecer a partir da distância 0,7 e dá a impressão de que a imagem melhorou, mas ela só parece mais limpa porque o grão desapareceu. O engano contrário também acontece: quando o grão fica mais grosso, a imagem pode parecer mais nítida, mas isso é textura falsa, não detalhe.

O resto desta página mostra tudo isso em fotos. Se você só quer a resposta curta sobre o que exportar e qual distância usar, ela está em [Duas escolhas antes de converter](two_choices.pt-BR.md).

## Quantos stops cada distância aguenta

A tabela resume o teste: para cada distância, quantos stops dá para clarear uma foto mantendo uma qualidade muito alta. Qualidade muito alta, aqui, quer dizer nota 80 ou mais no [SSIMULACRA 2](https://github.com/cloudinary/ssimulacra2) em comparação com o TIFF clareado na mesma medida; essa nota é explicada [mais abaixo](#a-nota-que-aparece-nas-imagens).

| Distância | Quanto dá para clarear |
|---|---|
| 0 | tanto quanto o TIFF: é sem perdas (lossless) |
| 0,05 | 5 stops |
| **0,1** | **4 stops: a recomendação** |
| 0,2 a 0,3 | 2 a 3 stops |
| 0,5 | 1 a 2 stops |
| 0,7 a 1 | melhor não clarear; sem clarear e em tamanho normal, a foto parece igual |
| acima de 1 | a diferença pode aparecer mesmo sem clarear |

Esses são os valores que quase todas as fotos aguentaram. **Uma foto fácil de comprimir aguenta mais do que a tabela diz:** a última das seis fotos abaixo, que tem pouco grão, aguenta 7 stops na distância 0,1.

[![Seis fotos clareadas de 2 a 7 stops, cada uma a partir do TIFF, do JXL 0,1 e do JPEG 100](images/distances_summary_pt.webp)](images/distances_summary_pt.webp)

Na figura, cada foto foi clareada a partir de três arquivos: o TIFF, o JXL na distância 0,1 e o JPEG na qualidade 100. Até 3 stops os três parecem iguais, e o JXL é o menor deles. A partir de 4 stops o JPEG ganha pontinhos nas partes escuras e, em 6, perde detalhe.

As medições foram feitas em dez fotos de 16 bits, em partes escuras que não estouram ao serem clareadas, e cada JXL e cada JPEG foi feito diretamente de um TIFF de 16 bits. Nas linhas da tabela com dois números, o menor valeu para quase todas as fotos e o maior, para pelo menos sete das dez. Para negativos, veja a página sobre [digitalizações de filme](film_scans.pt-BR.md).

Num teste às cegas, com as imagens embaralhadas, o autor não conseguiu distinguir o JXL 0,1 do TIFF quando a foto estava clareada em 3 stops; com 4 stops, acertou duas vezes em três.

## A nota que aparece nas imagens

Daqui em diante, cada recorte traz uma nota num canto (*score*, nas animações em inglês). Ela é calculada pelo SSIMULACRA 2 e diz o quanto aquele trecho da foto se parece com o mesmo trecho do TIFF, depois de os dois serem clareados na mesma medida: quanto mais alta a nota, mais parecidos eles são. De 80 para cima, a maioria das pessoas não vê diferença; por volta de 60, perde-se um pouco de detalhe; por volta de 40, a diferença já dá para ver.

Não vale a pena levar a nota ao pé da letra. Alguns pontos a mais ou a menos não significam nada, e dois arquivos com a mesma nota podem ter aparências diferentes, porque um JXL fica liso justamente onde um JPEG fica ruidoso. A nota também não é da foto inteira: ela foi medida numa área escura de 300 × 240 pixels, perto do recorte.

## Quanto das sombras você quer manter?

[![Cinco fotos clareadas de 3 a 7 stops: para as notas 80, 60 e 40, o JXL e o JPEG que chegam mais perto, com seus tamanhos; a partir de 4 stops, nenhum JPEG chega a 80](images/distances_levels_pt.webp)](images/distances_levels_pt.webp)

Para cada foto, a figura traz o JXL e o JPEG que chegam mais perto das notas 80, 60 e 40 na parte escura marcada pela moldura laranja, com o tamanho de cada arquivo. A distância que dá cada nota muda muito de uma foto para outra e conforme o quanto se clareia, de modo que os números da figura servem de exemplo de como a qualidade cai, e não de ajuste recomendado. Comparando a fileira de cima (JXL) com a de baixo (JPEG), dá para ver que os dois formatos falham de jeitos diferentes: o JXL vai ficando liso e perde grão e detalhe, enquanto o JPEG ganha ruído, blocos e detalhe falso, e por isso pode parecer mais nítido do que é.

Com o mesmo tamanho de arquivo, o JXL teve nota mais alta em todas as fotos mostradas aqui, muitas vezes com folga. Além disso, o JPEG tem um teto baixo: mesmo na qualidade 100 ele só aguenta de 2 a 3 stops, enquanto o melhor JXL com perdas (distância 0,05) aguenta 5. É por isso que, a partir de 4 stops, nenhum JPEG chega à nota 80.

## Todas as distâncias, foto por foto

Cada foto abaixo tem um recorte ampliado a 200%, tirado do lugar marcado pela moldura laranja. Ele aparece primeiro sem clarear e depois clareado a partir de cada arquivo, com a nota num canto. Os tamanhos são os do arquivo inteiro, do jeito que o Windows mostra, e os TIFFs usam compressão ZIP; já nas duas figuras anteriores, 1 MB vale um milhão de bytes e os TIFFs estão sem compressão, por isso os números de lá são um pouco maiores. Para comparar os formatos pelo tamanho, um JPEG 95 ocupa mais ou menos o mesmo que um JXL 0,3, e um JPEG 90, o mesmo que um JXL 0,5. Todos os JPEGs são 4:4:4, ou seja, sem redução da resolução das cores.

**Clique numa imagem para ver cada arquivo se alternar com o TIFF.** As animações são as mesmas da página em inglês, por isso os textos dentro delas estão em inglês.

<details>
<summary><b>+2 stops — “The Cake Wears the Crown”</b></summary>

<sub>Nikon D810 · 56 mm · f/11 · 1/125 s · ISO 1100 · flash</sub>

O recorte mostra o preto acima da fita. A partir da distância 0,5, o grão dessa área fica mais grosso e mais fraco.

[![Uma fita dourada diante do preto, clareada em 2 stops](images/distances_cake_pt.webp)](images/distances_cake_moving.webp)

▶ **[Ver alternando](images/distances_cake_moving.webp)** (animação, 1 MB) · <sub>[imagem parada](images/distances_cake_pt.webp)</sub>

</details>

<details>
<summary><b>+3 stops — “Under the Eaves”</b></summary>

<sub>Nikon Z 8 · 50 mm · f/5.6 · 1/60 s · ISO 160</sub>

A parte escura embaixo do beiral continua igual até a distância 0,3. Na distância 1 o grão dela já sumiu, e no JPEG 90 aparecem manchas.

[![O beiral de um templo e uma lanterna vermelha, clareados em 3 stops](images/distances_temple_pt.webp)](images/distances_temple_moving.webp)

▶ **[Ver alternando](images/distances_temple_moving.webp)** (animação, 1 MB) · <sub>[imagem parada](images/distances_temple_pt.webp)</sub>

</details>

<details>
<summary><b>+4 stops — “Harvest Blue”</b></summary>

<sub>Nikon Z 7 · 180 mm · f/2.8 · 1/4000 s · ISO 64</sub>

Repare no preto do canto superior direito e na pintura: a partir da distância 0,5 os dois ficam borrados, e nos JPEGs aparecem pontinhos esverdeados.

[![Partes escuras de uma colheitadeira, clareadas em 4 stops](images/distances_harvester_pt.webp)](images/distances_harvester_moving.webp)

▶ **[Ver alternando](images/distances_harvester_moving.webp)** (animação, 0,8 MB) · <sub>[imagem parada](images/distances_harvester_pt.webp)</sub>

</details>

<details>
<summary><b>+5 stops — “Where the Path Bends”</b></summary>

<sub>Nikon Z 7 · 35 mm · f/9 · 1/125 s · ISO 64</sub>

No que parecia preto havia folhas de capim enroladas. O escuro atrás delas continua igual até a distância 0,1 e fica manchado nos JPEGs 95 e 90.

Esta foto também mostra como duas notas quase iguais podem esconder aparências diferentes: o JXL 0,3 tem nota 69 e o JPEG 100, nota 66. O JXL fica um pouco desfocado na parte de cima do recorte, enquanto o JPEG tem um ruído uniforme, que pode até parecer mais natural, embora parte dele não exista no TIFF e o arquivo seja três vezes maior (51 MB contra 17 MB). Mais perto do TIFF do que os dois está o JXL 0,1, com nota 84 e 31 MB.

[![Capim enrolado na sombra, clareado em 5 stops](images/distances_grass_pt.webp)](images/distances_grass_moving.webp)

▶ **[Ver alternando](images/distances_grass_moving.webp)** (animação, 1 MB) · <sub>[imagem parada](images/distances_grass_pt.webp)</sub>

</details>

<details>
<summary><b>+6 stops — “Rust at the Anchor”</b></summary>

<sub>Nikon Z 7 · 35 mm · f/4.5 · 1/2000 s · ISO 64</sub>

Aqui a distância 0,05 está no limite: só a parte mais preta fica diferente, e é preciso procurar para achar. A 0,1 talvez ainda sirva, mas a 0,3 já está visivelmente borrada, e os JPEGs ganham manchas cinzentas.

[![Uma âncora enferrujada no costado de um navio, clareada em 6 stops](images/distances_anchor_pt.webp)](images/distances_anchor_moving.webp)

▶ **[Ver alternando](images/distances_anchor_moving.webp)** (animação, 0,9 MB) · <sub>[imagem parada](images/distances_anchor_pt.webp)</sub>

</details>

<details>
<summary><b>+7 stops — “Before the City Wakes”</b></summary>

<sub>Nikon Zf · 70 mm · f/2.8 · 1/1600 s · ISO 100</sub>

O recorte é uma janela numa parede que parecia preta. A distância 0,05 parece o TIFF e a 0,1 fica só um pouco mais lisa, mas na 0,3 o grão já sumiu. Os JPEGs deixam a janela verde, com pontinhos no 100 e blocos no 90. Esta foto tem pouco grão, e é por isso que aguenta tanto; a maioria aguenta menos.

[![Uma janela escura numa parede, clareada em 7 stops](images/distances_towers_pt.webp)](images/distances_towers_moving.webp)

▶ **[Ver alternando](images/distances_towers_moving.webp)** (animação, 0,8 MB) · <sub>[imagem parada](images/distances_towers_pt.webp)</sub>

</details>

<details>
<summary><b>Preto e branco — “The Mountain Looks In”</b></summary>

<sub>Nikon Z 7 · 170 mm · f/16 · 1/60 s · ISO 64</sub>

É uma foto colorida convertida para preto e branco, com o azul escurecido. A imagem está a 100%, e cada faixa vem de um arquivo diferente. No céu acima da neve, o JPEG 100 mostra um pontilhado fino e o JPEG 95, blocos.

[![O céu acima de uma montanha nevada em cinco faixas, cada uma de um arquivo diferente](images/distances_sky_bars_pt.webp)](images/distances_sky_moving.webp)

▶ **[Ver alternando](images/distances_sky_moving.webp)** (animação, 0,3 MB)

</details>

← [JXL Photo](../README.pt-BR.md) · [Todas as páginas (em inglês)](README.md)
