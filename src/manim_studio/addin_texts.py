"""What the add-in shows, in the language of Windows: Japanese, or English for everybody else.

"language": "en" (or "ja") in the add-in's settings.json overrides the choice.
"""

from __future__ import annotations

import ctypes

CONFIG = "manim-studio.toml"
JAPANESE = 0x11  # primary language id

EN = {
    "font": "Segoe UI",
    # the ribbon
    "group": "Manim parts",
    "update": "Update",
    "update tip": "Render what changed and replace it",
    "update help": "Brings changes to the code and data of the scenes into this presentation. "
    "Does not save it.",
    "list": "Parts",
    "list tip": "Open the list of parts",
    "list help": "Shows the state of each part and inserts parts into the slide.",
    # the window
    "part": "Part",
    "state": "State",
    "slides": "Slides",
    "sync": "Update",
    "insert": "Insert",
    "redraw": "Redraw",
    "reload": "Refresh",
    "stop": "Stop",
    "not placed": "not inserted",
    "out of date": "out of date",
    "up to date": "up to date",
    "project": "Project: {name}",
    "choose": "Choose the project…",
    "choose for": "Choose the project of {deck}",
    # messages
    "unsaved": "Not saved yet. Look at the result, then save it (Ctrl+Z undoes it).",
    "no deck": "Open a presentation in PowerPoint, and close any dialog. In Protected View, press "
    "Enable Editing first.",
    "no project": f"The project of this presentation is not known. Choose its {CONFIG} with the "
    "link above.",
    "not beside": f"There is no {CONFIG} in the folder of this presentation or above it. If it is "
    "somewhere else, choose it with the link above.",
    "no slide": "Show the slide that should get the part, in Normal view.",
    "error": "Error: {text}",
    "warning": "Note: {text}",
    "trust": "This runs the Python code of the following project on this computer.\n\n{project}\n\n"
    "Did you write it, or do you trust it?",
    "inserted": "Inserted {part} on slide {slide}.",
    "replaced": "Replaced: {places}",
    "place": "{part} (slide {slide})",
    "and": ", ",
    "nothing": "There was nothing to replace.",
    "stopped": "Stopped. The presentation has not been changed.",
    "looking": "Looking…",
    "preparing": "Preparing…",
    "rendering": "Rendering {part}",
    "applying": "Updating PowerPoint…",
}
JA = {
    "font": "Yu Gothic UI",
    "group": "Manimの部品",
    "update": "更新",
    "update tip": "変わった部品を描き直して差し替える",
    "update help": "シーンのコードやデータの変更を、このプレゼンに反映します。保存はしません。",
    "list": "部品一覧",
    "list tip": "部品一覧を開く",
    "list help": "部品の状態を確かめ、スライドに挿入します。",
    "part": "部品",
    "state": "状態",
    "slides": "スライド",
    "sync": "更新",
    "insert": "挿入",
    "redraw": "描き直す",
    "reload": "再読み込み",
    "stop": "中止",
    "not placed": "未挿入",
    "out of date": "要更新",
    "up to date": "最新",
    "project": "プロジェクト: {name}",
    "choose": "プロジェクトを選ぶ…",
    "choose for": "{deck} のプロジェクトを選ぶ",
    "unsaved": "まだ保存していません。内容を確かめて保存してください（Ctrl+Zで戻せます）。",
    "no deck": "PowerPointでプレゼンを開いてください。ダイアログが開いていれば、閉じてください。"
    "保護ビューのときは、［編集を有効にする］を押してください。",
    "no project": f"このプレゼンのプロジェクトが分かりません。上のリンクから {CONFIG} を"
    "選んでください。",
    "not beside": f"プレゼンと同じフォルダ、またはその上に {CONFIG} がありません。"
    "別の場所にあるときは、上のリンクから選んでください。",
    "no slide": "標準表示で、挿入先のスライドを表示してください。",
    "error": "エラー: {text}",
    "warning": "注意: {text}",
    "trust": "次のプロジェクトにあるPythonのコードを、このPCで実行します。\n\n{project}\n\n"
    "自分で書いたもの、または信頼できるものですか？",
    "inserted": "{part} をスライド{slide}に挿入しました。",
    "replaced": "差し替えました: {places}",
    "place": "{part}（スライド{slide}）",
    "and": "、",
    "nothing": "差し替えるものはありませんでした。",
    "stopped": "中止しました。プレゼンは変わっていません。",
    "looking": "確認中…",
    "preparing": "準備中…",
    "rendering": "描画中: {part}",
    "applying": "PowerPointに反映中…",
}


def texts(settings: dict) -> dict[str, str]:
    language = settings.get("language")
    if language not in ("en", "ja"):
        shown = ctypes.windll.kernel32.GetUserDefaultUILanguage()
        language = "ja" if shown & 0x3FF == JAPANESE else "en"
    return JA if language == "ja" else EN
