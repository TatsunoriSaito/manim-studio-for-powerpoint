# Manim Studio for PowerPoint

[Manim](https://www.manim.community/) のアニメーションを、普通のPowerPointスライドに「部品」として置くツールです。クリックで段階的に
再生でき、コードを直したら1つのコマンドで差し替えられます。

[English](README.md) · [使い方](docs/ja/user-guide.md) · [論文の図](docs/ja/figures.md) · [見本のスライド](examples/demo)

![見本のスライドをクリックで再生した様子](docs/images/demo.gif)

このスライドの題名と文章は、PowerPointで編集できる普通の文字です。Manimで作ったのは図だけです。見本の
[examples/demo/demo.pptx](examples/demo) は、このツールもManimもPythonもないPCで再生できます。

## なぜ作ったか

数式の変形、アルゴリズムの収束、少しずつ組み上がるネットワークなど、PowerPointでは描きにくい動きをManimは描けます。しかし、
発表全体をManimで作ると、題名を1つ直すにもコードの変更が要ります。動画にして手で貼ると、コードを直すたびに、書き出し、削除、
挿入、大きさ合わせ、クリック順の設定をやり直すことになります。

このツールでは、文章とレイアウトはPowerPointで、動く図だけをPythonで作ります。どのシーンがどの部品かを1つの設定ファイルに書いておき、
`manim-studio sync` でスライドを最新にします。

## 仕組み

シーンの `self.next_section()` の1区切りが、1クリックになります。

```python
class Derivative(Scene):
    def construct(self):
        self.next_section("curve")  # 1クリック目
        self.play(Create(axes), Create(curve))
        self.next_section("secant")  # 2クリック目
        self.play(Create(secant))
```

スライドの隣に `manim-studio.toml` を置きます。

```toml
deck = "talk.pptx"

[parts.derivative]
source = "scenes/derivative.py"
scene = "Derivative"
```

最初に1回だけ挿入し、あとは `sync` を実行します。

```bash
manim-studio insert derivative --slide 3
manim-studio sync
```

`sync` は、コード、データ、設定が変わったシーンだけを描き直し、使っているすべてのスライドで差し替えます。位置、大きさ、重なり順、
クリックの順序、PowerPointで付けた効果とトリガーは変わりません。

| 変更前 | コードの `10` を `4` にして `manim-studio sync` |
|---|---|
| ![正弦波10個の図](docs/images/sync-before.png) | ![正弦波4個になった同じスライド](docs/images/sync-after.png) |

- **部品は1つのオブジェクトです。** 移動、拡大縮小、コピー、スライドの複製が普通にできます。
- **PPTXだけで再生できます。** 埋め込み動画とPowerPointの標準の効果だけで作り、マクロは使いません。
- **PDFは1スライド1ページで、** すべての図が最終状態で出力されます。
- **元のPPTXを守ります。** 閉じているファイルはコピーを編集し、検査してから置き換えます。開いているプレゼンは、その場で変えて保存は
  しません。Ctrl+Z 1回で戻せます。
- **同じ図を論文にも使えます。** 投稿先の段の幅と書体に合わせたPDFとSVGを作り、文字の重なりや小さすぎる文字を検査します
  （[論文の図](docs/ja/figures.md)）。
- **スクリプトやAIエージェントからも使えます。** どのコマンドも `--json` で結果を返します。Claude Code用のSkillもあります。ツール自体は
  AIサービスを使いません。

## 必要なもの

| すること | 必要なもの |
|---|---|
| 再生 | PowerPoint。Windows版のMicrosoft 365で確認済み。Mac版、Web版、LibreOfficeは未確認 |
| 部品の挿入と更新 | **Windows版のPowerPoint**（デスクトップ版）。Microsoft 365の64ビット版で確認済み |
| シーンの描画、論文の図 | Python 3.11以上とManim Community 0.22.1以上（WindowsまたはLinux）。`Tex` と `MathTex` を使うならLaTeX |

Windowsだけでも、WSL 2とWindowsの組み合わせでも動きます。Windowsのない環境で使えるのは `render` と `figure` だけです。macOSには
対応していません。

## インストール

Windowsで、新しい仮想環境に入れます。WSL、conda、LaTeXについては [使い方](docs/ja/user-guide.md#セットアップ) にあります。

```bash
py -m venv manim-env
manim-env\Scripts\activate
pip install "manim-studio-for-powerpoint[render] @ git+https://github.com/TatsunoriSaito/manim-studio-for-powerpoint"
manim-studio doctor
```

> PyPIにはありません。`pip install manim-studio` で入るのは、同じコマンド名の無関係なプロジェクトです。同じ環境に両方を入れないで
> ください。

## 限界

初期の公開版です。必ず、発表に使うPCでリハーサルしてください。

- 部品は**動画**で、図形としては編集できません。その代わり、ManimのCairoレンダラーが描けるものは、3Dも含めて使えます。
- PowerPointの既定の設定では、1回のスライドショーで約31本を超えると新しい動画が再生されません（1クリックが1本）。発表するPCで設定を
  変えると、60本でも再生できました（[詳細](docs/ja/user-guide.md#動画の本数)）。
- MP4は透明にできません。シーンの背景色をスライドに合わせてください。
- 音声、繰り返し再生するステップ、ManimGL、OpenGLレンダラーには対応していません。
- 描画のとき、シーンの**Pythonコードを実行します**。信頼できるプロジェクトでだけ使ってください（[SECURITY.md](SECURITY.md)）。

## 文書

- 日本語: [使い方](docs/ja/user-guide.md)、[論文の図](docs/ja/figures.md)
- 英語: [Quick Start](docs/quickstart.md)、[User Guide](docs/user-guide.md)、[Use with AI agents](docs/agents.md)、
  [Architecture](docs/architecture.md)、[Feasibility study](docs/feasibility-study.md)、[Roadmap](docs/roadmap.md)

IssueとPull Requestは、日本語でも受け付けます（[CONTRIBUTING.md](CONTRIBUTING.md)）。

## ライセンスと商標

[MITライセンス](LICENSE)。Manimなどの依存ライブラリは別にインストールされ、それぞれのライセンスに従います。

独立したプロジェクトであり、MicrosoftおよびManim Communityとは関係がなく、承認も後援も受けていません。MicrosoftとPowerPointは、
Microsoftグループの商標です。
