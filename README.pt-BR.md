# JXL Photo

[English](README.md) · **Português** · [日本語](README.ja.md)

**O JXL Photo é um programa gratuito para Windows que converte TIFFs e JPEGs em JPEG XL, e os converte de volta quando você precisar.**

Suas fotos ocupam uma fração do espaço, com alta qualidade e 16 bits, e aguentam até edição pesada. Você não precisa mais escolher entre a margem de um TIFF e o tamanho de um JPEG.

Um TIFF de 45 megapixels com 273 MB vira um master de 31 MB (distância 0,1) e mantém os 16 bits, o perfil de cor e os metadados. Mesmo com essa compressão lossy, é difícil achar uma diferença depois de uma edição pesada: [veja você mesmo](docs/distances.pt-BR.md). Na opção lossless, com cada pixel igual, ele ainda fica 37 % menor: 173 MB.

**[Baixar e abrir](#baixar-e-abrir)** · [Menu e scripts](docs/python.md) · [O que você quer fazer?](docs/README.md#i-want-to) · [Duas escolhas iniciais](docs/two_choices.pt-BR.md) · [Suas fotos em segurança](docs/your_originals.md) · [Desenvolvedores](docs/README.md#you-want-to-know-how-it-works-or-what-happened)

![As abas Fotos, Comparar, Converter e Sincronizar, uma depois da outra](docs/images/tour.webp)

**Esta é uma versão de teste, v3.0.0-beta2.** Experimente primeiro com cópias de algumas fotos. A janela fala português, inglês e japonês, conforme o Windows; para trocar: *Configurações*, *Aparência*, *Idioma*. O restante da documentação está em inglês, menos três páginas: [Duas escolhas antes de converter](docs/two_choices.pt-BR.md), [O que cada distância faz, em imagens](docs/distances.pt-BR.md) e [Por que as digitalizações de filme são guardadas sem perdas](docs/film_scans.pt-BR.md).

| | |
|---|---|
| Funciona em | Windows 11 de 64 bits |
| Preço | Grátis (licença MIT) |
| Instalação | Nenhuma: descompacte e abra |
| Idiomas | Português, inglês e japonês |

## É para você?

- **Sim**, se você exporta TIFFs do Capture One, do Lightroom ou de outro editor, digitaliza filme ou guarda JPEGs, e quer que ocupem menos espaço.
- **Sim**, se também quer cópias leves para a web e o celular.
- **Só JPEGs?** Sem perda nenhuma, eles ficam de 12 a 20 % menores, e o mesmo JPEG volta quando você quiser.
- **Nada roda sozinho.** O *Sincronizar* só olha e converte quando você aperta o botão.
- **Não**, se você procura um conversor de RAW ou um visualizador. O programa não abre arquivos RAW: começa do que o seu editor exporta.

## Por que JPEG XL

**A margem de um TIFF, no tamanho de um JPEG.** Um bom JPEG basta para muitas fotos, mas tem 8 bits por cor, e não dá para saber quais vão precisar de mais: um céu liso, uma edição pesada. O JPEG XL mantém os 16 bits do TIFF. Você escolhe a qualidade com um número, a **distância**: o quanto a imagem pode se afastar do original. Zero é idêntico, e quanto maior o número, menor o arquivo. Mesmo 0,05, a melhor opção lossy, costuma ser menor que um JPEG de qualidade 100.

[![Torres ao nascer do sol: TIFF 144 MB, JPEG XL 7,6 MB, JPEG 14 MB](docs/images/one_photo_stops_pt.webp)](docs/images/one_photo_stops_pt.webp)

Esta foto comprime muito bem, tanto em JPEG quanto em JXL. Em média, um JXL na distância 0,1 tem 1/9 do tamanho de um TIFF sem compressão e 2/3 do de um JPEG 100. [Mais fotos](docs/distances.pt-BR.md)

Tamanhos típicos de fotos de 16 bits (MB):

| Arquivo | 45 MP | 24 MP | Bom para |
|---|---|---|---|
| TIFF sem compressão | 273 | 146 | |
| TIFF em ZIP | 255 | 139 | |
| JXL 0 | 173 | 89 | lossless: digitalizações de filme, por exemplo |
| JXL 0,05 | 42 | 21 | masters, com cuidado extra |
| JXL 0,1 | 31 | 15 | masters: a recomendação |
| JXL 1 | 5,5 | 2,7 | cópias para olhar |

## Baixar e abrir

1. Baixe **`jxl-photo-3.0.0-beta2-windows-x64.zip`** da [página da versão](https://github.com/rsilvabr/jxl-photo/releases/tag/v3.0.0-beta2).
2. Clique no zip com o botão direito e escolha **Extrair Tudo**. O programa não abre de dentro do zip.
3. Abra a pasta nova `jxl-photo` e dê dois cliques em **`jxl-photo`**.
4. Solte na janela uma pasta com cópias de algumas fotos. Clique em uma foto para vê-la em *Comparar*, depois vá para *Converter*.

**Se aparecer uma página azul, "O Windows protegeu o computador":** o Windows mostra isso para programas baixados que ele não conhece. Este ainda não tem assinatura digital (ela está sendo preparada). Clique em **Mais informações** e depois em **Executar assim mesmo**.

## Os originais não são alterados

**Converter, comparar e sincronizar só leem os originais.** Os arquivos novos vão para uma pasta nova ao lado da sua. Um nome que já existe lá é pulado, não substituído. Quando você exporta um TIFF de novo, a aba *Sincronizar* substitui o JPEG XL antigo, e também as cópias feitas a partir dele.

Só a aba *Liberar espaço* tira originais das suas pastas, e só quando você aperta o botão dela. Ela compara cada original com o seu JPEG XL e o move para uma pasta no mesmo disco. *Pôr de volta* traz as fotos de volta. Apagar de vez é um segundo passo, uma semana depois, e você digita quantas fotos são.

O programa roda no seu computador. Suas fotos não são enviadas a lugar nenhum.

## Escolha a qualidade e o tamanho do arquivo

Um número, a **distância**, ajusta os dois: quanto maior, menor o arquivo. Comece com 0,1, a recomendação para os masters.

As digitalizações de filme que o programa reconhece são guardadas sem perdas (lossless): [veja por quê](docs/film_scans.pt-BR.md). A aba *Fotos* mostra quantas ele achou; se faltar alguma, use distância 0 nessa pasta.

## Compare antes de converter

Em *Comparar* você vê o original e o resultado lado a lado, na sua própria foto, antes de converter. Um botão clareia os dois em 2 stops, e outro levanta as sombras em até 3 stops: assim você confere se a qualidade se mantém numa edição pesada.

## Voltar para TIFF ou JPEG

Abra a pasta dos JPEG XL em *Fotos* e vá para *Converter*. **Recuperar o TIFF** faz um TIFF com o perfil de cor e os dados do master, para editar de novo: 16 bits, ou 8 se a foto tinha 8. **Recuperar o JPEG** devolve o mesmo JPEG que foi guardado.

Guarde os originais até abrir alguns resultados nos programas que você usa, e tenha um backup.

## Para ler mais

Em português:

- [Duas escolhas antes de converter](docs/two_choices.pt-BR.md): o que exportar e qual distância usar
- [O que cada distância faz, em imagens](docs/distances.pt-BR.md)
- [Por que as digitalizações de filme são guardadas sem perdas](docs/film_scans.pt-BR.md)

Em inglês:

- [A página principal](README.md): onde os arquivos abrem, tudo o que o programa faz
- [A primeira conversão, passo a passo](docs/start.md)
- [Como suas fotos ficam seguras](docs/your_originals.md)
- [A janela, aba por aba](docs/window.md)
- [O que você quer fazer?](docs/README.md#i-want-to): cada tarefa, na janela e com os scripts
- [Quando algo dá errado](docs/troubleshooting.md)

Achou um erro, ou uma frase não ficou clara? [Abra uma issue](https://github.com/rsilvabr/jxl-photo/issues), pode ser em português.

## Licença

MIT para o JXL Photo. As fotos mostradas aqui são do autor, © rsilvabr, todos os direitos reservados.
