#!/usr/bin/env python3
"""Build a standalone Zeta-style dark HTML viewer from a transcript text file.

Output filename defaults to Zeta_Transcription_YYYYMMDD_HHMMSS.html in JST
(Asia/Tokyo / UTC+9). Runs validate_transcript checks by default before writing.
"""

from __future__ import annotations

import argparse
import html
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

try:
    from zoneinfo import ZoneInfo

    JST = ZoneInfo("Asia/Tokyo")
except Exception:  # pragma: no cover - fallback when tzdata is absent
    JST = timezone(timedelta(hours=9), name="JST")

from validate_transcript import validate_transcript

HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="ja">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{title}</title>
  <style>
    :root {{
      --bg: #111116;
      --surface: #18181f;
      --surface-border: rgba(255, 255, 255, 0.1);
      --text: #f0f0f5;
      --accent: #6c47ff;
      --accent-hover: #7c5cff;
      --secondary-bg: #262630;
      --secondary-hover: #31313d;
      --success: #2ea043;
    }}
    * {{
      box-sizing: border-box;
    }}
    html, body {{
      margin: 0;
      padding: 0;
      height: 100%;
      background-color: var(--bg);
      color: var(--text);
      font-family: -apple-system, BlinkMacSystemFont, "Hiragino Sans", "Yu Gothic UI", "Segoe UI", sans-serif;
    }}
    .app {{
      display: flex;
      flex-direction: column;
      min-height: 100dvh;
      max-width: 900px;
      margin: 0 auto;
      padding: 12px 14px 20px;
    }}
    .toolbar {{
      position: sticky;
      top: 0;
      z-index: 10;
      display: flex;
      gap: 10px;
      padding: 8px 0 12px;
      background-color: var(--bg);
    }}
    .btn {{
      flex: 1;
      height: 44px;
      border-radius: 10px;
      font-size: 15px;
      cursor: pointer;
      transition: background-color 0.15s ease, transform 0.08s ease;
      -webkit-tap-highlight-color: transparent;
    }}
    .btn:active {{
      transform: scale(0.98);
    }}
    .btn-primary {{
      background-color: var(--accent);
      color: #ffffff;
      border: none;
      font-weight: 700;
    }}
    .btn-primary:hover {{
      background-color: var(--accent-hover);
    }}
    .btn-primary.copied {{
      background-color: var(--success);
    }}
    .btn-secondary {{
      background-color: var(--secondary-bg);
      color: var(--text);
      border: 1px solid var(--surface-border);
      font-weight: 600;
    }}
    .btn-secondary:hover {{
      background-color: var(--secondary-hover);
    }}
    #transcript {{
      flex: 1;
      width: 100%;
      min-height: calc(100dvh - 100px);
      padding: 16px;
      border-radius: 12px;
      border: 1px solid var(--surface-border);
      background-color: var(--surface);
      color: var(--text);
      font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, "Hiragino Sans", monospace;
      font-size: 14.5px;
      line-height: 1.75;
      white-space: pre-wrap;
      word-break: break-word;
      resize: vertical;
      outline: none;
    }}
    #transcript:focus {{
      border-color: rgba(124, 92, 255, 0.55);
    }}
  </style>
</head>
<body>
  <div class="app">
    <div class="toolbar">
      <button type="button" id="copyBtn" class="btn btn-primary">全文をコピー</button>
      <button type="button" id="downloadBtn" class="btn btn-secondary">.txt 保存</button>
    </div>
    <textarea id="transcript" readonly aria-label="文字起こし本文">{body}</textarea>
  </div>
  <script>
    (function () {{
      const el = document.getElementById("transcript");
      const copyBtn = document.getElementById("copyBtn");
      const downloadBtn = document.getElementById("downloadBtn");
      const downloadFilename = {txt_filename_json};
      let resetTimer = null;

      function showCopied() {{
        copyBtn.textContent = "コピーしました";
        copyBtn.classList.add("copied");
        if (resetTimer) clearTimeout(resetTimer);
        resetTimer = setTimeout(function () {{
          copyBtn.textContent = "全文をコピー";
          copyBtn.classList.remove("copied");
        }}, 1800);
      }}

      function fallbackCopy() {{
        el.focus();
        el.select();
        el.setSelectionRange(0, el.value.length);
        try {{
          return document.execCommand("copy");
        }} catch (_) {{
          return false;
        }}
      }}

      copyBtn.addEventListener("click", async function () {{
        const text = el.value;
        try {{
          if (navigator.clipboard && navigator.clipboard.writeText) {{
            await navigator.clipboard.writeText(text);
            showCopied();
            return;
          }}
        }} catch (_) {{
          // Fall back to execCommand below for restricted webviews/iframes.
        }}
        if (fallbackCopy()) {{
          showCopied();
        }} else {{
          copyBtn.textContent = "コピー失敗（手動で選択してください）";
        }}
      }});

      downloadBtn.addEventListener("click", function () {{
        const blob = new Blob([el.value], {{ type: "text/plain;charset=utf-8" }});
        const url = URL.createObjectURL(blob);
        const a = document.createElement("a");
        a.href = url;
        a.download = downloadFilename;
        document.body.appendChild(a);
        a.click();
        document.body.removeChild(a);
        setTimeout(function () {{ URL.revokeObjectURL(url); }}, 1000);
      }});
    }})();
  </script>
</body>
</html>
"""


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Generate a copy-ready HTML viewer from a Zeta transcript."
    )
    parser.add_argument(
        "input",
        type=Path,
        nargs="?",
        default=Path("./work/transcript.txt"),
        help="Input transcript text file (default: ./work/transcript.txt).",
    )
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        default=None,
        help="Output HTML path (default: ./Zeta_Transcription_<JST_TIMESTAMP>.html).",
    )
    parser.add_argument(
        "--skip-validate",
        action="store_true",
        help="Skip format validation before generating HTML.",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Fail on validation warnings as well as errors.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if not args.input.is_file():
        sys.stderr.write(f"Error: file not found: {args.input}\n")
        return 1

    raw_text = args.input.read_text(encoding="utf-8")
    # Preserve exact line breaks and blank lines, stripping only trailing file newline noise.
    body_text = raw_text.replace("\r\n", "\n").replace("\r", "\n").strip("\n")

    if not args.skip_validate:
        errors, warnings = validate_transcript(body_text)
        for msg in warnings:
            print(f"[WARN]  {msg}", file=sys.stderr)
        for msg in errors:
            print(f"[ERROR] {msg}", file=sys.stderr)
        if errors or (args.strict and warnings):
            sys.stderr.write(
                "Aborted: fix validation issues above (or pass --skip-validate to override).\n"
            )
            return 1

    now_jst = datetime.now(JST)
    timestamp = now_jst.strftime("%Y%m%d_%H%M%S")
    default_stem = f"Zeta_Transcription_{timestamp}"

    out_path = args.output if args.output is not None else Path(f"{default_stem}.html")
    txt_filename = f"{out_path.stem}.txt" if args.output is not None else f"{default_stem}.txt"

    escaped_body = html.escape(body_text, quote=False)
    import json

    rendered = HTML_TEMPLATE.format(
        title=html.escape(out_path.stem, quote=True),
        body=escaped_body,
        txt_filename_json=json.dumps(txt_filename, ensure_ascii=False).replace("</", "<\\/"),
    )

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(rendered, encoding="utf-8")
    print(f"Generated: {out_path} (download filename: {txt_filename})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
