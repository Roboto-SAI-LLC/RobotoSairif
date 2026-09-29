"""Shape-aware spacing measurement shared by the build and the verifier.

The spacing of a letter pair is measured as the *minimum ink gap* between the
two real outlines: each glyph's left and right edge is sampled every few units
of height, the right glyph is placed at the left glyph's advance plus any GPOS
kerning, and the smallest horizontal distance over the heights both glyphs
share is the gap. Negative means the letters overlap.

Kerning is evaluated the way a shaper applies it: every lookup in the `kern`
feature runs in LookupList order and their adjustments add up; within one
lookup the first subtable that applies wins (a format 1 subtable applies only
when it has that exact pair, a format 2 subtable whenever the first glyph is in
its coverage).
"""

from __future__ import annotations

from fontTools.pens.basePen import BasePen
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

STEP = 5  # sampling pitch, font units


class FlattenPen(BasePen):
    """Collects an outline as straight segments (curves flattened)."""

    def __init__(self, glyphset):
        super().__init__(glyphset)
        self.segs: list = []
        self._start = self._cur = None

    def _moveTo(self, p):
        self._start = self._cur = p

    def _lineTo(self, p):
        self.segs.append((self._cur, p))
        self._cur = p

    def _qCurveToOne(self, p1, p2):
        p0 = self._cur
        prev = p0
        for i in range(1, 13):
            t = i / 12
            pt = ((1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t * t * p2[0],
                  (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t * t * p2[1])
            self.segs.append((prev, pt))
            prev = pt
        self._cur = p2

    def _curveToOne(self, p1, p2, p3):
        p0 = self._cur
        prev = p0
        for i in range(1, 17):
            t = i / 16
            m = 1 - t
            pt = (m ** 3 * p0[0] + 3 * m * m * t * p1[0] + 3 * m * t * t * p2[0] + t ** 3 * p3[0],
                  m ** 3 * p0[1] + 3 * m * m * t * p1[1] + 3 * m * t * t * p2[1] + t ** 3 * p3[1])
            self.segs.append((prev, pt))
            prev = pt
        self._cur = p3

    def _closePath(self):
        if self._cur != self._start:
            self.segs.append((self._cur, self._start))
        self._cur = self._start


def profiles(glyphset, name, scale: float = 1.0):
    """(left edge, right edge) of a glyph, each a {height: x} dict."""
    pen = FlattenPen(glyphset)
    glyphset[name].draw(pen)
    left: dict = {}
    right: dict = {}
    for (x0, y0), (x1, y1) in pen.segs:
        x0, y0, x1, y1 = x0 * scale, y0 * scale, x1 * scale, y1 * scale
        if y0 == y1:
            continue
        lo, hi = (y0, y1) if y0 < y1 else (y1, y0)
        y = (int(lo // STEP) + 1) * STEP
        while y <= hi:
            x = x0 + (x1 - x0) * (y - y0) / (y1 - y0)
            if x < left.get(y, x + 1):
                left[y] = x
            if x > right.get(y, x - 1):
                right[y] = x
            y += STEP
    return left, right


def ink_bounds(glyphset, name):
    """(xMin, xMax) of the glyph's ink, or None for an empty glyph."""
    pen = FlattenPen(glyphset)
    glyphset[name].draw(pen)
    xs = [p[0] for seg in pen.segs for p in seg]
    return (min(xs), max(xs)) if xs else None


class Kerning:
    """Evaluates a font's `kern` feature for glyph pairs."""

    def __init__(self, font: TTFont):
        self.lookups = []
        if "GPOS" not in font:
            return
        gpos = font["GPOS"].table
        ids = sorted({li for fr in gpos.FeatureList.FeatureRecord if fr.FeatureTag == "kern"
                      for li in fr.Feature.LookupListIndex})
        for li in ids:
            subtables = []
            for st in gpos.LookupList.Lookup[li].SubTable:
                st = getattr(st, "ExtSubTable", st)
                if getattr(st, "LookupType", 2) != 2:
                    continue
                if st.Format == 1:
                    pairs = {}
                    for first, ps in zip(st.Coverage.glyphs, st.PairSet):
                        for rec in ps.PairValueRecord:
                            pairs[(first, rec.SecondGlyph)] = getattr(rec.Value1, "XAdvance", 0) or 0
                    subtables.append(("pairs", set(st.Coverage.glyphs), pairs))
                else:
                    subtables.append(("classes", set(st.Coverage.glyphs), st))
            self.lookups.append(subtables)

    def value(self, a: str, b: str) -> int:
        total = 0
        for subtables in self.lookups:
            for kind, coverage, data in subtables:
                if a not in coverage:
                    continue
                if kind == "pairs":
                    if (a, b) in data:
                        total += data[(a, b)]
                        break
                    continue
                c1 = data.ClassDef1.classDefs.get(a, 0)
                c2 = data.ClassDef2.classDefs.get(b, 0)
                if c1 < len(data.Class1Record) and c2 < len(data.Class1Record[c1].Class2Record):
                    total += getattr(data.Class1Record[c1].Class2Record[c2].Value1, "XAdvance", 0) or 0
                break
        return total


def gap_profile(left_prof, right_prof, advance_plus_kern: float) -> list:
    """Horizontal ink gap at every height both glyphs occupy (empty if none)."""
    _, ra = left_prof
    lb, _ = right_prof
    return [advance_plus_kern + lb[y] - ra[y] for y in sorted(ra.keys() & lb.keys())]


def min_gap(left_prof, right_prof, advance_plus_kern: float):
    """Smallest horizontal ink gap -- the collision measure -- or None."""
    gaps = gap_profile(left_prof, right_prof, advance_plus_kern)
    return min(gaps) if gaps else None


CAVITY_CAP = 250  # font units: a gap deeper than this counts as this much


def white_space(gaps: list, shift: float = 0.0) -> float:
    """Average white space between two glyphs, deep hollows capped.

    This is what a reader perceives as a pair's spacing, and what the kerning
    correction matches. The closest point alone is the wrong target: a serif
    that only grazes the other glyph's height (Roboto Serif's drooping T arm at
    the exact top of an r) flipped it by 200+ units between neighbouring
    weights, and matching it would have pushed the r against Cinzel's stem.
    Capping stops the space under a T or a V from swamping the average.
    """
    return sum(min(g + shift, CAVITY_CAP) for g in gaps) / len(gaps)


def spacing_shift_detail(now: list, target: list, floor_margin: float = 15.0, loosen: bool = True):
    """(shift, guarded): the shift giving `now` the white space of `target`.

    Solved by bisection (the capped average is monotonic in the shift), then
    held back if it would bring the ink closer than the design itself does --
    or closer than `floor_margin` units where the design keeps them apart.
    `guarded` says the hold-back decided the answer.

    With `loosen=False` the white-space match may only tighten; any loosening
    comes from the collision hold-back alone. That is the rule for pairs whose
    two letters come from different designs: an average is fooled by open
    shapes. Cinzel's F has a long middle arm ending in a tall serif, which the
    eye reads as open space but the average counts as crowding -- matching it
    pushed the u away from the F ("F uego"). Every correction that looked
    right was a tightening (Ty, Tw, Vo, Wo, Yo, Ro); every loosening that was
    right was a collision (Cinzel's Q tail, R's leg), which the hold-back covers.
    """
    if not now or not target:
        return None, False
    want = white_space(target)
    lo, hi = -600.0, 600.0
    for _ in range(40):
        mid = (lo + hi) / 2
        if white_space(now, mid) < want:
            lo = mid
        else:
            hi = mid
    shift = (lo + hi) / 2
    if not loosen:
        shift = min(shift, 0.0)
    floor = min(min(target), floor_margin) - min(now)
    return (floor, True) if floor > shift else (shift, False)


def spacing_shift(now: list, target: list, floor_margin: float = 15.0, loosen: bool = True):
    """The shift alone; see spacing_shift_detail."""
    return spacing_shift_detail(now, target, floor_margin, loosen)[0]


def instance(font_or_path, location: dict) -> TTFont:
    """A static instance, clamped to the font's own axis ranges."""
    font = TTFont(font_or_path) if isinstance(font_or_path, str) else font_or_path
    axes = {a.axisTag: (a.minValue, a.maxValue) for a in font["fvar"].axes}
    loc = {k: min(max(v, axes[k][0]), axes[k][1]) for k, v in location.items() if k in axes}
    if "wdth" in axes:
        loc.setdefault("wdth", 100)
    if "GRAD" in axes:
        loc.setdefault("GRAD", 0)
    instantiateVariableFont(font, loc, inplace=True, updateFontNames=False)
    return font
