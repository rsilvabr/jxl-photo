# Duas escolhas antes de converter

[English](two_choices.md) · **Português** · [日本語](two_choices.ja.md)

← [JXL Photo](../README.pt-BR.md) · [Todas as páginas (em inglês)](README.md)

*São duas decisões, e delas depende o que você ainda vai conseguir fazer com as suas fotos mais tarde.*

**A resposta curta:**

- Exporte em **TIFF, 16 bits, ProPhoto** ([qual ProPhoto](#which-prophoto)).
- Converta na distância **0,1**. Se você não quer pensar muito no assunto, é só usar 0,1, que é uma escolha segura.
- **Se você exporta JPEGs:** use sRGB ou Adobe RGB, nunca ProPhoto. Uma qualidade de 90 a 95 já basta, porque a 100 deixa o arquivo bem maior e quase não melhora a imagem. Na conversão, os JPEGs são guardados exatamente como estão, só que em arquivos menores.

O resto da página explica o porquê de cada resposta.

## 1. O que exportar

### Por que ProPhoto

Todo arquivo de foto é salvo em um espaço de cor, que define até onde vão as cores que ele consegue guardar. O sRGB é um espaço pequeno, e o ProPhoto é bem maior. Quando a foto é salva em sRGB, toda cor mais forte do que ele alcança é cortada no limite, e o arquivo não guarda o quanto ela passava dali.

Isso pesa no dia em que você quiser mudar o balanço de branco, seja porque ele estava errado, seja porque você prefere a foto mais quente ou mais fria. A mudança desloca todas as cores de uma vez, mas as que foram cortadas não voltam para o lugar certo, já que a informação não está mais no arquivo.

A foto abaixo mostra o resultado. Ela foi salva amarelada em dois TIFFs, um em ProPhoto e outro em sRGB, e depois corrigida. A partir do TIFF em ProPhoto, as flores voltam a ser amarelas e a neve, branca; a partir do TIFF em sRGB, as flores ficam bege e a neve, esverdeada.

![Uma montanha nevada atrás de flores amarelas, salva amarelada; corrigida a partir do TIFF em ProPhoto, as flores ficam amarelas e a neve branca; a partir do TIFF em sRGB, bege e esverdeada](images/which_tiff_space_pt.jpg)

As três imagens da figura vêm de TIFFs de 16 bits, sem nenhuma compressão, de modo que a única diferença entre as duas corrigidas é o espaço de cor. É um caso extremo: numa correção pequena, a diferença aparece pouco.

### Por que 16 bits

O número de bits diz em quantos degraus cada cor é dividida, do mais escuro ao mais claro: 8 bits dão 256 degraus, e 16 bits dão 65.536. Como o ProPhoto é amplo, esses degraus têm de cobrir uma faixa de cores muito maior, e cada um deles fica mais largo. Com 16 bits há degraus de sobra e isso não se nota. Com 8 bits, basta uma edição mais forte numa área lisa, como um céu, para os degraus aparecerem como faixas.

Foi o que aconteceu com a lua abaixo. A foto foi salva em cores em vários arquivos e, mais tarde, cada um deles foi convertido para preto e branco, com o céu clareado e mais contraste. No JPEG em ProPhoto, o céu se quebra em anéis largos; no JPEG em sRGB isso acontece bem menos, e nos arquivos JPEG XL (JXL), que guardam os 16 bits, o céu continua liso.

![A lua em cores, como foi salva, e depois num céu cinza: liso a partir do TIFF (5,8 MB), do JXL 0,1 (174 KB) e do JXL 0,3 (46 KB), com anéis largos no JPEG 100 em ProPhoto (413 KB) e com um pontilhado fino no JPEG 100 em sRGB (524 KB)](images/which_tiff_bits_pt.webp)

**Os arquivos desta figura são pequenos assim porque o céu é liso e a foto não tem ruído.** Na distância 0,1, a maioria das fotos fica com cerca de um nono do tamanho do TIFF.

É também por causa dos bits que **um JPEG deve ficar em sRGB ou Adobe RGB**: ele só tem 8, que são poucos para o ProPhoto, e num espaço menor os degraus ficam mais estreitos.

<a id="which-prophoto"></a>
### Qual ProPhoto

O *ProPhoto RGB* que o seu programa oferece entre os espaços de cor da exportação serve bem. Ele tem duas particularidades que vale conhecer, embora só atrapalhem em alguns casos.

A primeira é a gama, a curva que distribui os valores do arquivo entre o escuro e o claro. A gama do ProPhoto é 1,8, ao passo que a da maioria dos perfis de cor, como o sRGB e o Adobe RGB, fica em torno de 2,2. Programas que leem o perfil de cor do arquivo lidam bem com isso, mas alguns não esperam essa gama, e um programa que trata como 2,2 um arquivo gravado com 1,8 mostra a foto mais escura do que ela é.

A segunda é que alguns poucos programas trazem um ProPhoto cuja curva, perto do preto, é trocada por um trecho reto (em inglês, *linear toe*). Essa variante não está entre as curvas que o JPEG XL sabe descrever por conta própria. Ao converter de volta, o JXL Photo recupera um TIFF desses exatamente como ele era, mas o arquivo JXL, quando aberto diretamente em outros programas, aparece com as cores erradas. Ou seja, isso só atrapalha quem quer abrir os arquivos JXL em outros programas, e não quem os guarda para depois recuperar o TIFF.

Para evitar as duas coisas existe o perfil [LargeRGB-elle-V2-g22](https://github.com/ellelstone/elles_icc_profiles/blob/master/profiles/LargeRGB-elle-V2-g22.icc), de Elle Stone: ele cobre a mesma faixa de cores, mas usa a gama 2,2, a mesma da maioria dos perfis de cor, e a curva vai até o preto sem trecho reto. Para usá-lo, baixe o arquivo, clique nele com o botão direito, escolha *Instalar perfil* e selecione-o na exportação, se o seu programa aceitar outros perfis ([sobre os perfis dela](https://ninedegreesbelow.com/photography/lcms-make-icc-profiles.html), em inglês). Com esse perfil, o JXL fica tão pequeno e tão bom quanto com o ProPhoto.

## 2. Qual distância

A distância é o quanto o resultado pode se afastar do original. A tabela mostra para que serve cada faixa e que tamanho o arquivo tem em relação ao TIFF.

| Distância | Indicada para | O arquivo, em relação ao TIFF |
|---|---|---|
| 0 | O que precisa ser idêntico | cerca de dois terços |
| **0,1** a 0,3 | O que você guarda | de 1/9 a 1/15 |
| 0,5 a 1 | Cópias só para ver | de 1/25 a 1/50 |

**A recomendação é 0,1** porque, nessa distância, dá para clarear a foto em 4 stops e ela continua bem parecida com o TIFF, mesmo ampliada a 200%. Na 0,3 dá para clarear de 2 a 3 stops, e o arquivo fica mais ou menos do tamanho de um JPEG 95. **Daí em diante a foto muda devagar:** a diferença aparece primeiro na parte mais escura, e só para quem olha de perto.

Na figura abaixo, cada faixa vem de um arquivo diferente, depois de editado. Repare no céu:

[![O céu acima de uma montanha nevada em cinco faixas: liso no TIFF, no JXL 0,1 e no JXL 0,3, com um pontilhado fino no JPEG 100 e blocos no JPEG 95](images/distances_sky_bars_pt.webp)](distances.pt-BR.md)

[Todas as distâncias, em imagens](distances.pt-BR.md)

As **digitalizações de filme** que o programa reconhece são guardadas sem perdas ([por quê](film_scans.pt-BR.md)).

**Na dúvida,** use 0,1 e guarde os TIFFs até ter visto alguns resultados.

A seguir: [a primeira conversão, passo a passo](start.md) (em inglês).

← [JXL Photo](../README.pt-BR.md) · [Todas as páginas (em inglês)](README.md)
