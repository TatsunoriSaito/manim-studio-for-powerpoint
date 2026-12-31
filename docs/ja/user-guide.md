# 使い方

英語版の [Installation](../installation.md)、[Quick Start](../quickstart.md)、[User Guide](../user-guide.md) を日本語でまとめたものです。
食い違いがあれば、英語版が正しいものとします。

## セットアップ

必要なもの: Windows版PowerPoint、Python 3.11以上。数式を使うならLaTeX。新しい環境に入れてください。PyPIの `manim-studio` は、
コマンド名とモジュール名が同じ別のプロジェクトです。

### Windowsだけで使う

```bash
py -m venv manim-env
manim-env\Scripts\activate
pip install "manim-studio-for-powerpoint[render] @ git+https://github.com/TatsunoriSaito/manim-studio-for-powerpoint"
```

### WSLで描画し、WindowsのPowerPointを操作する

```bash
conda create -n manim-studio --override-channels -c conda-forge python=3.12 manim matplotlib-base pypdf python-pptx
conda activate manim-studio
pip install "manim-studio-for-powerpoint @ git+https://github.com/TatsunoriSaito/manim-studio-for-powerpoint"

# PowerPointを操作するためのWindows側Python（pywin32だけ）
WINHOME=$(wslpath "$(cmd.exe /c 'echo %LOCALAPPDATA%' 2>/dev/null | tr -d '\r')")
(cd "$WINHOME" && py.exe -m venv manim-studio-venv)
"$WINHOME/manim-studio-venv/Scripts/python.exe" -m pip install pywin32
```

この場所のPythonは自動で見つかります。別の場所のものを使うときは、環境変数 `MANIM_STUDIO_WINDOWS_PYTHON` に `python.exe` のパスを
設定します。condaを有効にせずに使うには、`ln -s "$(command -v manim-studio)" ~/.local/bin/` とします。

### 確認

```bash
manim-studio doctor    # 足りないものと、それが何に必要かを表示する。何も変更しない
```

## 設定ファイル

`manim-studio.toml` を、発表資料のフォルダか、その上のフォルダに置きます。

```toml
deck = "talk.pptx"          # 省略すると、PowerPointで最前面のプレゼンが対象

[defaults]                  # 省略可。部品ごとにも書ける
background = "#FFFFFF"      # スライドの背景色。既定は黒
size = "1920x1080"          # 動画の画素数（偶数）
fps = 30
timeout = 600               # 1シーンの制限時間（秒）

[parts.derivative]          # 部品のID。デッキに記録されるので、後から変えない
source = "scenes/calculus.py"
scene = "Derivative"
```

## コマンド

```bash
manim-studio insert derivative --slide 3 --left 350 --top 130 --width 580   # 最初の1回だけ
manim-studio sync        # コードを直したら、これだけ。全スライドの全コピーが対象
manim-studio status      # 何が古いか、どのスライドにあるかを見る（何も変更しない）
manim-studio render      # 描画だけ行う（PowerPoint不要）
manim-studio preview 3   # スライド3を画像にする。部品は最終状態で写る
```

- 位置と大きさはポイントで、左上が原点です（16:9のスライドは960x540）。省略すると、幅の60%で中央に置きます。
- `sync derivative` のように部品を絞れます。`--force` は変更がなくても作り直します。
- `--json` を付けると、結果を機械で読める形で出力します。失敗時の終了コードは1です。
- 描画済みの部品は `.manim-studio/parts/<ID>/` にあります。消しても `sync` で作り直せます。
- コマンドは1つずつ実行してください。

**描き直すのは**、そのシーンのコード、シーンが使う関数やモジュール、Pythonで読み込んだデータ、`manim.cfg`、設定、Manimの版のどれかが
変わったときです。LaTeXの `\input` やHDF5など、Pythonの外で読むファイルの変更には気づけないので、`--force` を使ってください。

**クリックの数を変えると**、間に挟んだ文字の順序がずれることがあります。そのときは警告に物の名前が出ます。

## シーンを書くとき

- 最初のクリックまで、部品は何も見えません。最初から見せたいものは、スライド側に置きます。
- 最後の状態が、PDFと編集画面に出ます。
- Manimの既定の線と文字は白です。白いスライドでは、色を指定してください。
- 自分の色をモジュールにまとめるときは、`look.BLUE` のように書きます。`from look import BLUE` の後に `from manim import *` があると、
  Manimの同じ名前の色に戻ります。
- クリックした直後の約0.2秒は、絵が動きません。

## 動画の本数

1クリックが動画1本です。PowerPointの既定の設定では、1回のスライドショーで約31本を超えると新しい動画が再生されません。30本を超えるデッキ
では、**発表に使うPCごとに**、［ファイル］>［オプション］>［詳細設定］>［表示］で、スライドショーのハードウェアグラフィックアクセラレータを
無効にしてください（60本の再生を確認済み）。設定はPPTXには保存されません。

## PowerPointの中から使う（アドイン）

```bash
manim-studio addin install   # 次にPowerPointを起動したときから有効。やめるときは addin remove
```

リボンに［Manim Studio］タブが増えます。［更新］は、最前面のプレゼンに `sync` を行います。［部品一覧］は、部品の状態とスライド番号を
表示し、挿入や描き直しもできます。設定ファイルがプレゼンと同じフォルダか、その上にあれば、自動で見つけます。初めてのプロジェクトでは、
Pythonコードを実行してよいかを確かめます。

作る人のためのもので、発表や閲覧だけのPCには要りません。ツールを更新したら、`addin install` をもう一度実行してください。32ビット版Officeと、
OneDrive上のプレゼンでは試していません。

## Claude Codeから使う

ツールを入れてから、Claude Codeで次を実行します。

```
/plugin install manim-studio --marketplace TatsunoriSaito/manim-studio-for-powerpoint
```

あとは研究リポジトリで、普段の言葉で頼みます。

> この結果をゼミで話します。3枚くらいのスライドにして、収束の様子はクリックで段階的に見せてください。

> results/ を更新したので、スライドの図にも反映して。

> 提案手法の構成図を、IEEEの2段幅で作って。発表でも使いたい。

## 共有する前に

PowerPointは、保存した人のアカウント名（多くはメールアドレス）をファイルに書き込みます。配布する前に、［ファイル］>［情報］>［問題の
チェック］>［ドキュメント検査］で消してください。部品に含まれるのは、部品のID、シーンと区切りの名前、大きさ、ハッシュ値だけで、
ソースコードやパスは含まれません。
