#!/usr/bin/env python3
"""
Rewrite the Claude Design system's `colors_and_type.css` to use the real
Roboto Sairif binaries instead of the four `unicode-range` @font-face rules.

Kept as a script rather than a hand-edited copy because Claude Design
regenerates `colors_and_type.css` whenever the project's tokens change; re-run
this against the fresh export to re-apply the swap.

    python tools/patch_design_system_css.py [SOURCE_CSS] [-o OUT]

Everything else in the file -- all colour, spacing, radius and shadow tokens --
is passed through untouched.
"""

from __future__ import annotations

import argparse
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

DEFAULT_SRC = os.path.join(
    ROOT,
    "Roboto SAI Design System-handoff",
    "roboto-sai-design-system",
    "project",
    "colors_and_type.css",
)
DEFAULT_OUT = os.path.join(ROOT, "dist", "colors_and_type.css")

FACE_BLOCK = '''/* ── "Roboto Sairif" — custom composite display face ──────────────────────
   A single real font binary per style, built by tools/build_roboto_sairif.py:
   • A–Z (U+41-5A)   → Cinzel        — monumental Roman capitals
   • 0–9 (U+30-39)   → Roboto Slab   — geometric slab numerals
   • everything else → Roboto Serif  — opsz-tuned display serif
   The outlines are merged into one file, so the face renders identically in
   Figma, native apps, Office and PDF — not just in a browser — and one word no
   longer pulls three font downloads.
   The italic is a genuine cut: Cinzel and Roboto Slab are sheared to Roboto
   Serif Italic's -10° so the caps and digits are real obliques rather than a
   browser-synthesized slant that only exists on the web.
   Axes: wght 100–900, opsz 8–144. Capitals hold their Regular weight below
   wght 400 (Cinzel has no lighter masters) and do not track opsz. */
@font-face {
  font-family: "Roboto Sairif";
  src:
    url("./fonts/RobotoSairif-Variable.woff2") format("woff2"),
    url("./fonts/RobotoSairif-Variable.ttf") format("truetype");
  font-weight: 100 900;
  font-style: normal;
  font-display: swap;
}
@font-face {
  font-family: "Roboto Sairif";
  src:
    url("./fonts/RobotoSairif-Italic-Variable.woff2") format("woff2"),
    url("./fonts/RobotoSairif-Italic-Variable.ttf") format("truetype");
  font-weight: 100 900;
  font-style: italic;
  font-display: swap;
}
'''

UTILITIES = '''.font-roboto-sairif {
  font-family: var(--font-roboto-sairif);
  font-variation-settings: 'opsz' 72, 'wdth' 100, 'GRAD' 0;
  font-optical-sizing: auto;
}

.roboto-sairif-fire {
  font-family: var(--font-roboto-sairif);
  font-variation-settings: 'opsz' 80, 'wdth' 100, 'GRAD' 0;
  font-optical-sizing: auto;
  font-weight: 700;
  /* Legible even where background-clip:text is unavailable. */
  color: hsl(43 100% 55%);
}

@supports (background-clip: text) or (-webkit-background-clip: text) {
  .roboto-sairif-fire {
    background: var(--gradient-fire);
    -webkit-background-clip: text;
    background-clip: text;
    -webkit-text-fill-color: transparent;
    box-decoration-break: clone;
    -webkit-box-decoration-break: clone;
  }
}
'''


def patch(css: str) -> tuple[str, list[str]]:
    applied = []

    # 1. Swap the four unicode-range faces for the two real ones. The block runs
    #    from its banner comment up to the Google Fonts @import that follows it.
    pattern = re.compile(
        r'/\*\s*─+\s*"Roboto Sairif".*?(?=@import\s+url\()', re.DOTALL
    )
    css, n = pattern.subn(FACE_BLOCK + "\n", css, count=1)
    if n:
        applied.append("replaced the unicode-range @font-face block with two real faces")
    else:
        # Fall back to removing any @font-face that names the family, in case the
        # banner comment was reworded upstream.
        faces = re.compile(
            r'@font-face\s*\{[^}]*font-family:\s*"Roboto Sairif"[^}]*\}\s*', re.DOTALL
        )
        css, n = faces.subn("", css)
        if n:
            css = FACE_BLOCK + "\n" + css
            applied.append(f"removed {n} legacy Roboto Sairif @font-face rules and prepended real ones")

    # 2. Replace the two utility rules with the binary-aware versions.
    css, n = re.subn(
        r'\.font-roboto-sairif\s*\{[^}]*\}\s*\n\s*\.roboto-sairif-fire\s*\{[^}]*\}',
        UTILITIES.rstrip(),
        css,
        count=1,
        flags=re.DOTALL,
    )
    if n:
        applied.append("rewrote .font-roboto-sairif and .roboto-sairif-fire")
    else:
        c1, a = re.subn(r'\.font-roboto-sairif\s*\{[^}]*\}', "", css, flags=re.DOTALL)
        c2, b = re.subn(r'\.roboto-sairif-fire\s*\{[^}]*\}', "", c1, flags=re.DOTALL)
        if a or b:
            css = c2.rstrip() + "\n\n" + UTILITIES
            applied.append("replaced the utility rules (matched individually)")

    return css, applied


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("source", nargs="?", default=DEFAULT_SRC)
    ap.add_argument("-o", "--out", default=DEFAULT_OUT)
    args = ap.parse_args()

    if not os.path.exists(args.source):
        print(f"ERROR: no such file: {args.source}")
        return 1

    with open(args.source, encoding="utf-8") as fh:
        original = fh.read()

    patched, applied = patch(original)

    if not applied:
        print("ERROR: nothing matched -- the upstream CSS layout changed, patch by hand.")
        return 1

    # Guard against a regex eating more than intended.
    for token in ("--gradient-fire:", "--font-roboto-sairif:", ".btn-ember", ".aztec-pattern"):
        if token not in patched:
            print(f"ERROR: patch dropped {token!r}; refusing to write.")
            return 1
    if "unicode-range" in patched:
        print("ERROR: a unicode-range rule survived the patch; refusing to write.")
        return 1

    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    with open(args.out, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(patched)

    for a in applied:
        print(f"  - {a}")
    print(f"  wrote {args.out}  ({len(original):,} -> {len(patched):,} bytes)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
