# zeta-chat-transcriber

[日本語](#日本語) | [English](#english)

---

## 日本語

AIキャラクターチャットアプリ **Zeta** の画面録画動画からトーク本文だけを正確に文字起こしし、Zeta所定のテキスト形式（`@キャラクター名: `、`@ユーザー名: `、`@: `、`*描写*`）に整形して、ワンタップコピーボタンと `.txt` 保存機能を備えた単一HTMLビューア（`.html`）として出力する Agent Skill です。

### 主な特徴

- **差分抽出による高精度なフレーム選抜**: 上部ステータスバー・下部入力欄・右スクロールバーをマスク除外し、中央のチャット領域の変化だけを検出して静止フレームを間引きます。速いスクロール区間の高fps再抽出や、縦長画面の上下2分割クロップにも対応しています。
- **文字色に基づく厳密なZeta形式整形**: カギ括弧の有無で推測せず、画面上の文字色（白文字＝セリフ、薄字＝`*...*` 描写・地の文）を基準に整形します。UI要素や透かし（`zeta`）は自動で除外します。
- **機械検証＋ダークUIのHTMLビューア出力**: 全角記号（`＠`、`：`、`＊`）の混入やスペース漏れ、`*` の閉じ忘れを自動検証したうえで、Markdown変換やコピー崩れを防ぐコピーボタン付きHTML（日本時間 `Asia/Tokyo` のタイムスタンプ付き）を生成します。

### ディレクトリ構成

```text
zeta-chat-transcriber/
├── SKILL.md                        # スキル本体（手順・ルール・注意点）
├── scripts/
│   ├── extract_frames.py           # 差分抽出・高fps再抽出・縦長分割スクリプト
│   ├── validate_transcript.py      # Zeta形式の機械検証スクリプト
│   └── build_html.py               # コピー／.txt保存ボタン付きHTML生成スクリプト
├── README.md
└── LICENSE
```

### 前提環境・対応ツール

- **AI エージェント環境**: Python スクリプトを実行でき、切り出した静止画フレームを直接視覚認識できるマルチモーダルな AI エージェント／コード実行環境（例: Claude Code、Antigravity、Cursor、Codex、コード実行機能付きの AI チャット等）が必要です。
  - コード実行機能のない通常のチャット欄に `SKILL.md` だけを貼り付けても、同梱スクリプトは動作しません。
- **Python**: Python 3.9 以上
- `scripts/extract_frames.py` を使用する場合:
  ```bash
  pip install opencv-python numpy
  ```
  - ネットワーク制限などで `opencv-python` を導入できない環境では、`ffmpeg` によるフレーム切り出しへフォールバックする手順を `SKILL.md` に含めています。
  - `validate_transcript.py` および `build_html.py` は Python 標準ライブラリのみで動作します。

### 導入方法

お使いの AI エージェント／チャットツールのスキル配置先へ本リポジトリを配置してください。

```bash
git clone https://github.com/notKna/zeta-chat-transcriber.git
```

または GitHub の **Code > Download ZIP**（もしくは Releases の配布 ZIP）からダウンロードし、`SKILL.md` と `scripts/` をまとめてスキルのアップロード先・設定フォルダへ配置します。

> **ZIP 展開時の注意**: GitHub の **Code > Download ZIP** で取得したファイルは `zeta-chat-transcriber-main/` で一段ラップされています。お使いのツールが ZIP またはフォルダ直下に `SKILL.md` を要求する場合は、中の `SKILL.md` と `scripts/` を取り出して配置（または再圧縮）してください。

### 使い方

Zeta の画面録画動画（`.mp4` / `.mov` 等）を添付して、エージェントに次のように依頼します。

- 「このZetaの画面録画を文字起こしして」
- 「添付したZetaのトーク録画からログを抽出して、Zeta形式に整形して」

#### 出力フォーマット例

```text
@: *静かな雨音が窓を叩いていた。*

@キャラクターA: あ、あの……少しよろしいでしょうか……。

*キャラクターAは手元の書類を握りしめ、視線を往復させた。*

@ユーザー名: *書類に目を落とし、静かに頷く。*

ええ、構いませんよ。見せてください。
```

### 録画のコツとプライバシー上の注意

- **通知をオフにして録画する**: 録画中に他アプリの通知バナーや個人情報が映り込まないよう、おやすみモード／機内モード等で通知を切ってから録画してください。
- **スクロールはゆっくり一定に**: 速すぎるスクロールはモーションブラーや行飛びの原因になります。一定の速度でゆっくりスクロールすると文字起こし精度が安定します。
- **AI サービスの学習設定を確認する**: 画面録画を外部の AI サービスへアップロードして処理する性質上、プライバシー保護のため利用中の AI ツールのデータ利用・学習オプトアウト設定を事前にご確認ください。

### 同梱スクリプトの単体利用

```bash
# 1. 中央チャット領域の差分で重要フレームを抽出
python3 scripts/extract_frames.py recording.mp4 -o ./work/frames

# （任意）速いスクロール区間だけ高fpsで再抽出 / 縦長画面の上下分割
python3 scripts/extract_frames.py recording.mp4 -o ./work/frames_detail --start 12.0 --end 18.0 --fps 15
python3 scripts/extract_frames.py recording.mp4 -o ./work/frames --split-vertical

# 2. Zeta形式テキストの機械検証
python3 scripts/validate_transcript.py ./work/transcript.txt

# 3. コピー／.txt保存ボタン付きHTMLビューアの生成（JSTファイル名）
python3 scripts/build_html.py ./work/transcript.txt
```

### 免責事項

- 本リポジトリは非公式の個人ツールであり、Zeta 運営元とは一切関係ありません。
- 画面録画や抽出したトークログの取り扱いについては、各サービスの利用規約および関係法令・著作権の範囲内でご利用ください。

---

## English

An Agent Skill that accurately transcribes **Zeta** (AI character chat app) screen recordings into Zeta text format (`@Character: `, `@User: `, `@: `, `*narration/action*`) and outputs a standalone dark-themed HTML viewer (`.html`) with one-tap copy and `.txt` download buttons.

### Features

- **Diff-based frame extraction**: Masks out the top status bar, bottom input area, and right scrollbar to detect changes strictly inside the central chat region. Supports high-fps range re-extraction for fast scrolling and overlapping vertical splits for tall mobile screens.
- **Visual-color-based Zeta formatting**: Determines narration/action (`*...*`) versus spoken dialogue strictly from on-screen text color (dimmed gray vs. white text) rather than guessing from quotation marks, while filtering out UI chrome and `zeta` watermarks.
- **Automated validation & standalone HTML viewer**: Validates full-width symbol leakage (`＠`, `：`, `＊`), speaker prefix spacing, and balanced asterisks before generating a mobile-friendly dark HTML viewer named with JST (`Asia/Tokyo`) timestamps to prevent Markdown auto-formatting and broken line breaks when copying.

### Repository Structure

```text
zeta-chat-transcriber/
├── SKILL.md                        # Skill instructions, formatting rules, and gotchas
├── scripts/
│   ├── extract_frames.py           # Diff-filtered frame extractor with ROI masking
│   ├── validate_transcript.py      # Zeta transcript format validator
│   └── build_html.py               # Standalone HTML viewer generator (JST filename)
├── README.md
└── LICENSE
```

### Prerequisites & Supported Environments

- **AI Agent Environment**: Requires a multimodal AI agent or code-execution environment capable of running Python scripts and visually inspecting extracted frame images (e.g., Claude Code, Antigravity, Cursor, Codex, or AI chat apps with code execution enabled).
  - Pasting `SKILL.md` alone into a plain chat interface without code execution will not run the bundled scripts.
- **Python**: Python 3.9+
- Required for `scripts/extract_frames.py`:
  ```bash
  pip install opencv-python numpy
  ```
  - If `opencv-python` cannot be installed in a restricted sandbox, `SKILL.md` includes an `ffmpeg`-based fallback workflow.
  - `validate_transcript.py` and `build_html.py` use only the Python standard library.

### Installation

Clone this repository into your AI agent's skills directory:

```bash
git clone https://github.com/notKna/zeta-chat-transcriber.git
```

Alternatively, download the archive via **Code > Download ZIP** (or from GitHub Releases) and upload or place `SKILL.md` together with `scripts/` into your agent or chat app's skill configuration.

> **Note on GitHub ZIP structure**: Archives downloaded via **Code > Download ZIP** wrap contents inside a `zeta-chat-transcriber-main/` folder. If your tool expects `SKILL.md` at the root of the folder or ZIP, extract `SKILL.md` and `scripts/` directly (or re-zip them at the root).

### Usage

Attach a Zeta screen recording (`.mp4`, `.mov`, etc.) and prompt your agent, for example:

- "Transcribe this Zeta screen recording into Zeta format."
- "Extract the chat log from the attached Zeta recording video."

### Recording Tips & Privacy

- **Turn off notifications while recording**: Enable Do Not Disturb to prevent personal notifications from other apps from appearing in the recording.
- **Scroll slowly and steadily**: Fast scrolling causes motion blur and skipped lines; a slow, steady scroll yields the most reliable transcription.
- **Check your AI provider's data/training settings**: Since screen recordings are processed by an external AI service, review your AI tool's privacy and model-training opt-out settings beforehand.

#### Standalone Script Usage

```bash
# 1. Extract unique chat frames using central ROI diffing
python3 scripts/extract_frames.py recording.mp4 -o ./work/frames

# (Optional) Re-extract fast-scrolling range at higher fps / vertical split crops
python3 scripts/extract_frames.py recording.mp4 -o ./work/frames_detail --start 12.0 --end 18.0 --fps 15
python3 scripts/extract_frames.py recording.mp4 -o ./work/frames --split-vertical

# 2. Validate Zeta-formatted transcript text
python3 scripts/validate_transcript.py ./work/transcript.txt

# 3. Generate standalone HTML viewer with copy & .txt download buttons
python3 scripts/build_html.py ./work/transcript.txt
```

### Disclaimer

- This is an unofficial personal project and is not affiliated with or endorsed by Zeta.
- Please ensure that any screen recordings and extracted chat logs are handled in compliance with the relevant Terms of Service and applicable laws.

---

## License

[MIT License](./LICENSE) © 2026 notKna
