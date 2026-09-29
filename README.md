# Roboto Sairif

Brand display face for **Roboto SAI** — *Fuego Eterno*.

Upstream repository: https://github.com/Roboto-SAI-LLC/RobotoSairif

A composite variable font assembled from three open sources:

| Range | Source | Why |
|---|---|---|
| `A–Z` and every other capital Cinzel draws (`Æ Ð Ø Þ Ą Č Ď Đ Ě Ħ Ŀ Ł Ň Ŋ Œ Ř Š Ť Ŧ Ų Ž Δ Ω`, the Ohm sign) | **Cinzel**, at the weight whose strokes match Roboto Serif's | Monumental Roman capitals — the ceremonial voice of the brand — as sturdy as the lowercase beside them |
| capitals Cinzel has no design for (most Cyrillic, `Ǎ Ơ Ư Ə ẞ`…) | **Roboto Serif**, unchanged | Their own shapes and weight; the Cinzel capitals are matched to them |
| `0–9` (U+0030–0039) | **Roboto Slab** | Geometric slab numerals with real presence at display sizes |
| everything else | **Roboto Serif** | Optical-size-tuned serif for lowercase, punctuation, Latin-Ext, Cyrillic, Greek |

Accented capitals (`Á Ñ Ç Ǿ Ё`…) are composites over those letters, so they follow them.

---

## What this repo adds

The Claude Design project defined Roboto Sairif with four `@font-face` rules split by
`unicode-range`. That is a rendering trick, not a font — it produces **no binary**, so the
face could not be installed, used in Figma or native apps, embedded in a PDF or a Word
document, or shipped to anything that isn't a browser. It also made every word pull three
separate font files.

This repo builds the real thing: **one merged variable binary per style**, with the donor
outlines transplanted into Roboto Serif and their variation data rebuilt in the output's
axis space — so the result is still a genuine variable font, not a stack of static cuts.

```
fonts/
  RobotoSairif-Variable.ttf          1,243 KB   upright
  RobotoSairif-Variable.woff2          512 KB
  RobotoSairif-Italic-Variable.ttf   1,298 KB   italic
  RobotoSairif-Italic-Variable.woff2   547 KB
```

Much of each web file is the kerning correction below. It is what keeps every letter
pair at its designers' spacing at every weight and size, and it grew with the
thicker capitals (measured on a 6 × 5 grid of weights and optical sizes).

**Axes:** `wght` 100–900 (default 400) · `opsz` 8–144 (default 20). 1000 upm, cap height 710,
x-height 518. Nine named instances per style (Thin → Black).

---

## Using it

```html
<link rel="stylesheet" href="css/roboto-sairif.css">
```

```css
.chat-header { font-family: var(--font-roboto-sairif); }
```

```html
<h1 class="roboto-sairif-fire">Roboto SAI</h1>
<p  class="font-roboto-sairif">Session 929</p>
```

| Name | What it does |
|---|---|
| `--font-roboto-sairif` | `"Roboto Sairif", "Cinzel", "Roboto Serif", serif` |
| `--gradient-aztec-fuego` | Gold → fire-orange → blood-red (aliased as `--gradient-fire`) |
| `.font-roboto-sairif` | The face at display optical size |
| `.roboto-sairif-fire` | The face wearing the Aztec Fuego Gradient |
| `.font-roboto-sairif-text` | Body-size cut (`opsz` 20) — use below ~24px |
| `.roboto-sairif-lockup` | Wide-tracked uppercase, for eyebrows and wordmarks |
| `.roboto-sairif-italic` | The real italic, with synthesis disabled |
| `.roboto-sairif-fire-glow` | Ember drop-shadow behind gradient text |

Open [`preview/specimen.html`](preview/specimen.html) over HTTP for the full specimen with
live axis sliders. (Over `file://` browsers block the font loads.)

```bash
python -m http.server 8765
```

### Behaviour worth knowing

- **Capitals are as sturdy as the lowercase at every weight.** Cinzel is a lighter design
  than Roboto Serif: taken at the same weight number, its strokes came out 21–29% thinner
  than Roboto Serif's own capitals would be ("they look skinny compared to the rest",
  2026-09-23). So each weight takes the Cinzel weight whose H stem matches Roboto Serif's:
  400 → ~494, 550 → ~668, 700 → ~847. Cinzel's heaviest drawn weight only reaches Roboto
  Serif ~745, so from there up the capitals hold Cinzel 900 — 8% light at 800, 20% at 900
  (extending Cinzel past its drawn weights made the heaviest capitals collide, and the
  spacing correction then held pairs apart down to 700). Below ~300 they hold Cinzel's
  lightest drawn weight (its Regular). Numerals and lowercase thin all the way to 100.
  The brand uses 550 at most for headings — Cinzel's R gets heavy past that.
- **Capitals and numerals ignore `opsz`.** Neither Cinzel nor Roboto Slab has an
  optical-size design. Only the Roboto Serif glyphs respond.
- **`wdth` and `GRAD` are gone.** Every brand recipe pinned them to their defaults, so they
  were baked in — which roughly halved the file size. Rules that still list them are
  harmless; an unknown axis is ignored. Rebuild with `--keep-all-axes` if you ever need them.
- **The italic is real.** Cinzel and Roboto Slab are sheared to Roboto Serif Italic's −10°
  inside the binary, so the oblique exists outside a browser too. The old approach relied on
  the browser synthesising a slant, which nothing else does.
- **The italic's `g` is double-story.** Roboto Serif Italic draws a single-story `g` by
  default and keeps the double-story form behind `ss03`. Roboto Sairif Italic makes the
  double-story `g` the default, so it matches the upright, and inverts `ss03`, so
  `font-feature-settings: "ss03"` now gives the single-story one. It covers
  `g ĝ ğ ġ ģ ǧ ḡ` and changes only `cmap` and `GSUB` — no outline is edited. The
  Bulgarian `de` forms that name `g` directly keep the single-story shape on purpose.
- **Accented capitals** (`Á Ñ Ç Ǿ Ё`) are composites over the transplanted letters, so they
  pick up Cinzel as well. Their diacritic offsets and advance widths were re-fitted — see
  *Building* below. (`Ł Ø Š Ž Č…` are not composites in Roboto Serif: they are Cinzel's own
  drawings, taken whole.)
- **Capitals with no Cinzel design are Roboto Serif's own, untouched.** Until 2026-09-23 they
  were lightened to the thin Cinzel capitals' weight; now that the Cinzel capitals are matched
  to Roboto Serif's strokes, a Cyrillic heading already sits with a Latin one.
- **Kerning is re-fitted around the Cinzel capitals.** Roboto Serif's kerning was tuned to its
  own capitals. On Cinzel's, at Bold and 72 px: T before y, w, v sat about 7.5 px too loose
  ("Type", "Twin"); V, W, Y, R before o and A-V 2.5–3.7 px loose; F before u 3.5 px too tight
  (Cinzel's F has a longer middle arm); Cinzel's long Q tail cut through g, j, p, y; and Y, V
  overlapped J, f overlapped W, Y, V. A correction layer gives every pair back the spacing of the
  design its shapes came from — Cinzel's own for capital + capital, Roboto Serif's for
  capital + lowercase and lowercase + capital — at every weight and optical size.
- **Typed-separately accents land on the letter.** An accent entered as its own character
  (`A` + U+0301) is placed by anchors, which now sit where the designers put them on each
  re-drawn capital.

---

## Dropping it into the design system

`dist/` is a copy-paste bundle for the Claude Design project
(`Roboto SAI Design System-handoff/roboto-sai-design-system/project/`):

```
dist/colors_and_type.css              ← replaces the project file
dist/fonts/RobotoSairif-*.{ttf,woff2} ← add to project/fonts/
dist/preview/type-roboto-sairif.html  ← replaces the Type card
```

`dist/colors_and_type.css` is the project's own stylesheet with only the Roboto Sairif
pieces swapped — every colour, spacing, radius and shadow token is passed through
untouched. Regenerate it after any Claude Design export:

```bash
python tools/patch_design_system_css.py
```

For **roboto-sai.com** (`Roboto-SAI-LLC/roboto-sai.com`, `apps/web/src`): copy the four font
files into the web app's font directory, merge the two `@font-face` rules and the utility
classes into `index.css`, and drop the old four `unicode-range` rules. `--font-display` and
`--font-roboto-sairif` keep their existing names, so nothing downstream needs to change.

---

## Building

```bash
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements.txt

.venv/Scripts/python tools/build_roboto_sairif.py
.venv/Scripts/python tools/verify_roboto_sairif.py
```

Sources live in `sources/` (unmodified upstream releases).

### How the merge works

Donor glyphs are transplanted into Roboto Serif **in place** — same glyph names, so `cmap`,
`GSUB` and `GPOS` stay valid — and their variation data is rebuilt rather than flattened:

1. Each donor is instantiated at a ladder of weights, which applies that donor's own `avar`
   curve. Cinzel and Roboto Slab both have one; Roboto Serif does not.
2. Those samples become masters of a fresh `VariationModel`, so the emitted `gvar` tuples
   reproduce the donor's real interpolation instead of a straight line between extremes.
3. Donor tuples peak on `wght` only, leaving caps and digits correctly `opsz`-invariant.
4. Donors are scaled to Roboto Serif's cap height (Cinzel ×1.0143, Roboto Slab ×0.4876 —
   the latter also absorbing its 2048 upm).
5. `HVAR` is dropped so advance widths vary from `gvar` phantom points uniformly; keeping
   Roboto Serif's would pin stale advances onto the new outlines.
6. Composites are replayed as a pen run, shallowest-first. This matters more than it
   sounds: swapping a base moves its ink and changes its width, which left the acute on `E`
   65 units off centre and `Aacute` 699 units wide around a 722-wide `A`. The breakage also
   nests — Cyrillic `Ё` sits on Cyrillic `Е`, which is itself aliased to Latin `E` — so the
   repair walks composite depth order and carries diacritics by exactly how far their base
   moved, preserving any deliberate off-centring in the original design.

7. Every other capital Cinzel draws is transplanted too. Cinzel builds some of them from
   parts (S + caron); those are flattened to plain outlines per master before moving.
8. Capitals Cinzel lacks are re-taken from Roboto Serif at the weights whose `H` stem matches
   Cinzel's at each step, at display optical size — the same transplant machinery with a
   remapped donor ladder.
9. **Kerning correction** (`correct_kerning`). For every pair of a Cinzel capital with a
   capital, a Latin lowercase or punctuation, spacing is measured from the real outlines as
   the average white space over the heights both letters share, deep hollows capped
   (`tools/sairif_spacing.py`). The closest point alone was tried first and rejected: a serif
   that merely grazes the other letter's height flipped it by 200+ units between neighbouring
   weights. The target is the source design's own spacing for that pair; a guard never lets
   ink come closer than the design allows. For pairs that mix designs (a Cinzel capital
   with a Roboto Serif lowercase) the average may only **tighten** — loosening comes from the
   collision guard alone. An average is fooled by open shapes: Cinzel's F has a long middle arm
   ending in a tall serif, which the eye reads as open space but the average counts as
   crowding, and matching it pushed the u away ("F uego"). Every correction that looked right
   was a tightening; every loosening that was right was a collision (Cinzel's Q tail through
   g j p y, R's long leg into m n h l). Corrections are measured on a 5 × 4 grid (`wght`
   100–900 × `opsz` 8–144), emitted as a variable adjustment in a lookup of their own after the
   original kerning (pair lookups add up, so Roboto Serif's kerning is untouched), with
   partners that agree within 3 units sharing a class. Where the guard makes the safe value
   jump between grid points, the neighbour is loosened so interpolation cannot cut through.
10. Mark anchors of every re-drawn capital are re-placed per weight at the same relative spot
    on the letter's top or bottom slice (`realign_anchors`).
11. GDEF's variation store is repacked and every reference renumbered (`optimize_variation_store`).

The kerning measurement makes a build take about fifteen minutes per style
(`--upright-only` and `--italic-only` run the two in parallel).

`tools/verify_roboto_sairif.py` measures the output rather than trusting it: donor
provenance by outline point count, cap-line alignment, ink area across both axes,
italic posture, composite advances and diacritic drift; every capital's provenance
(Cinzel's, at the matched weight, where Cinzel draws it; Roboto Serif's own, unchanged,
otherwise); anchor placement; the spacing of all 2,028 capital/lowercase pairs at seven
weight/size combinations — including 550 at opsz 144, what roboto-sai.com's headings use —
on and between the correction's grid points — off-target
distribution and any collision visible at that size; and the capitals' stroke weight — the
H stem against the l stem, within 5% of Roboto Serif's own ratio at seven weight/size points
(section 15).

---

## Licensing

The binaries are **SIL Open Font License 1.1** — see [`OFL.txt`](OFL.txt). Roboto Serif and
Cinzel are OFL, and the OFL requires derivatives to stay OFL. Roboto Slab is Apache 2.0
([`LICENSE-APACHE-2.0.txt`](LICENSE-APACHE-2.0.txt)), which is compatible.

Commercial use is explicitly permitted: bundle it in products, embed it in apps and
documents, use it in brand and marketing. The font files themselves may not be sold on
their own, and must travel with the licence. No upstream project declares a Reserved Font
Name, so naming the derivative "Roboto Sairif" is fine on the copyright side.

> **Trademark — worth a lawyer's five minutes before this goes on products.**
> The source fonts state that *"Roboto is a registered trademark of Google, Inc."* and
> *"Roboto Slab is a trademark of Google."* Copyright licences do not grant trademark
> rights — Apache 2.0 §6 excludes them explicitly, and the OFL is silent. So the OFL lets
> you build and ship this font, but neither licence authorises building a **business brand**
> on a name containing "Roboto". That is a trademark question, not a licensing one, and the
> exposure grows the more the name is used commercially. If it becomes a concern, the fix is
> cheap and local: change `FAMILY` / `PS_FAMILY` in `tools/build_roboto_sairif.py`, rerun,
> and update `--font-roboto-sairif`. Everything else is unaffected.
>
> This is a flag, not legal advice.
