# Roboto Sairif

**The variable serif of Roboto SAI.** Monumental Roman capitals, an optical-size serif
lowercase and strong numerals with real presence at display sizes, in one variable font.

- **Two styles:** upright and a true italic
- **Two axes:** weight `wght` 100–900 (default 400) and optical size `opsz` 8–144 (default 20)
- **Nine named weights per style:** Thin → Black
- **Metrics:** 1000 upm, cap height 710, x-height 518
- **Scripts:** Latin, Latin Extended, Cyrillic

```
fonts/
  RobotoSairif-Variable.ttf          1,243 KB   upright
  RobotoSairif-Variable.woff2          512 KB
  RobotoSairif-Italic-Variable.ttf   1,298 KB   italic
  RobotoSairif-Italic-Variable.woff2   547 KB
```

One real binary per style: install it, use it in Figma and native apps, embed it in PDFs and
Word documents, or serve it on the web.

---

## Using it

```html
<link rel="stylesheet" href="css/roboto-sairif.css">
```

```css
.page-title { font-family: var(--font-roboto-sairif); }
```

```html
<h1 class="roboto-sairif-fire">Roboto Sairif</h1>
<p  class="font-roboto-sairif">Sample text</p>
```

| Name | What it does |
|---|---|
| `--font-roboto-sairif` | The Roboto Sairif font stack |
| `--gradient-aztec-fuego` | Gold → fire-orange → blood-red (aliased as `--gradient-fire`) |
| `.font-roboto-sairif` | The face at display optical size |
| `.roboto-sairif-fire` | The face wearing the Aztec Fuego Gradient |
| `.font-roboto-sairif-text` | Body-size cut (`opsz` 20) — use below ~24px |
| `.roboto-sairif-lockup` | Wide-tracked uppercase, for eyebrows and wordmarks |
| `.roboto-sairif-italic` | The real italic, with synthesis disabled |
| `.roboto-sairif-fire-glow` | Ember drop-shadow behind gradient text |

Open [`type-roboto-sairif.html`](type-roboto-sairif.html) over HTTP for the type specimen.
(Over `file://` browsers block the font loads.)

```bash
python -m http.server 8765
```

### Behaviour worth knowing

- **Capitals are as sturdy as the lowercase at every weight.** Use 550 at most for headings;
  the capitals get heavy past that. Below ~300 the capitals hold their lightest form while
  the lowercase and numerals keep thinning to 100.
- **Capitals and numerals ignore `opsz`.** Everything else responds to
  optical size.
- **No `wdth` or `GRAD` axis.** Rules that still set them are harmless; an unknown axis is
  ignored.
- **The italic is real.** Capitals and numerals are slanted inside the binary, so the italic
  works outside a browser too, with no synthesised slant.
- **The italic's `g` is double-story**, matching the upright. `font-feature-settings: "ss03"`
  gives the single-story form. It covers `g ĝ ğ ġ ģ ǧ ḡ`.
- **Accented capitals** (`Á Ñ Ç Ǿ Ё`…) are fitted to the Roboto Sairif capitals, and an
  accent typed as its own character (`A` + U+0301) lands on the letter.
- **Kerning is fitted to Roboto Sairif's own shapes** at every weight and optical size.

---

## Licence

Roboto Sairif is © 2026 Roberto Villarreal Martinez (Roboto SAI) and is released under the
**SIL Open Font License 1.1** — see [`OFL.txt`](OFL.txt).

You may use it commercially: bundle it in products, embed it in apps and documents, use it in
brand and marketing. The font files may not be sold on their own, and must travel with the
licence.

Roboto Sairif includes outlines from open-source fonts; their required copyright notices are
in [`OFL.txt`](OFL.txt), and the numerals' Apache 2.0 licence is in
[`LICENSE-APACHE-2.0.txt`](LICENSE-APACHE-2.0.txt).
