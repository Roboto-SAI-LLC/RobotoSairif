#!/usr/bin/env python3
"""
Verify the built Roboto Sairif binaries actually behave as designed.

This measures real geometry from instantiated statics rather than trusting that
the build wrote a file. It checks:

  1. Donor provenance  -- outline point counts match the donor, not Roboto Serif.
  2. Cap-line alignment -- Cinzel caps, Roboto Slab digits and Roboto Serif
     lowercase share one cap/x-height reference.
  3. Real variability   -- glyph ink area moves along wght, and along opsz only
     for the Roboto Serif glyphs (Cinzel/Slab have no opsz design).
  4. Capital weight     -- capitals follow Roboto Serif's weight, holding Cinzel's
     lightest drawn weight at the light end (section 5).
  5. Structural sanity  -- advances positive, cmap intact, TTX round-trip.
  6. Capitals           -- every capital Cinzel draws is Cinzel's, at the Cinzel
     weight matched to Roboto Serif's stems; every other one is Roboto Serif's
     own, unchanged (section 12).
  7. Anchors            -- typed-separately accents land where designed (14).
  8. Spacing            -- all capital/lowercase pairs keep their design's white
     space, with no collision visible at that size, on and off the kerning
     correction's grid (13).
  9. Strokes            -- capital stems sit with the lowercase the way Roboto
     Serif's own capitals do, light to bold (Cinzel's heaviest drawing is the
     ceiling above ~745), text to display size (15).
"""

from __future__ import annotations

import os
import sys
import unicodedata

from fontTools.pens.areaPen import AreaPen
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
FONTS = os.path.join(ROOT, "fonts")
SOURCES = os.path.join(ROOT, "sources")

sys.path.insert(0, HERE)
from sairif_spacing import (  # noqa: E402
    FlattenPen, Kerning, gap_profile, instance as spacing_instance, profiles, spacing_shift,
)
# The build's own rule for which Cinzel weight each Sairif weight takes. Section
# 15 checks the outcome independently (stems measured on the built font), so a
# wrong rule cannot pass just because both files agree on it.
from build_roboto_sairif import (  # noqa: E402
    ITALIC_ANGLE, cinzel_at, cinzel_weights_matching_serif, donor_scale, matched_weight,
)

DONOR_ALIASES = {0x2126: 0x03A9}  # mirrors the build: the Ohm sign is Cinzel's Omega

# Spacing is checked at measuring points of the kerning correction and between
# them. "Off target" is how far a pair's white space still is from its
# design's, in font units (1000 per em); a collision is ink closer than the
# design itself allows.
# (550, 144) is what roboto-sai.com headings use: weight capped at 550, display
# optical size at every heading size (2026-09-23).
SPACING_LOCATIONS = ((700, 72), (400, 20), (600, 48), (900, 144), (300, 12), (800, 110), (550, 144))
SPACING_P99_MAX = 20
SPACING_MAX = 40
# A collision counts when it is visible where that optical size is used: opsz
# follows the font size in CSS px, so an overlap of N units is about N * opsz /
# 1000 px. Half a pixel is the threshold -- 25 units at 12 px is 0.3 px of ink.
COLLISION_PX = 0.5

# Capital-to-lowercase stem ratio (H at a quarter of the cap height against l at
# half the x-height), compared with Roboto Serif's own at the same location.
# Before the capitals were matched it sat 21-29% under Roboto Serif's at every
# location -- "they look skinny compared to the rest". Checked up to 700: Cinzel
# draws nothing heavier than 900, which matches Roboto Serif ~745, so at 800
# and 900 the capitals are knowingly 8% and 20% light.
STROKE_LOCATIONS = ((300, 12), (400, 16), (400, 72), (550, 18), (550, 144), (700, 30), (700, 72))
STROKE_TOLERANCE = 0.05

failures: list[str] = []
notes: list[str] = []


def check(ok: bool, label: str, detail: str = "") -> bool:
    mark = "PASS" if ok else "FAIL"
    print(f"   [{mark}] {label}" + (f"  -- {detail}" if detail else ""))
    if not ok:
        failures.append(label)
    return ok


def points(font: TTFont, ch: str) -> int:
    glyf = font["glyf"]
    g = glyf[font.getBestCmap()[ord(ch)]]
    g.expand(glyf)
    return len(getattr(g, "coordinates", []))


def points_named(font: TTFont, name: str) -> int:
    glyf = font["glyf"]
    g = glyf[name]
    g.expand(glyf)
    return len(getattr(g, "coordinates", []))


def bbox(font: TTFont, ch: str):
    glyf = font["glyf"]
    g = glyf[font.getBestCmap()[ord(ch)]]
    g.recalcBounds(glyf)
    return g.xMin, g.yMin, g.xMax, g.yMax


def area(font: TTFont, ch: str) -> float:
    gs = font.getGlyphSet()
    pen = AreaPen(gs)
    gs[font.getBestCmap()[ord(ch)]].draw(pen)
    return abs(pen.value)


def advance(font: TTFont, ch: str) -> int:
    return font["hmtx"][font.getBestCmap()[ord(ch)]][0]


def instance(path: str, loc: dict) -> TTFont:
    f = TTFont(path)
    instantiateVariableFont(f, loc, inplace=True, updateFontNames=False)
    return f


def area_named(font: TTFont, name: str) -> float:
    gs = font.getGlyphSet()
    pen = AreaPen(gs)
    gs[name].draw(pen)
    return abs(pen.value)


def verify_capitals(path: str, italic: bool, matched: dict) -> None:
    """12. Every capital is Cinzel's where Cinzel draws it, Roboto Serif's own otherwise."""
    print("\n  -- 12. every capital: Cinzel's (at the matched weight) where Cinzel draws it, "
          "Roboto Serif's own otherwise --")
    serif_path = os.path.join(SOURCES, "RobotoSerif-Italic-Variable.ttf" if italic else "RobotoSerif-Variable.ttf")
    cinzel_path = os.path.join(SOURCES, "Cinzel-Variable.ttf")
    built = spacing_instance(path, {"wght": 400, "opsz": 20})
    b144 = spacing_instance(path, {"wght": 400, "opsz": 144})
    serif = spacing_instance(serif_path, {"wght": 400, "opsz": 20})
    serif144 = spacing_instance(serif_path, {"wght": 400, "opsz": 144})
    c_weight = matched_weight(matched, 400)
    cinzel = cinzel_at(cinzel_path, c_weight)
    scale = built["OS/2"].sCapHeight / cinzel["OS/2"].sCapHeight
    c_cmap = cinzel.getBestCmap()
    glyf = built["glyf"]
    from_cinzel, unchanged, not_cinzel, changed = 0, 0, [], []
    seen = set()
    for cp, name in sorted(built.getBestCmap().items()):
        if unicodedata.category(chr(cp)) not in ("Lu", "Lt") or name in seen:
            continue
        seen.add(name)
        if glyf[name].numberOfContours == -1:
            continue  # composites follow their base (section 10)
        got = area_named(built, name)
        donor = DONOR_ALIASES.get(cp, cp)
        if donor in c_cmap:
            want = area_named(cinzel, c_cmap[donor]) * scale * scale
            if abs(got - want) / want < 0.02:
                from_cinzel += 1
            else:
                not_cinzel.append(f"{chr(cp)}({got:,.0f} vs Cinzel {want:,.0f})")
        else:
            own, own144, got144 = area_named(serif, name), area_named(serif144, name), area_named(b144, name)
            if abs(got - own) / own < 0.005 and abs(got144 - own144) / own144 < 0.005:
                unchanged += 1
            else:
                changed.append(f"{chr(cp)}({got:,.0f} vs Roboto Serif {own:,.0f})")
    check(not not_cinzel, f"{from_cinzel} capitals Cinzel draws are Cinzel's outlines, "
                          f"at Cinzel {c_weight:g} for Sairif 400", ", ".join(not_cinzel[:8]))
    check(not changed,
          f"{unchanged} capitals Cinzel lacks are Roboto Serif's own, unchanged at opsz 20 and 144",
          ", ".join(changed[:8]))
    for f in (built, b144, serif, serif144, cinzel):
        f.close()


def stem_at(font: TTFont, ch: str, frac: float, height_attr: str) -> float:
    """Horizontal thickness of the first stem crossed at `frac` of a height."""
    gs = font.getGlyphSet()
    pen = FlattenPen(gs)
    gs[font.getBestCmap()[ord(ch)]].draw(pen)
    y = frac * getattr(font["OS/2"], height_attr) + 0.37  # off any on-curve point
    xs = sorted(x0 + (x1 - x0) * (y - y0) / (y1 - y0)
                for (x0, y0), (x1, y1) in pen.segs if (y0 - y) * (y1 - y) < 0)
    return xs[1] - xs[0]


def verify_strokes(path: str, italic: bool) -> None:
    """15. Capital strokes sit with the lowercase the way Roboto Serif's own do."""
    print("\n  -- 15. capital strokes match the lowercase (H stem / l stem, against Roboto Serif's) --")
    serif_path = os.path.join(SOURCES, "RobotoSerif-Italic-Variable.ttf" if italic else "RobotoSerif-Variable.ttf")
    rows = []
    for w, o in STROKE_LOCATIONS:
        b = spacing_instance(path, {"wght": w, "opsz": o})
        s = spacing_instance(serif_path, {"wght": w, "opsz": o})
        rb = stem_at(b, "H", 0.25, "sCapHeight") / stem_at(b, "l", 0.5, "sxHeight")
        rs = stem_at(s, "H", 0.25, "sCapHeight") / stem_at(s, "l", 0.5, "sxHeight")
        rows.append((w, o, rb, rs))
        b.close()
        s.close()
    check(all(abs(rb / rs - 1) <= STROKE_TOLERANCE for _, _, rb, rs in rows),
          f"capital/lowercase stem ratio within {STROKE_TOLERANCE:.0%} of Roboto Serif's "
          f"at {len(rows)} weight/size points",
          "; ".join(f"{w}/{o}: {rb:.2f} vs {rs:.2f}" for w, o, rb, rs in rows))


def mark_bases(font: TTFont) -> list:
    out = []
    for lookup in font["GPOS"].table.LookupList.Lookup:
        for st in lookup.SubTable:
            st = getattr(st, "ExtSubTable", st)
            if getattr(st, "LookupType", None) == 4:
                out.extend(zip(st.BaseCoverage.glyphs, st.BaseArray.BaseRecord))
    return out


def verify_anchors(path: str, italic: bool) -> None:
    """14. A combining accent lands where the designers placed it on the letter."""
    from build_roboto_sairif import ANCHOR_BAND, band_extent  # same placement rule as the build

    print("\n  -- 14. mark anchors keep their place on re-drawn letters --")
    serif_path = os.path.join(SOURCES, "RobotoSerif-Italic-Variable.ttf" if italic else "RobotoSerif-Variable.ttf")
    checked, bad = 0, []
    for w in (400, 700):
        built = spacing_instance(path, {"wght": w, "opsz": 20})
        serif = spacing_instance(serif_path, {"wght": w, "opsz": 20})
        gb, gs = built.getGlyphSet(), serif.getGlyphSet()
        for (name, rec_b), (_, rec_s) in zip(mark_bases(built), mark_bases(serif)):
            a_new, a_old = area_named(built, name), area_named(serif, name)
            if a_old == 0 or abs(a_new - a_old) / a_old < 0.01:
                continue  # letter not re-drawn
            p_new, p_old = profiles(gb, name), profiles(gs, name)
            heights = sorted(p_old[0])
            if not heights:
                continue
            mid = (heights[0] + heights[-1]) / 2
            for anchor_b, anchor_s in zip(rec_b.BaseAnchor, rec_s.BaseAnchor):
                if anchor_b is None or anchor_s is None:
                    continue
                lo, hi = ((heights[-1] - ANCHOR_BAND, heights[-1]) if anchor_s.YCoordinate >= mid
                          else (heights[0], heights[0] + ANCHOR_BAND))
                old, new = band_extent(p_old, lo, hi), band_extent(p_new, lo, hi)
                if not old or not new or old[1] - old[0] < 1:
                    continue
                t = (anchor_s.XCoordinate - old[0]) / (old[1] - old[0])
                want = new[0] + t * (new[1] - new[0])
                checked += 1
                if abs(anchor_b.XCoordinate - want) > 8:
                    bad.append(f"{name}@{w}({anchor_b.XCoordinate} vs {want:.0f})")
        built.close()
        serif.close()
    check(checked > 0 and not bad,
          f"{checked} anchors on re-drawn letters sit at their designed place (within 8 units)",
          ", ".join(bad[:8]))


def verify_spacing(path: str, italic: bool, matched: dict) -> None:
    """13. Letter pairs keep their design's white space, with no new collisions."""
    print("\n  -- 13. spacing: every A-Z / a-z pair keeps its design's white space --")
    serif_path = os.path.join(SOURCES, "RobotoSerif-Italic-Variable.ttf" if italic else "RobotoSerif-Variable.ttf")
    cinzel_path = os.path.join(SOURCES, "Cinzel-Variable.ttf")
    caps = [chr(c) for c in range(0x41, 0x5B)]
    lows = [chr(c) for c in range(0x61, 0x7B)]
    for w, o in SPACING_LOCATIONS:
        built = spacing_instance(path, {"wght": w, "opsz": o})
        serif = spacing_instance(serif_path, {"wght": w, "opsz": o})
        cinzel = cinzel_at(cinzel_path, matched_weight(matched, w))
        scale = built["OS/2"].sCapHeight / cinzel["OS/2"].sCapHeight
        bc, sc, cc = built.getBestCmap(), serif.getBestCmap(), cinzel.getBestCmap()
        gb, gs, gc = built.getGlyphSet(), serif.getGlyphSet(), cinzel.getGlyphSet()
        # The Roboto Serif target is the *same glyph* as the built one, by name:
        # the italic's character map points g at the double-story g.alt, which
        # the source keeps behind ss03.
        pb = {ch: profiles(gb, bc[ord(ch)]) for ch in caps + lows}
        ps = {ch: profiles(gs, bc[ord(ch)]) for ch in caps + lows if bc[ord(ch)] in gs}
        pc = {ch: profiles(gc, cc[ord(ch)], scale) for ch in caps}
        kb, ks, kc = Kerning(built), Kerning(serif), Kerning(cinzel)

        def gaps(font, prof, kern, cmap, a, b, s=1.0):
            if a not in prof or b not in prof:
                return []
            na, nb = cmap[ord(a)], cmap[ord(b)]
            return gap_profile(prof[a], prof[b], (font["hmtx"][na][0] + kern.value(na, nb)) * s)

        off, collide = [], []
        for a in caps + lows:
            for b in caps + lows:
                if a.islower() and b.islower():
                    continue  # both Roboto Serif, untouched
                same = a.isupper() and b.isupper()
                now = gaps(built, pb, kb, bc, a, b)
                want = (gaps(cinzel, pc, kc, cc, a, b, scale) if same
                        else gaps(serif, ps, ks, bc, a, b))
                if not now or not want:
                    continue
                # Same policy as the build: mixed-design pairs are only ever
                # tightened towards their target (spacing_shift_detail). The
                # value is how far the pair still is from where the build aims;
                # positive = still too tight.
                off.append((spacing_shift(now, want, loosen=same), a + b))
                allowed = min(min(want), 0)
                if min(now) < allowed - 5 and (allowed - min(now)) * o / 1000 > COLLISION_PX:
                    collide.append(f"{a + b}({min(now):.0f} vs {min(want):.0f})")
        size = sorted(abs(v) for v, _ in off)
        n = len(size)
        p99 = size[int(n * 0.99)]
        tightest = max(off)
        loosest = min(off)
        # Only the tight direction has a hard limit: a pair left looser than its
        # target on purpose -- loosened around a collision cliff (gT, rT) -- is
        # safe. Too tight is what collides.
        check(p99 <= SPACING_P99_MAX and tightest[0] <= SPACING_MAX,
              f"wght {w} opsz {o}: pairs on their design's spacing",
              f"{n} pairs; median {size[n // 2]:.0f}, 99th {p99:.0f}; tightest {tightest[1]} "
              f"{tightest[0]:+.0f}, loosest {loosest[1]} {loosest[0]:+.0f} units")
        check(not collide, f"wght {w} opsz {o}: no pair touches more than its design does "
                           f"(by over {COLLISION_PX} px at {o} px)", ", ".join(collide[:8]))
        for f in (built, serif, cinzel):
            f.close()


# --------------------------------------------------------------------------


def verify(style: str, fname: str, italic: bool) -> None:
    path = os.path.join(FONTS, fname)
    print("")
    print("=" * 74)
    print(f"{style}: {fname}  ({os.path.getsize(path):,} bytes)")
    print("=" * 74)

    vf = TTFont(path)
    axes = {a.axisTag: (a.minValue, a.defaultValue, a.maxValue) for a in vf["fvar"].axes}
    print(f"  axes: {axes}")
    print(f"  family={vf['name'].getDebugName(1)!r} sub={vf['name'].getDebugName(2)!r} "
          f"ps={vf['name'].getDebugName(6)!r}")
    print(f"  glyphs={vf['maxp'].numGlyphs}  cmap={len(vf.getBestCmap())}  "
          f"italicAngle={vf['post'].italicAngle}  HVAR={'HVAR' in vf}")
    cinzel_path = os.path.join(SOURCES, "Cinzel-Variable.ttf")
    matched = cinzel_weights_matching_serif(
        os.path.join(SOURCES, "RobotoSerif-Italic-Variable.ttf" if italic else "RobotoSerif-Variable.ttf"),
        cinzel_path, donor_scale(vf["OS/2"].sCapHeight, cinzel_path), ITALIC_ANGLE if italic else 0.0)
    print("  capitals take Cinzel at: " + ", ".join(f"{w}->{c:g}" for w, c in matched.items()))

    print("\n  -- 1. donor provenance (outline point counts) --")
    serif_src = TTFont(os.path.join(
        SOURCES, "RobotoSerif-Italic-Variable.ttf" if italic else "RobotoSerif-Variable.ttf"))
    cinzel_src = TTFont(os.path.join(SOURCES, "Cinzel-Variable.ttf"))
    slab_src = TTFont(os.path.join(SOURCES, "RobotoSlab-Variable.ttf"))

    for ch in "AGRS":
        got, want, orig = points(vf, ch), points(cinzel_src, ch), points(serif_src, ch)
        check(got == want and got != orig, f"'{ch}' is Cinzel",
              f"built={got} cinzel={want} robotoSerif={orig}")
    for ch in "047":
        got, want, orig = points(vf, ch), points(slab_src, ch), points(serif_src, ch)
        check(got == want and got != orig, f"'{ch}' is Roboto Slab",
              f"built={got} slab={want} robotoSerif={orig}")
    for ch in "ae":
        got, want = points(vf, ch), points(serif_src, ch)
        check(got == want, f"'{ch}' still Roboto Serif", f"built={got} serif={want}")
    if italic:
        # The italic build makes Roboto Serif Italic's own double-story alternate
        # the default g (see default_to_stylistic_alternate in the build script).
        got = points(vf, "g")
        alt, single = points_named(serif_src, "g.alt"), points(serif_src, "g")
        check(got == alt and got != single, "'g' is Roboto Serif Italic's double-story alternate",
              f"built={got} g.alt={alt} source default g={single}")
    else:
        got, want = points(vf, "g"), points(serif_src, "g")
        check(got == want, "'g' still Roboto Serif", f"built={got} serif={want}")

    serif_src.close(); cinzel_src.close(); slab_src.close()

    print("\n  -- 2. cap-line alignment at wght 400 / opsz 20 --")
    reg = instance(path, {"wght": 400, "opsz": 20})
    hH = bbox(reg, "H")[3]
    z0 = bbox(reg, "0")[3]
    xh = bbox(reg, "x")[3]
    os2 = reg["OS/2"]
    check(abs(hH - os2.sCapHeight) <= 12, "Cinzel 'H' on the cap line",
          f"H yMax={hH} declared capHeight={os2.sCapHeight}")
    check(abs(z0 - hH) <= 14, "Roboto Slab '0' aligns to caps", f"0 yMax={z0} vs H yMax={hH}")
    check(abs(xh - os2.sxHeight) <= 12, "Roboto Serif 'x' on the x-height",
          f"x yMax={xh} declared xHeight={os2.sxHeight}")

    print("\n  -- 3. advances and metrics sane --")
    bad = [c for c in "AZ09axH" if advance(reg, c) <= 0]
    check(not bad, "all sampled advances positive", f"non-positive: {bad}" if bad else "")
    check(300 <= advance(reg, "H") <= 1100, "'H' advance in a plausible range",
          f"{advance(reg,'H')} units/1000em")
    check(300 <= advance(reg, "0") <= 900, "'0' advance in a plausible range",
          f"{advance(reg,'0')} units/1000em")
    reg.close()

    print("\n  -- 4. weight really varies (ink area) --")
    a_light = instance(path, {"wght": 100, "opsz": 20})
    a_reg = instance(path, {"wght": 400, "opsz": 20})
    a_black = instance(path, {"wght": 900, "opsz": 20})

    for ch, who in (("H", "Cinzel"), ("0", "Roboto Slab"), ("x", "Roboto Serif")):
        lo, mid, hi = area(a_light, ch), area(a_reg, ch), area(a_black, ch)
        check(hi > mid * 1.02, f"'{ch}' ({who}) gets heavier 400 -> 900",
              f"area {mid:,.0f} -> {hi:,.0f} (+{(hi/mid-1)*100:.1f}%)")

    print("\n  -- 5. capitals thin with Roboto Serif's weight down to Cinzel's lightest --")
    hc_lo, hc_reg = area(a_light, "H"), area(a_reg, "H")
    check(hc_lo < hc_reg * 0.98, "'H' (Cinzel) lighter at wght 100 than at 400",
          f"area {hc_reg:,.0f} -> {hc_lo:,.0f} ({(hc_lo/hc_reg-1)*100:+.1f}%)")
    floor = [w for w in sorted(matched) if matched[w] <= 400.0]
    if len(floor) >= 2:
        a_floor = instance(path, {"wght": floor[-1], "opsz": 20})
        hc_floor = area(a_floor, "H")
        a_floor.close()
        check(abs(hc_lo - hc_floor) / hc_floor < 0.01,
              f"'H' holds Cinzel's lightest drawn weight from wght {floor[-1]:g} down",
              f"area at {floor[-1]:g} {hc_floor:,.0f}, at 100 {hc_lo:,.0f}")
    xs_lo, xs_reg = area(a_light, "x"), area(a_reg, "x")
    check(xs_lo < xs_reg * 0.95, "'x' (Roboto Serif) thins at wght 100",
          f"area {xs_reg:,.0f} -> {xs_lo:,.0f} ({(xs_lo/xs_reg-1)*100:+.1f}%)")
    d_lo, d_reg = area(a_light, "0"), area(a_reg, "0")
    check(d_lo < d_reg * 0.95, "'0' (Roboto Slab) thins at wght 100",
          f"area {d_reg:,.0f} -> {d_lo:,.0f} ({(d_lo/d_reg-1)*100:+.1f}%)")

    a_light.close(); a_black.close()

    print("\n  -- 6. opsz varies Roboto Serif only (donors have no opsz design) --")
    o_small = instance(path, {"wght": 400, "opsz": 8})
    o_disp = instance(path, {"wght": 400, "opsz": 144})
    xs_s, xs_d = area(o_small, "x"), area(o_disp, "x")
    check(abs(xs_d - xs_s) / xs_s > 0.01, "'x' responds to opsz",
          f"opsz8 {xs_s:,.0f} -> opsz144 {xs_d:,.0f} ({(xs_d/xs_s-1)*100:+.1f}%)")
    for ch, who in (("H", "Cinzel"), ("0", "Roboto Slab")):
        s, d = area(o_small, ch), area(o_disp, ch)
        check(abs(d - s) / s < 0.005, f"'{ch}' ({who}) is opsz-invariant",
              f"opsz8 {s:,.0f} -> opsz144 {d:,.0f} ({(d/s-1)*100:+.2f}%)")
    o_small.close(); o_disp.close()

    print("\n  -- 7. italic / upright posture --")
    x0, y0, x1, y1 = bbox(a_reg, "H")
    # A baseline shear pushes the top of the glyph right of its foot.
    top_lead = x1 - advance(a_reg, "H")
    if italic:
        check(vf["post"].italicAngle == -10.0, "post.italicAngle set", "-10.0")
        check(bool(vf["head"].macStyle & 0x02), "head.macStyle italic bit set")
        check(bool(vf["OS/2"].fsSelection & 0x01), "OS/2 ITALIC bit set")
        check(not (vf["OS/2"].fsSelection & 0x40), "OS/2 REGULAR bit cleared")
        check(top_lead > 0, "sheared 'H' overhangs its advance", f"xMax-adv={top_lead}")
    else:
        check(vf["post"].italicAngle == 0.0, "post.italicAngle zero")
        check(not (vf["head"].macStyle & 0x02), "head.macStyle italic bit clear")
        check(bool(vf["OS/2"].fsSelection & 0x40), "OS/2 REGULAR bit set")
    a_reg.close()

    print("\n  -- 8. named instances --")
    labels = [vf["name"].getDebugName(i.subfamilyNameID) for i in vf["fvar"].instances]
    check(len(labels) >= 9, f"{len(labels)} named instances", ", ".join(labels))
    expect = "Italic" if italic else "Regular"
    check(any(l == expect for l in labels), f"{expect!r} instance present")

    print("\n  -- 9. binary round-trips --")
    try:
        import io

        buf = io.BytesIO()
        vf.save(buf)
        buf.seek(0)
        rt = TTFont(buf)
        rt_tables = set(rt.keys())
        check("gvar" in rt_tables and "fvar" in rt_tables and "glyf" in rt_tables,
              "recompiles with variation tables intact",
              f"{len(rt_tables)} tables")
        check(rt["maxp"].numGlyphs == vf["maxp"].numGlyphs, "glyph count stable")
        rt.close()
    except Exception as exc:  # noqa: BLE001
        check(False, "recompiles cleanly", f"{type(exc).__name__}: {exc}")

    print("\n  -- 10. composites rebuilt on transplanted bases --")
    glyf = vf["glyf"]
    cmap = vf.getBestCmap()
    donors = {cmap[c] for c in list(range(0x41, 0x5B)) + list(range(0x30, 0x3A)) if c in cmap}
    orig = TTFont(os.path.join(
        SOURCES, "RobotoSerif-Italic-Variable.ttf" if italic else "RobotoSerif-Variable.ttf"))
    oglyf = orig["glyf"]

    def centre(gt, n):
        g = gt[n]
        g.recalcBounds(gt, boundsDone=set())
        return (g.xMin + g.xMax) / 2.0

    inherit = []
    for gn in vf.getGlyphOrder():
        g = glyf[gn]
        if g.numberOfContours == -1:
            g.expand(glyf)
            if any(c.glyphName in donors for c in getattr(g, "components", [])):
                inherit.append(gn)
    print(f"   {len(inherit)} composites sit on a transplanted base")

    # A single-base composite's advance must move by the same amount its base
    # did. Requiring equality would be wrong: localized forms such as Sacute.pl
    # are deliberately a few units wider than bare S, and that intent is kept.
    adv_bad = []
    for gn in inherit:
        g = glyf[gn]
        bases = [c.glyphName for c in g.components if c.glyphName in donors]
        if len(bases) != 1 or gn not in orig["hmtx"].metrics:
            continue
        bn = bases[0]
        want = orig["hmtx"][gn][0] + (vf["hmtx"][bn][0] - orig["hmtx"][bn][0])
        got = vf["hmtx"][gn][0]
        if abs(got - want) > 1:
            adv_bad.append(f"{gn}({got} vs {want})")
    check(not adv_bad, "composite advances track their base's width change",
          f"{len(adv_bad)} mismatched: {', '.join(adv_bad[:5])}" if adv_bad else
          f"checked {len(inherit)} composites")

    # The digraph must be as wide as its two letters.
    if "IJ" in glyf:
        want = vf["hmtx"]["I"][0] + vf["hmtx"]["J"][0]
        got = vf["hmtx"]["IJ"][0]
        check(abs(got - want) <= 2, "'IJ' digraph width tracks I + J", f"{got} vs {want}")

    # Any glyph whose ink actually moved -- transplanted letters plus the
    # intermediate composites that alias them (Cyrillic Ye -> Latin E).
    shared = [n for n in vf.getGlyphOrder() if n in oglyf]
    movedset = {n for n in shared if abs(centre(glyf, n) - centre(oglyf, n)) > 0.01}
    nested = sorted(movedset - donors)
    print(f"   {len(movedset)} glyphs moved in total, {len(nested)} of them nested composites")

    # Accent-to-base relationship preserved from the original design, checked
    # against every moved base including the nested ones.
    drift = []
    checked = 0
    for gn in shared:
        g = glyf[gn]
        if g.numberOfContours != -1:
            continue
        og = oglyf[gn]
        og.expand(oglyf)
        if og.numberOfContours != -1 or len(og.components) != len(g.components):
            continue
        bases = [c for c in g.components if c.glyphName in movedset]
        if len(bases) != 1 or len(g.components) < 2:
            continue
        bn = bases[0].glyphName
        acc = [c for c in g.components if c.glyphName not in movedset]
        oacc = [c for c in og.components if c.glyphName not in movedset]
        if not acc or len(acc) != len(oacc):
            continue
        obases = [c for c in og.components if c.glyphName == bn]
        if not obases:
            continue
        checked += 1
        new_rel = (getattr(acc[0], "x", 0) + centre(glyf, acc[0].glyphName)) - \
                  (getattr(bases[0], "x", 0) + centre(glyf, bn))
        old_rel = (getattr(oacc[0], "x", 0) + centre(oglyf, oacc[0].glyphName)) - \
                  (getattr(obases[0], "x", 0) + centre(oglyf, bn))
        if abs(new_rel - old_rel) > 2.0:
            drift.append(f"{gn}({new_rel - old_rel:+.1f})")
    check(not drift, "diacritic offsets preserve the original design relationship",
          f"{len(drift)} drifted: {', '.join(drift[:6])}" if drift else
          f"checked {checked} accented composites, max drift <= 2 units")

    if italic:
        print("\n  -- 11. italic g family defaults to the double-story form --")
        g_family = (0x67, 0x11D, 0x11F, 0x121, 0x123, 0x1E7, 0x1E21)
        src_cmap = orig.getBestCmap()
        built_cmap = vf.getBestCmap()
        order = set(vf.getGlyphOrder())
        wrong = [
            f"U+{cp:04X}({built_cmap.get(cp)} != {src_cmap[cp]}.alt)"
            for cp in g_family
            if built_cmap.get(cp) != src_cmap[cp] + ".alt" or src_cmap[cp] + ".alt" not in order
        ]
        check(not wrong, "g and its six accented siblings map to their double-story alternates",
              ", ".join(wrong) if wrong else f"{len(g_family)} code points")

        gsub = vf["GSUB"].table
        ss03_ids = {li for fr in gsub.FeatureList.FeatureRecord if fr.FeatureTag == "ss03"
                    for li in fr.Feature.LookupListIndex}
        got_map = {}
        for li in ss03_ids:
            for st in gsub.LookupList.Lookup[li].SubTable:
                got_map.update(getattr(st, "ExtSubTable", st).mapping)
        want_map = {src_cmap[cp] + ".alt": src_cmap[cp] for cp in g_family}
        check(got_map == want_map, "ss03 is inverted: it selects the single-story g",
              f"{len(got_map)} substitutions")

        # The Bulgarian de forms name `g` directly and must keep the single-story shape.
        de_ok = True
        for n in ("de.bgr", "de.locl"):
            if n in glyf:
                gl = glyf[n]
                gl.expand(glyf)
                de_ok &= [c.glyphName for c in gl.components] == ["g"]
        check(de_ok, "Bulgarian de.bgr / de.locl still sit on the single-story g")
    orig.close()

    notes.append(f"{style}: {len(inherit)} composites rebuilt on transplanted bases")
    vf.close()

    verify_capitals(path, italic, matched)
    verify_anchors(path, italic)
    verify_spacing(path, italic, matched)
    verify_strokes(path, italic)


def main() -> int:
    verify("UPRIGHT", "RobotoSairif-Variable.ttf", italic=False)
    verify("ITALIC", "RobotoSairif-Italic-Variable.ttf", italic=True)

    print("")
    print("=" * 74)
    for n in notes:
        print(f"  note: {n}")
    print("=" * 74)
    if failures:
        print(f"  {len(failures)} CHECK(S) FAILED:")
        for f in failures:
            print(f"    - {f}")
        return 1
    print("  ALL CHECKS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
