# distance ごとの画質を写真で比較

[English](distances.md) · [Português](distances.pt-BR.md) · **日本語**

← [JXL Photo](../README.ja.md) · [全ページ一覧 (英語)](README.md)

写真の暗部をどこまで明るくすると、圧縮による劣化が見えてくるのでしょうか。このページでは、16 ビットの写真 10 枚をさまざまな distance で JPEG XL (JXL) に変換してから明るくし、同じだけ明るくした元の TIFF と見比べました。distance は JXL の圧縮の強さを決める数値で、大きくするほどファイルは小さくなり、元の画像から離れていきます。おすすめの distance 0.1 なら、およそ 4 段明るくして 100 % 表示で並べても、ほとんどの人は違いに気づきません。

それ以上明るくしても、画質が急に崩れるわけではありません。まず細かい粒子 (写真にもともとある微細なノイズ) が失われて暗部が少しずつなめらかになり、強い圧縮でよく見られるブロックノイズが現れるのは、さらにその先です。

そのため、暗部が元の TIFF よりきれいに見えるときは、かえって注意が必要です。distance 0.7 あたりから起こることがありますが、画質が良くなったのではなく、粒子が消えたためにきれいに見えているだけです。反対に、粒子が粗くなってシャープに見えることもありますが、それは見かけだけの質感で、ディテールが増えたわけではありません。

以下では、こうした違いを実際の写真でお見せします。書き出しの設定と distance の選び方だけを手短に知りたい方は、[変換の前に決める 2 つのこと](two_choices.ja.md)をご覧ください。

## distance ごとに明るくできる段数

次の表は、非常に高い画質を保ったまま写真を何段まで明るくできるかを、distance ごとにまとめたものです。「非常に高い画質」とは、同じだけ明るくした TIFF と比べて、[SSIMULACRA 2](https://github.com/cloudinary/ssimulacra2) のスコアが 80 以上になることを指します。スコアの読み方は、[このあと](#図の中のスコア)説明します。

| distance | 明るくできる段数 |
|---|---|
| 0 | TIFF と同じだけ (ロスレス) |
| 0.05 | 5 段 |
| **0.1** | **4 段 (おすすめ)** |
| 0.2〜0.3 | 2〜3 段 |
| 0.5 | 1〜2 段 |
| 0.7〜1 | 明るくするのには向きません。そのままなら、通常の表示サイズでは同じに見えます |
| 1 より大きい値 | 明るくしなくても、違いが見えることがあります |

表の数値は、ほぼすべての写真で保てた段数です。**圧縮しやすい写真なら、表の数値を超えて明るくできます。** 下の図の最後の写真は粒子が少なく、distance 0.1 でも 7 段まで明るくできました。

[![2〜7 段明るくした 6 枚の写真を、TIFF、JXL 0.1、JPEG 100 で比較](images/distances_summary_ja.webp)](images/distances_summary_ja.webp)

上の図は、6 枚の写真を 2〜7 段明るくして、TIFF、JXL 0.1 (distance 0.1 の JXL)、JPEG 100 (画質 100 の JPEG) を比べたものです。3 段までは 3 つとも同じように見え、ファイルは JXL が最も小さくなります。4 段からは JPEG の暗部に斑点が出はじめ、6 段ではディテールも失われます。

測定には 16 ビットの写真 10 枚を使い、明るくしても白飛びしない暗部で比べました。JXL と JPEG は、どれも 16 ビットの TIFF から直接作っています。表に数値が 2 つある行では、小さいほうはほぼすべての写真で、大きいほうは 10 枚中 7 枚以上で保てた段数です。ネガフィルムのスキャンについては、[フィルムスキャンのページ](film_scans.ja.md)をご覧ください。

作者自身も、どれがどのファイルかわからないようにして見比べてみました。3 段では distance 0.1 と TIFF を見分けられず、4 段では 3 回のうち 2 回、見分けることができました。

## 図の中のスコア

このあとの図では、拡大した部分の隅にスコアが入っています。これは SSIMULACRA 2 で測った値で、同じだけ明るくした TIFF にどれだけ近いかを表し、数値が高いほど TIFF に近いことを意味します。80 以上なら、ほとんどの人は違いに気づきません。60 前後ではディテールが少し失われ、40 前後になると違いが見てわかるようになります。

ただし、スコアはあくまで目安です。数ポイントの差に意味はありませんし、同じスコアでも見え方が違うことがあります。画質が落ちるとき、JXL はなめらかになり、JPEG はノイズが増えるというように、変わり方が違うからです。また、スコアは写真全体ではなく、拡大した部分の近くにある暗部の 300 × 240 ピクセルで測っています。

## 暗部のディテールはどこまで残るか

[![3〜7 段明るくした 5 枚の写真。スコア 80、60、40 に最も近い JXL と JPEG を、ファイルサイズとともに表示。4 段以上では、スコア 80 に届く JPEG がない](images/distances_levels_ja.webp)](images/distances_levels_ja.webp)

写真ごとに、スコアが 80、60、40 に最も近い JXL と JPEG を、ファイルサイズとともに並べました。同じスコアになる distance は写真や明るくする段数によって大きく変わるので、図の中の数値は設定のおすすめではなく、画質の落ち方を見るための例です。比べているのは、オレンジ色の枠で示した暗部です。上段の JXL と下段の JPEG を見比べると、画質の落ち方が違うことがわかります。JXL はなめらかになって粒子やディテールが失われるのに対し、JPEG にはノイズやブロック、本来はないディテールが加わります。そのため JPEG は、実際よりもシャープに見えることがあります。

同じファイルサイズで比べると、ここに挙げたどの写真でも JXL のほうがスコアが高く、大差がつくことも珍しくありません。さらに、JPEG は画質を最高にしても限界があります。画質 100 でも耐えられるのは 2〜3 段までで、4 段以上ではスコア 80 に届く JPEG がありません。一方、ロッシーで最も高画質な JXL (distance 0.05) は 5 段まで耐えられます。

## すべての distance を写真ごとに見る

ここからは、写真ごとにすべての distance の結果を並べます。オレンジ色の枠で示した場所を 200 % に拡大していて、上の段がそのままの TIFF と明るくした TIFF、その下が明るくした各ファイルです。各ファイルの隅の数字が、先ほど説明したスコアです。ファイルサイズは Windows で表示されるファイル全体の大きさで、TIFF は ZIP 圧縮です。前の 2 つの図では 1 MB を 100 万バイトとし、TIFF も非圧縮なので、そちらの数値のほうが少し大きくなっています。大きさの目安として、JPEG 95 は JXL 0.3 と、JPEG 90 は JXL 0.5 とほぼ同じファイルサイズになります。JPEG はすべて 4:4:4 (色情報を間引かない設定) です。

**図をクリックすると、TIFF と各ファイルを交互に表示するアニメーションが開きます。** アニメーションは英語版と共通のため、中の文字は英語です。

<details>
<summary><b>+2 段 — “The Cake Wears the Crown”</b></summary>

<sub>Nikon D810 · 56 mm · f/11 · 1/125 s · ISO 1100 · フラッシュ</sub>

リボンの上の黒い部分を拡大しています。distance 0.5 以上では、粒子が粗くなると同時に、目立たなくなっていきます。

[![黒を背景にした金色のリボン (2 段明るくしたもの)](images/distances_cake_ja.webp)](images/distances_cake_moving.webp)

▶ **[切り替えて見る](images/distances_cake_moving.webp)** (アニメーション、1 MB) · <sub>[静止画](images/distances_cake_ja.webp)</sub>

</details>

<details>
<summary><b>+3 段 — “Under the Eaves”</b></summary>

<sub>Nikon Z 8 · 50 mm · f/5.6 · 1/60 s · ISO 160</sub>

軒下の暗い部分です。distance 0.3 までは TIFF と変わりませんが、1 では粒子がなくなり、JPEG 90 ではしみのようなむらが出ています。

[![寺の軒と赤い提灯 (3 段明るくしたもの)](images/distances_temple_ja.webp)](images/distances_temple_moving.webp)

▶ **[切り替えて見る](images/distances_temple_moving.webp)** (アニメーション、1 MB) · <sub>[静止画](images/distances_temple_ja.webp)</sub>

</details>

<details>
<summary><b>+4 段 — “Harvest Blue”</b></summary>

<sub>Nikon Z 7 · 180 mm · f/2.8 · 1/4000 s · ISO 64</sub>

右上の黒い部分と塗装面に注目してください。distance 0.5 以上ではどちらもぼやけ、JPEG では緑がかった斑点が出ています。

[![コンバインの暗い部分 (4 段明るくしたもの)](images/distances_harvester_ja.webp)](images/distances_harvester_moving.webp)

▶ **[切り替えて見る](images/distances_harvester_moving.webp)** (アニメーション、0.8 MB) · <sub>[静止画](images/distances_harvester_ja.webp)</sub>

</details>

<details>
<summary><b>+5 段 — “Where the Path Bends”</b></summary>

<sub>Nikon Z 7 · 35 mm · f/9 · 1/125 s · ISO 64</sub>

真っ黒に見えていた場所に、丸まった草の葉が写っています。その奥の暗い部分は、distance 0.1 までは TIFF と変わらず、JPEG 95 と 90 ではまだらになっています。

JXL 0.3 (スコア 69) と JPEG 100 (スコア 66) は、スコアがほぼ同じでも見え方が違う例です。JXL 0.3 は拡大した部分の上のほうが少しぼやけているのに対し、JPEG 100 には一様なノイズが乗っていて、こちらのほうが自然に見えるかもしれません。ただし、そのノイズの一部は TIFF にはないもので、ファイルも 3 倍の大きさ (17 MB に対して 51 MB) です。どちらよりも TIFF に近いのは、JXL 0.1 (スコア 84、31 MB) です。

[![日陰の丸まった草 (5 段明るくしたもの)](images/distances_grass_ja.webp)](images/distances_grass_moving.webp)

▶ **[切り替えて見る](images/distances_grass_moving.webp)** (アニメーション、1 MB) · <sub>[静止画](images/distances_grass_ja.webp)</sub>

</details>

<details>
<summary><b>+6 段 — “Rust at the Anchor”</b></summary>

<sub>Nikon Z 7 · 35 mm · f/4.5 · 1/2000 s · ISO 64</sub>

ここまで明るくすると、distance 0.05 でも限界です。とはいえ、違いが出るのは最も暗い部分だけで、よく見なければわかりません。0.1 もまだ使えるかもしれませんが、0.3 は明らかにぼやけ、JPEG には灰色のむらが出ています。

[![船腹のさびた錨 (6 段明るくしたもの)](images/distances_anchor_ja.webp)](images/distances_anchor_moving.webp)

▶ **[切り替えて見る](images/distances_anchor_moving.webp)** (アニメーション、0.9 MB) · <sub>[静止画](images/distances_anchor_ja.webp)</sub>

</details>

<details>
<summary><b>+7 段 — “Before the City Wakes”</b></summary>

<sub>Nikon Zf · 70 mm · f/2.8 · 1/1600 s · ISO 100</sub>

真っ黒に見えていた壁の、窓の部分です。distance 0.05 は TIFF と同じに見え、0.1 はわずかになめらかになる程度ですが、0.3 では粒子がなくなります。JPEG では窓が緑色になり、100 では斑点が、90 ではブロックが見えます。この写真は粒子が少ないのでここまで明るくできますが、たいていの写真はこれほど耐えられません。

[![壁の暗い窓 (7 段明るくしたもの)](images/distances_towers_ja.webp)](images/distances_towers_moving.webp)

▶ **[切り替えて見る](images/distances_towers_moving.webp)** (アニメーション、0.8 MB) · <sub>[静止画](images/distances_towers_ja.webp)</sub>

</details>

<details>
<summary><b>モノクロ — “The Mountain Looks In”</b></summary>

<sub>Nikon Z 7 · 170 mm · f/16 · 1/60 s · ISO 64</sub>

カラーの写真をモノクロにし、青を暗くしたものです。100 % 表示で、帯ごとに別のファイルから切り出しています。雪の上の空を見ると、JPEG 100 には細かなざらつきが、JPEG 95 にはブロックが出ています。

[![雪山の上の空を 5 本の帯で比較。帯ごとに別のファイル](images/distances_sky_bars_ja.webp)](images/distances_sky_moving.webp)

▶ **[切り替えて見る](images/distances_sky_moving.webp)** (アニメーション、0.3 MB)

</details>

← [JXL Photo](../README.ja.md) · [全ページ一覧 (英語)](README.md)
