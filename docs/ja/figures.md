# 論文の図

> 食い違いがあれば、[英語版](../figures.md) が正しいものとします。

同じ図の定義から、論文に入れる静的な図（PDF、SVG、PNG）と、発表用のアニメーション（PowerPointの部品）を作る。
構成図や概念図はManimのシーン、実験結果のグラフはMatplotlibの関数として書く。

![同じ定義から作った図](../../examples/paper/figures/overview.png)

動く見本は [examples/paper](../../examples/paper) にある。データはすべて架空のもの。

## 使い方

論文のフォルダに `manim-studio.toml` を置く。スライドと同じファイルでよい。

```toml
[paper]
style = "ieee"                  # 投稿先。段の幅、書体、文字の大きさが決まる（下の表）
out = "figures"                 # 図を置くフォルダ。省略時は figures
main = "main.tex"               # 挿入コードのパスは、このファイルのある場所から数える

[figures.overview]
source = "figures/src/overview.py"
scene = "Overview"              # Manimのシーン
width = "double"                # "single"（1段）、"double"（2段）、または "8cm" のような長さ
height = "1.25in"
caption = "Overview of the network."

[figures.training]
source = "figures/src/plots.py"
plot = "training"               # Matplotlibの関数
height = "2.0in"                # width の省略時は "single"

[parts.overview]                # 同じ図を、発表用のアニメーションとしても使う
figure = "overview"
```

```bash
manim-studio figure             # 変わった図だけを作り直し、すべての図を検査する
manim-studio figure overview    # 図を絞る。--force で必ず作り直す
manim-studio latex overview     # LaTeXの挿入コードを表示する
manim-studio insert overview    # 発表用の部品をスライドに置く。以後は sync で更新する
manim-studio status             # 何が古いかを見る（何も実行しない）
```

`figure` の終了コードは、0が問題なし、3が「作れたが、検査で誤りが見つかった」、1が「作れなかった」。（2は、コマンドの
書き方の間違い。）

`caption` はLaTeXとして書く（数式も `\cite` も使える。`%` だけは自動で `\%` になる）。`alt` は普通の文章で書く。

### Manimのシーン

```python
from manim import *
from manim_studio.figure import center_in, style, tint


class Overview(Scene):
    def construct(self):
        frame = Rectangle(width=0.8, height=0.45, fill_color=tint(style.colors[0]), fill_opacity=1)
        label = center_in(Text("Encoder"), frame)
        self.next_section("encoder")  # 発表用では、ここが1クリックになる
        self.play(FadeIn(frame, label))
```

- **1単位は1インチ。** `font_size` と `stroke_width` はポイント。Matplotlibと同じ数え方で、印刷したときの実寸になる。
- **論文の図は、シーンの最後の状態。** アニメーションのない、`self.add(...)` だけのシーンでもよい。
- 文字の書体と大きさ、線の太さ、黒い線と文字は、指定しなくても投稿先に合う。Manimの既定の間隔（`buff`）は動画向けで
  広すぎるので、`buff=0.1` のように書く。
- `style.width` と `style.height` は、余白を除いた図の大きさ。間隔をここから計算すると、同じコードが別の投稿先の
  段の幅にも収まる（見本の `overview.py`）。
- `style.colors` は配色、`style.ink` は文字と線の色、`style.small_size` は小さい文字の大きさ。`tint(色)` は、文字を
  載せられる淡い塗りの色。
- `center_in(文字, 図形)` は、大文字の高さを基準に中央へ置く。複数行の文字は、1行ずつ中央にそろえる。`move_to` は
  字形全体の中央を合わせるので、隣り合う箱で文字の上下がずれる（「Input」の p のように、下に伸びる字があるとき）。
- 線の上に文字を置くときは、`BackgroundRectangle(文字, fill_opacity=1)` を敷く。既定は半透明で、線が透けて残る。

### Matplotlibの関数

```python
from manim_studio.figure import step


def training(fig):  # 大きさの決まった Figure を受け取る
    ax = fig.subplots()
    ax.set(xlabel="Epoch", ylabel="Error")
    step("axes")  # 発表用では、ここまでが1クリック目。論文では何もしない
    ax.plot(epochs, baseline, label="Baseline")
    step("baseline")
    ax.plot(epochs, proposed, label="Proposed")
```

- 書体、大きさ、配色、線種は設定済み。利用者の `matplotlibrc` は読まない。
- `style.va` は、数字がちょうど中央に来る `va` の値。マス目の中の数字に使う。書体によって違う。
- 線は、色と線種の両方が変わる。白黒で印刷しても区別できるようにするため。
- 発表用の1クリック目は全体が浮かび、2クリック目からは、足したものが左から右へ現れる。軸の範囲と配置は、最初から
  最後の図と同じ。`step` の後に既存の線の色などを変えたり、消したりしても、途中の画面には反映されない。

## 投稿先のスタイル

段の幅は、LaTeXのクラスで測った値か、公式の書式の値。規定の幅より広い図は、LaTeXで縮めるか、はみ出す。

| `style` | `"single"` | `"double"` | 書体 | 出典 |
|---|---|---|---|---|
| `ieee` | 252 pt | 516 pt | Times | IEEEtranで実測。[Resolution and size](https://journals.ieeeauthorcenter.ieee.org/create-your-ieee-journal-article/create-graphics-for-your-article/resolution-and-size/) の図の幅は3.5 inと7.16 in |
| `acm-sigconf` | 241.147 pt | 506.295 pt | Linux Libertine | acmartで実測 |
| `acm-sigplan` | 240.945 pt | 505.89 pt | 同上 | 同上 |
| `acm-tog` | 243.147 pt | 510.295 pt | 同上 | 同上（acmtog） |
| `acm-small`、`acm-large` | 395.82 pt、452.295 pt | なし | 同上 | 同上 |
| `neurips` | 5.5 in | なし | Times | NeurIPS 2026の書式 |
| `iclr` | 5.5 in | なし | Times | ICLR 2026の書式 |
| `icml` | 3.25 in | 6.75 in | Times | ICML 2026の書式 |
| `cvpr` | 3.25 in | 6.875 in | Times | [cvpr-org/author-kit](https://github.com/cvpr-org/author-kit) |
| `aaai` | 3.3125 in | 7 in | Times | AAAI-26のAuthor Kit。**図の文字は9 pt以上** |
| `acl` | 7.7 cm | 16 cm | Times | [ACLPUBの書式](https://acl-org.github.io/ACLPUB/formatting.html) |

確認日は2026-12-27。規定は毎年変わるので、投稿の前に公式の書式を確かめる。違っていたら `single` と `double` を書けば
上書きできる。表にない投稿先や学位論文も、近いスタイルに幅を書いて使う。

`[paper]` にも `[figures.<id>]` にも書ける設定:

| 設定 | 既定 | 意味 |
|---|---|---|
| `font` | 上の表 | 名前、または候補の一覧。最初に見つかったものを使う。Matplotlibでは、足りない文字を残りの書体で補う（例: `["Times New Roman", "IPAexMincho"]`。PostScript系の書体は補いに使わない） |
| `tex_preamble` | newtx（ACMはlibertineも） | Manimの `Tex` と `MathTex` の書体。本文の数式がComputer Modernなら `"\\usepackage{amssymb}"`。`font` を変えたら、これも変える |
| `font_size` | 9（ACMは8） | 文字の大きさ。目盛りと凡例は1 pt小さい |
| `min_font_size` | 7（AAAIは9） | これより小さい文字は誤りにする |
| `line_width` | 0.8 | 線の太さ |
| `min_line_width` | 0.5 | これより細い線は注意にする |
| `margin` | 2 | 図の周りの余白（ポイント） |
| `palette` | `"okabe-ito"` | `"gray"`、または `["#0072B2", …]` |
| `dpi` | 600 | PNGと、ベクターにできない部分の解像度 |
| `min_dpi` | 300 | 図に入れる写真の、最低の解像度 |
| `single`、`double` | 上の表 | 段の幅 |

このうち、投稿先が決めているのは、段の幅、書体（IEEEとAAAIでは推奨の1つ）、AAAIの9 pt、AAAIとICMLの線0.5 pt以上、IEEEの
300 dpi（カラー、グレースケール）と600 dpi（線画）、Type 3フォントの禁止（NeurIPS、AAAI）。ほかはこのツールが選んだ値。
IEEEは図の文字を約9〜10 ptとしているが、最低値は決めていない。

`"okabe-ito"` の並びは、隣り合う2色が色覚の型によらず区別できることを計算で確かめた。橙と水色は白地に対する
コントラストが低いので、線だけに頼らず、名前を線の近くに書く。

## 検査

作った図を、文字のある画像とない画像に分けて比べ、PDFの中身も調べる。ManimでもMatplotlibでも同じ。

| 名前 | 段階 | 見つけるもの | 直し方 |
|---|---|---|---|
| `text-overlap` | 誤り | 文字どうしの重なり | 離す。目盛りなら間引くか、回す |
| `text-crossed` | 誤り | 文字の後ろを通る線、縁、写真 | 文字を動かすか、`BackgroundRectangle`（`fill_opacity=1`）を敷く |
| `text-hidden` | 誤り | 図形の下に隠れた文字 | 描く順を変える |
| `text-overflow` | 誤り | 箱からはみ出した文字（Manim） | 箱を広げる |
| `text-tight` | 注意 | 箱の縁から1 pt未満の文字（Manim）、横に近く並び、つながって読める文字（間隔が文字の大きさの0.2倍未満） | 離す |
| `text-small` | 誤り | `min_font_size` より小さい文字。添字は数えない | 大きくする |
| `text-size-unknown` | 注意 | `Transform` で別の文字に変わり、大きさが分からない | `ReplacementTransform` を使う |
| `low-contrast` | 誤り、注意 | 背景に溶けた文字（1.5未満は誤り、3未満は注意） | 色を変える |
| `arrow-hidden` | 誤り | 後から描いた図形の下に隠れた矢じり（Manim。3Dは除く） | 描く順か `z_index` を変える |
| `outside` | 誤り | 図の外へのはみ出し | 縮めるか、動かす |
| `invisible` | 誤り、注意 | 何も見えない図（誤り）、後ろと同じ色で見えない線や図形（注意。Manim） | 色を変えるか、消す |
| `thin-line` | 注意 | `min_line_width` より細い線 | 太くする |
| `low-resolution` | 誤り | 印刷する大きさで `min_dpi` に足りない写真 | 元の画像を大きくする |
| `empty-margin` | 注意 | 使っていない余白。合う高さも示す | `height` を直すか、幅いっぱいに使う |
| `font-type3`、`font-not-embedded`、`font-damaged` | 誤り | 投稿先が受け付けない、または読めないフォント | 別の書体にする |
| `page-size` | 誤り | 指定と違う大きさのPDF | 不具合の可能性が高い |
| `missing-glyph` | 誤り | 書体にない文字（Matplotlib） | 書体か文字を変える |
| `layout` | 誤り | 軸や凡例を置く場所がない（Matplotlib） | 図を大きくするか、減らす |
| `color-only` | 注意 | 白黒にすると同じに見える線、点、棒（Matplotlib） | 線種、印、`hatch` を変える |
| `bar-cut` | 注意 | 根元が軸の範囲の外にあり、長さの比が正しく見えない棒（Matplotlib） | 軸を0から始めるか、点で描く |
| `python-warning` | 注意 | 図のコードが出した警告（0の対数など） | 原因を直す |

結果は `ファイル:行: error: 説明 [名前]` の形で出る。行は、その文字や図形を作った場所。

意図して残すものは、図ごとに `allow = ["text-crossed"]` と書く。検査は続き、`allowed` として表示と記録に残る。

**検査で分からないこと:** 内容の正しさ、分かりやすさ、線どうしの交差、文字を含まない図形の重なり、箱に届かない矢印、文字と
線の近すぎ、間隔のそろい方、軸の範囲で切れたデータ、軸の名前や単位の書き忘れ、`imshow` で描いた2次元の配列（白黒の写真を
含む）の解像度。必ず画像を見て確かめる。

## 記録と再現

図のフォルダに `manim-studio.json` ができる。図ごとに、ソースのファイルと関数名、コードのハッシュ、読み込んだデータと
作ったファイルのSHA-256、スタイル、書体、ライブラリの版、検査の結果を記録する。図と一緒にGitに入れる。

- 作り直すのは、コード、読んだデータ、スタイル、ライブラリの版のどれかが変わったとき。
- 図を手で直していたら、上書きせずに止まる。手直しを捨ててよければ `--force` を付ける。
- 読んだデータは、`figure` の結果に `made from …` と出る。コードがフォルダの中身を一覧したら（`glob` など）、ファイルの
  追加と削除にも気づく。Pythonの外で読むファイル（HDF5など）と、有無だけを調べたファイル（`exists()`）は気づけないので、
  `inputs = ["results/raw.h5"]` と書く。
- 書体を後から入れたことには気づけない。`--force` で作り直す。
- 同じ環境なら、同じコードとデータから、1バイトも違わないファイルができる。日付、名前、場所は書き込まない。
  書体やライブラリの版が違うPCでは、見た目が少し変わりうる。

## LaTeX、VS Code、ほかのツールとの連携

**LaTeX:** `manim-studio latex` は、2段の図なら `figure*`、ACMなら `\Description` も含めて出力する。`alt` に図の説明を
書いておくと、`\Description` に入る。図は段の幅ちょうどに作るので、`\includegraphics` で縮小しない。縮めると、文字も
検査した大きさより小さくなる。

**VS Code:** 見本の [tasks.json](../../examples/paper/.vscode/tasks.json) を論文のフォルダに置くと、検査の結果が［問題］の
一覧に出て、コードの行へ移れる。LaTeX Workshopは、一度ビルドすると取り込んだPDFも監視する。`autoBuild.run` が既定の
`onFileChange` なら、図を作り直すと原稿も組み直されるはず（拡張機能のコードで確認。画面では未確認）。

**MakeやSnakemakeなど:** `manim-studio figure training --force` を呼ぶ。終了コードか `--json` の結果を使う。

## 限界

- Manimの図の文字は、輪郭（パス）になる。書体の埋め込みは要らないが、PDFの中で検索や選択ができない。IEEEとACMは輪郭の文字を
  認めている。PostScript系のOpenType書体（Linux Libertineなど）を使ったMatplotlibの図も同じ。Matplotlibがこの書体を
  PDFの規格に合わない形で埋め込むため。
- 点の集まり（`PMobject`）と、画像で色を付けた図形は、ベクターにできないので断る。
- 3Dのシーンはベクターで描けるが、面が多いとファイルが大きくなる。
- 図の題名、記号の説明、色の意味の一貫性は、人が確かめる。
