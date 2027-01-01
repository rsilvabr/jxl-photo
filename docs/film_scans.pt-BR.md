# Por que as digitalizações de filme são guardadas sem perdas

[English](film_scans.md) · **Português** · [日本語](film_scans.ja.md)

← [JXL Photo](../README.pt-BR.md) · [Todas as páginas (em inglês)](README.md)

*Uma foto pronta pode perder um pouco na compressão sem que ninguém veja. Um negativo digitalizado ainda não é uma foto pronta: falta invertê-lo, e a inversão põe à mostra o que a compressão fez. Além disso, a digitalização é o único original digital que existe. Por isso o JXL Photo guarda as digitalizações de filme sem perda nenhuma, seja qual for a distância das outras fotos.*

## Numa foto pronta, a distância 1 já é difícil de distinguir

A distância é o quanto um JPEG XL pode se afastar do original: 0 é idêntico, e quanto maior o número, menor o arquivo.

Numa foto que só vai ser vista, a distância 1 já é difícil de distinguir do original. O que muda é o grão mais fino, e para achar a diferença é preciso ampliar muito a imagem e, às vezes, também clareá-la. Os masters ficam com uma margem maior do que essa, porque podem voltar a ser editados:

| Distância | Para uma foto pronta |
|---|---|
| 0,05 | cuidado extra: é o que o autor do JXL Photo usa em todas as fotos |
| 0,1 | a recomendação para masters: nenhuma diferença no uso normal, e arquivos menores |
| 0,7 a 1 | cópias para olhar |

Isso se baseia em testes, inclusive um com edição pesada: [o grão, depois de uma edição pesada e sem edição](file_sizes.md#grain-after-heavy-editing-and-as-it-is) (em inglês).

## Num negativo, o estrago aparece depois da inversão

![Em cima, um negativo colorido e a foto pronta feita a partir dele: tulipas vermelhas, um lago com uma ponte de madeira, um céu claro. Uma pequena moldura marca o alto de uma árvore grande. Embaixo, os galhos dela, ampliados cinco vezes, a partir do negativo guardado nas distâncias 0, 0,1 e 0,3. Na 0,3, o grão entre os galhos sumiu e aparecem as bordas de pequenos blocos.](images/film_negative_distances_pt.jpg)

*Fujifilm Superia 800, um filme de 35 mm, digitalizado como negativo. O negativo foi primeiro comprimido, em arquivos JPEG XL de 125, 18 e 7 MB, e só depois invertido. Embaixo está o trecho da pequena moldura no alto da árvore, ampliado cinco vezes.*

O JPEG XL economiza espaço onde o olho tem menos chance de perceber, sobretudo nas partes escuras. Para uma foto, é a escolha certa. Num negativo, porém, as partes escuras são as **partes claras da foto**: o céu, a neve, uma parede branca. Como não tem meios de saber disso, o codificador joga fora o que ninguém veria no escuro, e depois a inversão transforma esse escuro em claro e estica os tons. O estrago vai aparecer justamente nas áreas mais claras e lisas da imagem.

A tabela mostra o que foi medido em outro negativo colorido, um Fujifilm 160, com uma inversão simples (erro médio, numa escala de 0 a 255):

| Distância | Visto no negativo | Nas partes claras da foto | Nas partes escuras da foto |
|---|---|---|---|
| 0,05 | 0,6 | 4,1 | 0,9 |
| 0,1 | 0,7 | 4,7 | 1,1 |
| 0,3 | 0,8 | 5,2 | 1,6 |

Nas partes claras, o erro ficou cerca de sete vezes maior. Visualmente, **a distância 0,3 ficou ruim todas as vezes**: o grão dá lugar a manchas de cores estranhas, e aparecem as bordas de pequenos blocos. Já **a 0,1 pareceu boa**, e a 0,05 pareceu segura, sem nenhum estrago visível.

**É uma margem apertada demais para confiar.** Entre um arquivo que parece perfeito e outro com um estrago evidente há só o passo de 0,1 para 0,3, e isso em digitalizações boas. Para saber onde exatamente o estrago começa, e o quanto uma digitalização mais escura ou uma edição mais pesada desloca esse ponto, seriam necessários testes muito mais profundos do que estes. Enquanto ninguém os fizer, "a 0,1 pareceu boa" não é motivo para abrir mão da única digitalização que existe, e por isso o filme é guardado sem perdas.

## Uma digitalização que saiu escura demais

Para isso acontecer, não é preciso um filme difícil nem um erro com a câmera. Basta um dia comum em que as digitalizações saem um pouco escuras, e ninguém digitaliza o rolo de novo por causa disso. Nem precisa: num TIFF de 16 bits, o ruído do próprio scanner fica muito abaixo do grão, mesmo depois da inversão e das curvas, de modo que dá para recuperar a imagem inteira.

A não ser que ela tenha sido comprimida no meio do caminho. Para a figura abaixo, a digitalização das tulipas foi escurecida em 2 stops no computador, comprimida e depois trazida de volta:

![Seis recortes ampliados dos mesmos galhos diante de um céu claro. Em cima, o negativo como foi digitalizado, nas distâncias 0, 0,1 e 0,3. Embaixo, o mesmo negativo digitalizado escuro demais e corrigido na edição: trazido de volta ao brilho certo, invertido e finalizado como o de cima. Sem perdas, os dois parecem iguais. Na 0,1, o escuro mostra pequenos blocos; na 0,3, fica cheio de manchas coloridas e bordas duras.](images/film_dark_scan_pt.jpg)

**Sem perdas**, a digitalização escura volta como a boa, e não se vê diferença entre as duas. **Na distância 0,1**, que pareceu boa na digitalização bem feita, a escura já mostra blocos e manchas de cor, mais ou menos tão fortes quanto os da digitalização boa na 0,3. **Na 0,3**, ela está arruinada.

Quanto mais escura é a digitalização, mais tons claros da foto caem na região que o JPEG XL trata como pouco importante. **E nada avisa que isso aconteceu.** O negativo comprimido parece normal, nenhum programa reclama, e o estrago só é descoberto no dia em que alguém inverte o negativo, talvez anos depois de o TIFF deixar de existir.

## O que não foi testado

Os testes usaram os negativos que estavam à mão e não são um estudo. O quanto uma digitalização vai ser editada mais tarde depende de coisas que não foram testadas uma a uma:

- se a digitalização é linear ou tem uma curva de gama;
- a força do laranja do filme na digitalização, e se o scanner o retirou;
- a luz do scanner, mais branca ou mais amarelada;
- filmes que, por natureza, pedem uma curva mais forte;
- **filme subexposto ou superexposto.** A imagem ocupa então uma faixa estreita do que o filme consegue registrar, e é preciso uma curva forte para abri-la de novo, o que amplia junto qualquer perda. O superexposto é provavelmente o pior dos dois: como o negativo fica denso, a digitalização sai escura, que é onde o JPEG XL mais economiza, e as partes claras ficam espremidas no ombro da curva do filme.

Por isso, não dá para prometer que 0,1, ou mesmo 0,05, baste para todo negativo: uma digitalização que saiu escura já é motivo suficiente para duvidar disso.

## A digitalização é o RAW do filme

Uma foto digital tem o seu **RAW**, e o programa de edição guarda as edições: se uma exportação sai ruim, é só exportar de novo. **Um filme só tem a digitalização.** O próprio filme desbota e fica riscado, digitalizar leva muito tempo, e quando for preciso repetir talvez o scanner nem exista mais. O original digital é a digitalização.

Guardar sem perdas custa espaço, e não é pouco: 125 MB em vez de 18 na foto das tulipas. Em troca, você nunca precisa ficar na dúvida, e essa é toda a razão da regra.

Ela vale também para as digitalizações finalizadas, tanto slides como negativos já invertidos, porque muitas vezes são a única cópia que restou.

## Como uma digitalização é reconhecida

Um TIFF conta como digitalização de filme se traz o nome de um programa de scanner (SilverFast, VueScan, Epson Scan e outros), se tem um canal de infravermelho ou se não diz nem o programa nem os dados da câmera. Este último caso é um palpite, e a janela então escreve "tratado como". Já uma digitalização que foi salva de novo num editor, sem o canal de infravermelho, pode passar por uma foto comum e ficar com a distância que você escolheu. Por isso, olhe antes a contagem em *Fotos* e converta uma pasta dessas com a distância 0.

## Se você decidir de outro jeito

As opções abaixo são dos scripts. A janela guarda as digitalizações sem perdas, a não ser que você mude *Scans de filme* em *Mais opções*, ou que o arquivo de configurações dos scripts dê a elas outra distância; nesse caso ela avisa.

- **Todas as digitalizações como as outras fotos:** `--scan-distance same`, ou um número só para elas, como `--scan-distance 0.05`.
- **Sem perdas só as que vêm direto do scanner,** com as finalizadas como as outras fotos: `--scan-scope raw`.
- **A regra em todos os detalhes:** [as digitalizações de filme são guardadas sem perdas](README_jxl_tiff_encoder.md#film-scans-are-archived-lossless-scan_distance) (em inglês).
- **Quanto isso custa:** [os tamanhos de 13 digitalizações em cada distância](file_sizes.md#film-scans) (em inglês).

Para as digitalizações finalizadas, 0,1 é uma escolha razoável quando falta espaço. Para um negativo que ainda vai ser invertido, pense duas vezes.

← [JXL Photo](../README.pt-BR.md) · [Todas as páginas (em inglês)](README.md)
