#!/usr/bin/env python3
"""
Build the Roboto Sairif variable font family.

Roboto Sairif is a composite display face for the Roboto SAI "Fuego Eterno"
brand. It is assembled from three real Google Fonts sources:

    A-Z + every capital Cinzel draws  <- Cinzel        monumental Roman capitals, at
                                                       the weight whose stems match
                                                       Roboto Serif's own capitals
    capitals Cinzel has no design for <- Roboto Serif  unchanged
    0-9  (U+30-39)                    <- Roboto Slab   geometric slab numerals
    everything else                   <- Roboto Serif  opsz-tuned display serif

then re-fits the kerning around the Cinzel capitals (correct_kerning) and puts
the mark anchors back on the re-drawn letters (realign_anchors).

The Claude Design prototype faked this with four @font-face rules split by
`unicode-range`. That works in a browser but produces no font binary, so the
face cannot be installed, used in native apps, or embedded in documents. This
script does the real merge and emits a single binary per style.

How the merge preserves variability
-----------------------------------
Rather than flattening to static instances, donor glyphs are transplanted into
Roboto Serif *in place* (same glyph names, so GSUB/GPOS/cmap stay valid) and
their variation data is rebuilt in the output's axis space:

  * Each donor is instantiated at a ladder of weights, which correctly applies
    that donor's own `avar` curve (Cinzel and Roboto Slab both have one;
    Roboto Serif does not).
  * Those samples become masters of a fresh `VariationModel`, so the emitted
    `gvar` tuples reproduce the donor's real interpolation, not a straight line
    between its extremes.
  * Donor tuples peak on `wght` only, so caps and digits are correctly
    invariant along `opsz` -- neither Cinzel nor Roboto Slab has an optical
    size design to interpolate.
  * Cinzel is a lighter design than Roboto Serif: taken at the same weight
    number, its strokes came out ~25% thinner than the lowercase beside them
    (Roberto, 2026-09-23: "they look skinny compared to the rest"). So every
    weight step takes the Cinzel weight whose H stem, scaled to the cap line,
    equals Roboto Serif's own H stem at that step (400 -> ~494, 700 -> ~847).
    Cinzel draws nothing heavier than 900, which only matches Roboto Serif
    ~745, so from there up the caps hold Cinzel 900 (8% light at 800, 20% at
    900); below ~300 they hold Cinzel's lightest drawn weight.

`HVAR` is dropped so advance widths vary from `gvar` phantom points for every
glyph uniformly; keeping Roboto Serif's HVAR would pin stale advances onto the
transplanted outlines.

The italic's g
--------------
Roboto Serif Italic draws its default lowercase g single-story (cursive) and
ships the double-story form as stylistic set `ss03`. The brand wants the
double-story g in both styles, so the italic build makes that alternate the
default: the character map points g and its six accented siblings at their
designer-drawn `.alt` glyphs, and `ss03` is inverted to select the single-story
form. Only `cmap` and `GSUB` change -- no outline, advance or variation data is
edited, so every glyph keeps the spacing, kerning and accent placement its
designers gave it.

Usage
-----
    python tools/build_roboto_sairif.py
    python tools/build_roboto_sairif.py --keep-all-axes   # also keep wdth+GRAD
"""

from __future__ import annotations

import argparse
import io
import math
import os
import sys
import unicodedata
from array import array
from collections import defaultdict

from fontTools.misc.timeTools import timestampSinceEpoch
from fontTools.otlLib import builder as otl_builder
from fontTools.ttLib import TTFont
from fontTools.ttLib.tables import otTables as ot
from fontTools.ttLib.tables import ttProgram
from fontTools.ttLib.tables._g_l_y_f import Glyph, GlyphCoordinates
from fontTools.ttLib.tables.TupleVariation import TupleVariation
from fontTools.varLib import builder as var_builder
from fontTools.varLib.instancer import instantiateVariableFont
from fontTools.varLib.models import VariationModel

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sairif_spacing import (  # noqa: E402
    FlattenPen,
    Kerning,
    gap_profile,
    instance,
    profiles,
    spacing_shift_detail,
)

# --------------------------------------------------------------------------
# Configuration
# --------------------------------------------------------------------------

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SOURCES = os.path.join(ROOT, "sources")
OUT_DIR = os.path.join(ROOT, "fonts")

FAMILY = "Roboto Sairif"
PS_FAMILY = "RobotoSairif"
VERSION = "1.000"

# Release date stamped into head.created/modified. Pinning it makes builds
# byte-for-byte reproducible -- otherwise fontTools writes "now" and every
# rebuild produces a different binary, which turns font diffs into noise.
# Override with SOURCE_DATE_EPOCH (the usual reproducible-builds convention).
BUILD_EPOCH = int(os.environ.get("SOURCE_DATE_EPOCH", "1773532800"))  # 2026-03-15Z

CAPS = tuple(range(0x41, 0x5B))    # A-Z  -> Cinzel
DIGITS = tuple(range(0x30, 0x3A))  # 0-9  -> Roboto Slab

# Weight ladders used as interpolation masters for each donor. Denser than the
# two extremes so each donor's avar-warped curve survives the transplant.
CAP_STEPS = (100, 200, 300, 400, 500, 600, 700, 800, 900)   # Sairif weights; Cinzel matched per step
CINZEL_SAMPLES = (400, 500, 600, 700, 800, 900)              # Cinzel's own range, sampled for the match
SLAB_STEPS = (100, 200, 300, 400, 500, 600, 700, 800, 900)

# Base (Roboto Serif) wght axis: 100 .. 400 .. 900, and it has no avar, so
# normalization is piecewise linear around the 400 default.
WGHT_MIN, WGHT_DEF, WGHT_MAX = 100.0, 400.0, 900.0

# Oblique shear for the italic build. Roboto Serif Italic reports
# post.italicAngle -10.0; Cinzel and Roboto Slab ship no italic, so their
# contribution is sheared to match -- the "Roboto Slab oblique" in the brief.
ITALIC_ANGLE = -10.0

# Stylistic set that holds the italic's double-story g (a single-substitution
# lookup used by nothing else). The italic build makes it the default and
# inverts it -- see default_to_stylistic_alternate().
ITALIC_DEFAULT_ALTERNATE_SET = "ss03"

# Characters Cinzel draws but encodes under another code point.
DONOR_ALIASES = {0x2126: 0x03A9}  # OHM SIGN <- GREEK CAPITAL LETTER OMEGA

# Optical size at which Roboto Serif's H stem is measured to pick each step's
# Cinzel weight. Stems barely move with opsz (hairlines do), so one size serves.
# Capitals Cinzel does not draw (most Cyrillic, Pinyin/Vietnamese forms, schwa,
# capital sharp s...) are left exactly as Roboto Serif drew them: now that the
# Cinzel capitals match Roboto Serif's weight, they no longer need lightening.
MATCH_OPSZ = 72.0

# Kerning correction, measured on a grid over both axes: the correction moves
# with weight (Cinzel's capitals and Roboto Serif's lowercase grow differently)
# and with optical size, most between opsz 8 and 20 and for a few pairs between
# 72 and 144, where Roboto Serif's own kerning changes. A correction measured at
# one opsz over-tightened those pairs at 144.
# opsz 12: once the capitals were matched to Roboto Serif's weight, the collision
# hold-back that opsz 8 needs (T's arm over y, v, r) stopped fading out by 12 --
# interpolated from 8 and 20, "yT" at 400/12 sat ~140 units looser than it had
# to. A master at 12 measures text sizes directly.
# wght 800: the capitals stop growing at ~745 (Cinzel's heaviest drawing) while
# the lowercase keeps going, so the correction bends there; blended from 700 and
# 900, the italic's F ran into the p at 800/110 (7 units of overlap).
KERN_WGHT = (100, 400, 550, 700, 800, 900)
KERN_OPSZ = (8, 12, 20, 72, 144)
KERN_MIN_UNITS = 5  # smaller corrections are noise, not spacing
KERN_QUANTUM = 2    # corrections are rounded to this, so identical rows share storage
KERN_LATIN_LIMIT = 0x0180  # lowercase partners: Basic Latin through Latin Extended-A
# Partners whose corrections agree within this many units, against every
# capital at every master, share one kerning class. The correction depends
# mostly on which heights the partner occupies (x-height letters behave alike,
# ascenders alike), so this collapses ~6,000 variation rows to a fraction.
KERN_CLUSTER_TOLERANCE = 3
# A guarded master more than this much looser than a grid neighbour marks a
# cliff that interpolation would cut through ("gT": -91 at Bold, -3 at Black).
KERN_GUARD_STEP = 40
KERN_PUNCTUATION = ".,:;!?¡¿'\"‘’“”()[]{}-–—/&«»‹›*"

WEIGHT_NAMES = {
    100: "Thin",
    200: "ExtraLight",
    300: "Light",
    400: "Regular",
    500: "Medium",
    600: "SemiBold",
    700: "Bold",
    800: "ExtraBold",
    900: "Black",
}


# --------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------


def log(msg: str) -> None:
    print(msg, flush=True)


def norm_wght(w: float) -> float:
    """Normalize a wght user value into the base font's axis space."""
    if w >= WGHT_DEF:
        return (w - WGHT_DEF) / (WGHT_MAX - WGHT_DEF)
    return (w - WGHT_DEF) / (WGHT_DEF - WGHT_MIN)


def donor_scale(base_cap: float, donor_path: str) -> float:
    """Factor that lands a donor's capitals on the base font's cap line.

    Donor coordinates are raw font units that get reinterpreted as base units
    once transplanted, so matching absolute cap heights also absorbs any
    units-per-em difference (Roboto Slab is 2048upm against Roboto Serif's
    1000). Do not additionally multiply by the upm ratio -- that scales twice.
    """
    f = TTFont(donor_path)
    try:
        return base_cap / cap_height(f)
    finally:
        f.close()


def cap_height(font: TTFont) -> float:
    """Cap height in the font's own units, falling back to a measurement of H."""
    os2 = font["OS/2"]
    ch = getattr(os2, "sCapHeight", 0)
    if ch:
        return float(ch)
    glyf = font["glyf"]
    name = font.getBestCmap()[0x48]
    g = glyf[name]
    g.recalcBounds(glyf)
    return float(g.yMax)


def instantiate_ladder(path: str, steps) -> dict:
    """Static instances of a donor at each weight in `steps`."""
    out = {}
    for w in steps:
        f = TTFont(path)
        instantiateVariableFont(f, {"wght": w}, inplace=True, updateFontNames=False)
        out[w] = f
    return out


def transform_coords(coords: GlyphCoordinates, scale: float, shear: float):
    """Scale every point; shear only real contour points.

    The last four entries are gvar phantom points. Two encode horizontal
    metrics as (x, 0) and two encode vertical metrics as (0, y); shearing them
    would corrupt the advance width and vertical origin, so they are scaled
    only -- which is also what a synthetic oblique does to advances.
    """
    out = coords.copy()
    out.scale((scale, scale))
    if shear:
        for i in range(len(out) - 4):
            x, y = out[i]
            out[i] = (x + shear * y, y)
    return out


def build_glyph_from_controls(controls) -> Glyph:
    """A fresh simple-outline Glyph with the donor's contour structure.

    Donor hinting is deliberately dropped: its bytecode was written against the
    donor's own CVT/prep, which is not the one shipping in this binary.
    """
    g = Glyph()
    g.numberOfContours = controls.numberOfContours
    g.endPtsOfContours = list(controls.endPts)
    g.flags = array("B", controls.flags)
    g.coordinates = GlyphCoordinates([(0, 0)] * len(controls.flags))
    g.program = ttProgram.Program()
    g.program.fromBytecode(b"")
    return g


def flatten_composite(font: TTFont, name: str) -> None:
    """Replace a composite glyph with the simple outline it draws.

    Cinzel builds some capitals from parts (S + caron), which the transplant
    cannot move as-is: the parts' names mean nothing in the base font. The
    drawn contours are the same thing expressed without references. Same
    components in every master, so the point structure stays compatible.
    """
    glyf = font["glyf"]
    g = glyf[name]
    if g.numberOfContours != -1:
        return
    coords, end_pts, flags = g.getCoordinates(glyf)
    flat = Glyph()
    flat.numberOfContours = len(end_pts)
    flat.endPtsOfContours = list(end_pts)
    flat.flags = array("B", [f & 0x01 for f in flags])  # keep on-curve bits only
    flat.coordinates = GlyphCoordinates(coords)
    flat.program = ttProgram.Program()
    flat.program.fromBytecode(b"")
    glyf[name] = flat
    flat.recalcBounds(glyf)


def transplant(
    base: TTFont,
    donor_instances: dict,
    steps,
    codepoints,
    scale: float,
    shear: float,
    label: str,
    aliases: dict | None = None,
) -> set:
    """Move `codepoints` from a donor ladder into `base`, variations included.

    Returns the names of the base glyphs that were replaced. `aliases` maps a
    base code point to the donor code point that draws it (the Ohm sign is
    Cinzel's Omega).
    """
    base_glyf = base["glyf"]
    base_hmtx = base["hmtx"].metrics
    base_cmap = base.getBestCmap()
    gvar = base["gvar"]
    aliases = aliases or {}

    default_font = donor_instances[WGHT_DEF]
    default_glyf = default_font["glyf"]
    default_hmtx = default_font["hmtx"].metrics
    donor_cmap = default_font.getBestCmap()

    # Masters, in the order handed to VariationModel.
    locations = [{"wght": norm_wght(w)} for w in steps]
    locations = [{k: v for k, v in loc.items() if v != 0} for loc in locations]
    model = VariationModel(locations, axisOrder=["wght", "opsz"])

    moved: set = set()
    for cp in codepoints:
        base_name = base_cmap.get(cp)
        donor_name = donor_cmap.get(aliases.get(cp, cp))
        if base_name is None or donor_name is None:
            log(f"    ! U+{cp:04X} missing (base={base_name}, donor={donor_name}) - skipped")
            continue
        if base_name in moved:
            continue  # two code points sharing one glyph (Eth and D-stroke)

        for f in donor_instances.values():
            flatten_composite(f, donor_name)

        # Gather one master per weight step.
        masters = []
        for w in steps:
            f = donor_instances[w]
            got = f["glyf"]._getCoordinatesAndControls(donor_name, f["hmtx"].metrics)
            if got is None:
                raise RuntimeError(f"{donor_name} absent from {label} instance {w}")
            coords, _ = got
            masters.append(transform_coords(coords, scale, shear))

        # Install the donor's outline structure, then its default coordinates.
        got = default_glyf._getCoordinatesAndControls(donor_name, default_hmtx)
        _, controls = got
        if controls.numberOfContours <= 0:
            log(f"    ! {donor_name} is not a simple outline - skipped")
            continue

        base_glyf[base_name] = build_glyph_from_controls(controls)
        default_coords = masters[steps.index(int(WGHT_DEF))]
        base_glyf._setCoordinates(base_name, default_coords, base_hmtx)

        # Rebuild variation deltas in the output's axis space.
        deltas = model.getDeltas(masters)
        tuples = []
        for delta, support in zip(deltas[1:], model.supports[1:]):
            d = delta.copy()
            d.toInt()
            if any(x != 0 or y != 0 for x, y in d):
                tuples.append(TupleVariation(support, list(d)))
        gvar.variations[base_name] = tuples
        moved.add(base_name)

    log(f"    {label}: {len(moved)} glyphs transplanted (scale {scale:.6f}, shear {shear:.5f})")
    return moved


def is_capital(cp: int) -> bool:
    return unicodedata.category(chr(cp)) in ("Lu", "Lt")


def drawn_capitals(base: TTFont) -> dict:
    """Capital code points whose glyph Roboto Serif draws as its own outline.

    Composites are left out on purpose: an accented capital built on a letter
    follows that letter when realign_composites repairs it.
    """
    glyf = base["glyf"]
    out: dict = {}
    for cp, name in sorted(base.getBestCmap().items()):
        if is_capital(cp) and glyf[name].numberOfContours != -1 and name not in out.values():
            out[cp] = name
    return out


def stem_width(font: TTFont, italic_angle: float = 0.0) -> float:
    """Horizontal thickness of the left stem of H, measured a quarter of the way up."""
    gs = font.getGlyphSet()
    name = font.getBestCmap()[0x48]
    pen = FlattenPen(gs)
    gs[name].draw(pen)
    y = 0.25 * cap_height(font)
    xs = sorted(x0 + (x1 - x0) * (y - y0) / (y1 - y0)
                for (x0, y0), (x1, y1) in pen.segs if (y0 - y) * (y1 - y) < 0)
    width = xs[1] - xs[0]
    # A slanted stem is wider measured horizontally than across.
    return width * math.cos(math.radians(abs(italic_angle)))


def cinzel_weights_matching_serif(serif_src: str, cinzel_src: str, cinzel_scale: float,
                                  italic_angle: float) -> dict:
    """For each Sairif weight step, the Cinzel weight whose capitals match Roboto Serif's.

    "Match" is the H stem: Roboto Serif's own at that weight (display optical
    size) against Cinzel's, scaled to the Sairif cap line -- and, in the italic,
    as thick across the stroke once sheared, which is what the eye compares.
    Cinzel is sampled across its drawn range and interpolated (its stem grows
    almost exactly linearly: 66, 95, 123, 152, 180, 208 units at 400..900).
    Outside that range a step holds Cinzel's nearest drawn weight: extrapolating
    lighter thins its hairlines toward nothing, and extrapolating heavier (tried
    2026-09-23) made the heaviest capitals collide with the lowercase, so the
    kerning's collision guard held pairs apart all the way down to 700 ("yT",
    "Tv" ~90 units loose there).
    """
    across = math.cos(math.radians(abs(italic_angle)))
    cz = []
    for c in CINZEL_SAMPLES:
        f = instance(cinzel_src, {"wght": c})
        cz.append((c, stem_width(f) * cinzel_scale * across))
        f.close()
    out = {}
    for w in CAP_STEPS:
        f = instance(serif_src, {"wght": w, "opsz": MATCH_OPSZ})
        target = stem_width(f, italic_angle)
        f.close()
        pair = next(((a, b) for a, b in zip(cz, cz[1:]) if a[1] <= target <= b[1]), None)
        if pair is None:
            pair = (cz[0], cz[1]) if target < cz[0][1] else (cz[-2], cz[-1])
        (c0, s0), (c1, s1) = pair
        c = c0 + (c1 - c0) * (target - s0) / (s1 - s0)
        out[w] = round(min(float(CINZEL_SAMPLES[-1]), max(float(CINZEL_SAMPLES[0]), c)), 1)
    return out


def matched_weight(matched: dict, w: float) -> float:
    """The Cinzel weight for any Sairif weight, interpolated between the matched steps."""
    steps = sorted(matched)
    if w <= steps[0]:
        return matched[steps[0]]
    for a, b in zip(steps, steps[1:]):
        if a <= w <= b:
            return matched[a] + (matched[b] - matched[a]) * (w - a) / (b - a)
    return matched[steps[-1]]


def cinzel_at(cinzel_src: str, weight: float) -> TTFont:
    """A static Cinzel at `weight` -- always inside its drawn range (see above)."""
    return instance(cinzel_src, {"wght": weight})


def ink_centre(glyf, name: str) -> float:
    g = glyf[name]
    g.recalcBounds(glyf, boundsDone=set())
    return (g.xMin + g.xMax) / 2.0


def composite_depth(glyf, name: str, cache: dict, stack=()) -> int:
    """0 for a simple outline, else 1 + the deepest component."""
    if name in cache:
        return cache[name]
    if name in stack:  # defensive: a malformed font could self-reference
        cache[name] = 0
        return 0
    g = glyf[name]
    if g.numberOfContours != -1:
        cache[name] = 0
        return 0
    g.expand(glyf)
    comps = getattr(g, "components", None) or []
    d = 1 + max(
        (composite_depth(glyf, c.glyphName, cache, stack + (name,)) for c in comps),
        default=0,
    )
    cache[name] = d
    return d


def realign_composites(font: TTFont, orig_centres: dict, orig_advances: dict) -> None:
    """Repair composite glyphs that are built on transplanted bases.

    Accented capitals (Aacute, Ntilde, ...) and digraphs (IJ) are composites:
    component references plus offsets tuned to Roboto Serif's letterforms.
    Swapping a base for Cinzel or Roboto Slab breaks two things at once:

      * the diacritic no longer sits over the letter -- the acute on E landed
        65 units (6.5% of em) off centre;
      * the composite keeps Roboto Serif's advance width, so Aacute stayed
        699 units wide around a 722-wide Cinzel A, clipping the next glyph.

    Both are fixed by replaying each composite as a pen run: every base is set
    down at the running pen position, the pen advances by that base's *new*
    width, and diacritics shift by exactly how far the ink centre of the base
    they belong to has moved. Preserving that relationship (rather than simply
    centring) keeps any deliberate off-centring from the original design.

    Composites are walked shallowest-first because the breakage nests: Cyrillic
    Yo is a composite over Cyrillic Ye, which is itself a composite aliased to
    Latin E. Fixing Ye moves its ink, so Yo has to be corrected afterwards
    against the already-updated child. Anything whose own centre or advance ends
    up moving joins the set of moved bases for the next depth.

    Vertical offsets are untouched: the donors are scaled to Roboto Serif's cap
    height, so accents already clear the capitals.
    """
    glyf = font["glyf"]
    hmtx = font["hmtx"].metrics
    moved = {n for n in orig_centres if ink_centre(glyf, n) != orig_centres[n]
             or hmtx[n][0] != orig_advances[n]}

    depths: dict = {}
    order = sorted(
        (n for n in font.getGlyphOrder()),
        key=lambda n: composite_depth(glyf, n, depths),
    )

    touched = 0
    rewidened = 0
    for name in order:
        if depths.get(name, 0) == 0:
            continue
        g = glyf[name]
        g.expand(glyf)
        comps = getattr(g, "components", None)
        if not comps:
            continue
        bases = [c for c in comps if c.glyphName in moved]
        if not bases:
            continue

        single_base = len(bases) == 1
        pen_new = None
        accent_dx = 0.0
        adv_delta = 0
        changed = False

        # First pass: place the bases and learn how far their ink moved.
        for c in comps:
            gn = c.glyphName
            if gn not in moved:
                continue
            orig_x = getattr(c, "x", 0)
            # The first base holds its position; later ones follow the pen.
            new_x = orig_x if pen_new is None else pen_new
            accent_dx = (new_x + ink_centre(glyf, gn)) - (orig_x + orig_centres[gn])
            pen_new = new_x + hmtx[gn][0]
            adv_delta += hmtx[gn][0] - orig_advances[gn]
            if hasattr(c, "x") and int(round(new_x)) != orig_x:
                c.x = int(round(new_x))
                changed = True
            if single_base:
                break

        # Second pass: carry the diacritics along. With one base the shift
        # applies regardless of component order; with several, each diacritic
        # follows the nearest preceding base (how IJacute's two acutes sit).
        if single_base:
            if accent_dx:
                for c in comps:
                    if c.glyphName in moved or not hasattr(c, "x"):
                        continue
                    c.x = int(round(c.x + accent_dx))
                    changed = True
        else:
            run_dx = 0.0
            pen = None
            for c in comps:
                gn = c.glyphName
                if gn in moved:
                    orig_x = getattr(c, "x", 0)
                    new_x = orig_x if pen is None else pen
                    run_dx = (new_x + ink_centre(glyf, gn)) - (orig_x + orig_centres[gn])
                    pen = new_x + hmtx[gn][0]
                elif run_dx and hasattr(c, "x"):
                    c.x = int(round(c.x + run_dx))
                    changed = True

        if adv_delta:
            hmtx[name] = (max(0, hmtx[name][0] + adv_delta), hmtx[name][1])
            changed = True
            rewidened += 1

        if not changed:
            continue

        g.recalcBounds(glyf, boundsDone=set())
        hmtx[name] = (hmtx[name][0], g.xMin)
        touched += 1

        if ink_centre(glyf, name) != orig_centres.get(name, None) or \
                hmtx[name][0] != orig_advances.get(name, None):
            moved.add(name)

    log(f"  realigned {touched} composite glyphs ({rewidened} advance widths corrected)")


def base_leaf(glyf, name: str, cache: dict) -> str:
    """The simple glyph a composite is built on: its largest component, all the way down."""
    if name in cache:
        return cache[name]
    g = glyf[name]
    leaf = name
    if g.numberOfContours == -1 and getattr(g, "components", None):
        def size(comp):
            c = glyf[comp.glyphName]
            c.recalcBounds(glyf, boundsDone=set())
            return (c.xMax - c.xMin) * (c.yMax - c.yMin) if c.numberOfContours else 0
        biggest = max(g.components, key=size)
        leaf = base_leaf(glyf, biggest.glyphName, cache)
    cache[name] = leaf
    return leaf


def add_variation_rows(font: TTFont, supports: list, rows: list) -> list:
    """Append `rows` (one delta per support) to GDEF's VarStore; a VarIdx per row."""
    store = font["GDEF"].table.VarStore
    axis_tags = [a.axisTag for a in font["fvar"].axes]
    regions = store.VarRegionList.Region

    def key(region):
        return tuple((round(a.StartCoord, 4), round(a.PeakCoord, 4), round(a.EndCoord, 4))
                     for a in region.VarRegionAxis)

    region_ids = []
    for support in supports:
        region = var_builder.buildVarRegion(support, axis_tags)
        found = next((i for i, r in enumerate(regions) if key(r) == key(region)), None)
        if found is None:
            regions.append(region)
            found = len(regions) - 1
        region_ids.append(found)
    store.VarRegionList.RegionCount = len(regions)

    unique: dict = {}
    items = []
    inner = []
    for row in rows:
        t = tuple(row)
        if t not in unique:
            unique[t] = len(items)
            items.append(list(t))
        inner.append(unique[t])
    # optimize packs small deltas into bytes instead of shorts.
    store.VarData.append(var_builder.buildVarData(region_ids, items, optimize=True))
    store.VarDataCount = len(store.VarData)
    outer = len(store.VarData) - 1
    return [(outer << 16) | i for i in inner]


def correct_kerning(base: TTFont, serif_src: str, cinzel_src: str, cinzel_scale: float,
                    cinzel_names: dict, matched: dict) -> int:
    """Re-fit kerning around the transplanted Cinzel capitals.

    Roboto Serif's kerning was tuned to Roboto Serif's own capitals. Applied
    unchanged to Cinzel's, at Bold/opsz 72 it left T before y, w, v ~105 units
    too loose, V/W/Y/R before o and A-V 36-51 loose, F before u 49 too tight
    (Cinzel's F has a longer middle arm), Cinzel's Q tail cutting through g, j,
    p, y, and Y/V overlapping J, f overlapping W/Y/V -- measured, not eyeballed.
    (A first measurement by closest point reported "To" ~100 units loose; that
    was Roboto Serif's T arm serif, which hangs down to the top of the o. Along
    the stem "To" was 17 units off. See sairif_spacing.white_space.)

    Each pair is given back the spacing of the design its shapes came from:
      capital + capital   -> Cinzel's own spacing (Cinzel's widths and kerning),
                             at the Cinzel weight the capitals were taken at
                             for that Sairif weight (`matched`)
      capital + lowercase,
      lowercase/punctuation + capital -> Roboto Serif's own spacing for that pair
    "Spacing" is the average white space between the two real outlines over the
    heights they share, deep hollows capped (sairif_spacing.white_space), with a
    guard that never lets ink come closer than the design itself allows. The
    correction is measured on a grid over weight and optical size and emitted
    as a *variable* adjustment in a lookup of its own, after the original
    kerning: GPOS pair lookups add up, so Roboto Serif's kerning is untouched
    and this only carries the difference.

    A correction is measured on each family's plain letter and applied to its
    accented forms too (the class structure the original kerning already uses).
    `cinzel_names` maps each transplanted glyph to its Cinzel code point.
    """
    glyf = base["glyf"]
    cmap = base.getBestCmap()
    leaf_cache: dict = {}
    caps = sorted(cinzel_names)
    caps_set = set(caps)

    lowers = sorted({
        base_leaf(glyf, name, leaf_cache) for cp, name in cmap.items()
        if cp < KERN_LATIN_LIMIT and unicodedata.category(chr(cp)) == "Ll"
    } - caps_set)
    punct = sorted({cmap[ord(c)] for c in KERN_PUNCTUATION if ord(c) in cmap} - caps_set)
    others = lowers + punct

    families: dict = defaultdict(set)
    for name in base.getGlyphOrder():
        families[base_leaf(glyf, name, leaf_cache)].add(name)
    for p in punct:
        families[p] = {p}

    pairs = [(a, b) for a in caps for b in caps]
    pairs += [(a, b) for a in caps for b in others]
    pairs += [(a, b) for a in others for b in caps]

    def snapshot(font: TTFont) -> bytes:
        buf = io.BytesIO()
        font.save(buf)
        return buf.getvalue()

    built_bytes = snapshot(base)
    # Pin Roboto Serif's extra axes once; re-reading the 4 MB source for every
    # master was most of the measuring time.
    serif_pinned = TTFont(serif_src)
    instantiateVariableFont(serif_pinned, {"wdth": 100, "GRAD": 0}, inplace=True, updateFontNames=False)
    serif_bytes = snapshot(serif_pinned)
    serif_pinned.close()

    masters = [(w, o) for w in KERN_WGHT for o in KERN_OPSZ]
    needed = caps + others
    per_pair: dict = {p: [] for p in pairs}
    for w, o in masters:
        loc = {"wght": w, "opsz": o}
        built = instance(TTFont(io.BytesIO(built_bytes)), loc)
        serif = instance(TTFont(io.BytesIO(serif_bytes)), loc)
        cinzel = cinzel_at(cinzel_src, matched_weight(matched, w))
        c_cmap = cinzel.getBestCmap()
        c_name = {n: c_cmap[cp] for n, cp in cinzel_names.items() if cp in c_cmap}

        gb, gsr, gc = built.getGlyphSet(), serif.getGlyphSet(), cinzel.getGlyphSet()
        pb = {n: profiles(gb, n) for n in needed}
        ps = {n: profiles(gsr, n) for n in needed if n in gsr}
        pc = {n: profiles(gc, c_name[n], cinzel_scale) for n in caps if n in c_name}
        kb, ks, kc = Kerning(built), Kerning(serif), Kerning(cinzel)

        for a, b in pairs:
            now = gap_profile(pb[a], pb[b], built["hmtx"][a][0] + kb.value(a, b))
            if a in caps_set and b in caps_set:
                if a not in pc or b not in pc:
                    per_pair[(a, b)].append(None)
                    continue
                ca, cb = c_name[a], c_name[b]
                want = gap_profile(pc[a], pc[b], (cinzel["hmtx"][ca][0] + kc.value(ca, cb)) * cinzel_scale)
            else:
                if a not in ps or b not in ps:
                    per_pair[(a, b)].append(None)
                    continue
                want = gap_profile(ps[a], ps[b], serif["hmtx"][a][0] + ks.value(a, b))
            # Capital + capital is Cinzel against Cinzel: the kerning difference,
            # either way. Anything else mixes designs: tighten only, unless a
            # collision needs room (see spacing_shift_detail).
            same_design = a in caps_set and b in caps_set
            per_pair[(a, b)].append(spacing_shift_detail(now, want, loosen=same_design))
        for f in (built, serif, cinzel):
            f.close()

    opsz_axis = next(a for a in base["fvar"].axes if a.axisTag == "opsz")

    def norm_opsz(o: float) -> float:
        lo, dflt, hi = opsz_axis.minValue, opsz_axis.defaultValue, opsz_axis.maxValue
        return (o - dflt) / (hi - dflt) if o >= dflt else (o - dflt) / (dflt - lo)

    locations = [{"wght": norm_wght(w), "opsz": norm_opsz(o)} for w, o in masters]
    locations = [{k: v for k, v in loc.items() if v != 0} for loc in locations]
    model = VariationModel(locations, axisOrder=["wght", "opsz"])

    # Where the collision guard decided a master's value, the safe value can
    # change abruptly between that master and its neighbours ("gT": -91 at Bold,
    # -3 at Black, but -11 needed at 800), and plain interpolation lands in
    # between -- tighter than safe. Only at such a cliff (a guarded master more
    # than KERN_GUARD_STEP looser than a neighbour) is the neighbour raised to
    # the guarded value, so interpolation cannot undercut it. Applying this to
    # every guarded pair loosened ~2,500 ordinary pairs by 10-30 units to fix
    # three rare ones; the cliff test keeps it to the pairs that need it.
    grid = {(w, o): i for i, (w, o) in enumerate(masters)}

    def neighbours(i):
        w, o = masters[i]
        wi, oi = KERN_WGHT.index(w), KERN_OPSZ.index(o)
        out = [i]
        for dw, do in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            if 0 <= wi + dw < len(KERN_WGHT) and 0 <= oi + do < len(KERN_OPSZ):
                out.append(grid[(KERN_WGHT[wi + dw], KERN_OPSZ[oi + do])])
        return out

    guarded_pairs = 0
    quantized = {}
    for pair, results in per_pair.items():
        if any(r[0] is None for r in results):
            quantized[pair] = None
            continue
        values = [r[0] for r in results]
        adjusted = list(values)
        for i, (value, guarded) in enumerate(results):
            if not guarded:
                continue
            for j in neighbours(i):
                if value - values[j] > KERN_GUARD_STEP:
                    adjusted[j] = max(adjusted[j], value)
        if adjusted != values:
            guarded_pairs += 1
            values = adjusted
        quantized[pair] = tuple(KERN_QUANTUM * int(round(v / KERN_QUANTUM)) for v in values)
    log(f"  kerning: {guarded_pairs} pairs loosened around a collision cliff on the grid")

    def cluster(names, vector_of):
        """Greedy groups of names whose vectors agree within the tolerance everywhere."""
        groups: list = []  # [representative, vector, members]
        for n in names:
            v = vector_of(n)
            for g in groups:
                if len(g[1]) == len(v) and all(
                    (x is None and y is None) or (x is not None and y is not None
                                                  and abs(x - y) <= KERN_CLUSTER_TOLERANCE)
                    for x, y in zip(v, g[1])
                ):
                    g[2].append(n)
                    break
            else:
                groups.append([n, v, [n]])
        return groups

    def flat(values_list):
        return [x for vals in values_list for x in (vals if vals is not None else (None,))]

    right_groups = cluster(others, lambda n: flat(quantized[(a, n)] for a in caps))
    left_groups = cluster(others, lambda n: flat(quantized[(n, b)] for b in caps))

    def members(names):
        return tuple(sorted(set().union(*(families[n] for n in names))))

    candidates = [((a, b), families[a], families[b]) for a in caps for b in caps]
    candidates += [((a, g[0]), families[a], members(g[2])) for a in caps for g in right_groups]
    candidates += [((g[0], b), members(g[2]), families[b]) for g in left_groups for b in caps]

    kept = []
    for pair, left, right in candidates:
        values = quantized[pair]
        if values is None or max(abs(v) for v in values) < KERN_MIN_UNITS:
            continue
        deltas = [int(round(d)) for d in model.getDeltas(list(values))]
        kept.append((tuple(sorted(left)), tuple(sorted(right)), deltas[0], deltas[1:]))

    varying = [k for k in kept if any(k[3])]
    rows = add_variation_rows(base, model.supports[1:], [k[3] for k in varying])
    var_idx = {(k[0], k[1]): idx for k, idx in zip(varying, rows)}

    class_pairs = {}
    for left, right, default, _ in kept:
        value = {"XAdvance": default}
        if (left, right) in var_idx:
            value["XAdvDevice"] = var_builder.buildVarDevTable(var_idx[(left, right)])
        class_pairs[(left, right)] = (otl_builder.buildValue(value), None)
    log(f"  kerning partners grouped: {len(others)} families -> {len(right_groups)} classes "
        f"after a capital, {len(left_groups)} before one")

    gpos = base["GPOS"].table
    kern_features = [fr for fr in gpos.FeatureList.FeatureRecord if fr.FeatureTag == "kern"]
    first = gpos.LookupList.Lookup[kern_features[0].Feature.LookupListIndex[0]]
    subtable = otl_builder.buildPairPosClassesSubtable(class_pairs, base.getReverseGlyphMap())
    lookup = ot.Lookup()
    lookup.LookupType = 2
    lookup.LookupFlag = first.LookupFlag  # same mark handling as the original kerning
    lookup.SubTable = [subtable]
    lookup.SubTableCount = 1
    gpos.LookupList.Lookup.append(lookup)
    gpos.LookupList.LookupCount = len(gpos.LookupList.Lookup)
    new_index = gpos.LookupList.LookupCount - 1
    for fr in kern_features:
        fr.Feature.LookupListIndex.append(new_index)
        fr.Feature.LookupCount = len(fr.Feature.LookupListIndex)

    log(f"  kerning: {len(kept)} pairs re-fitted around the Cinzel capitals "
        f"({len(varying)} vary with weight); lookup {new_index} added to 'kern'")
    return len(kept)


ANCHOR_WGHT = (100, 400, 700, 900)  # anchors follow weight; the new letters ignore opsz
ANCHOR_BAND = 150  # font units: the slice of the letter an anchor is placed against


def band_extent(prof, y_lo: float, y_hi: float):
    """Ink x-range of a glyph between two heights, from its (left, right) profiles."""
    left, right = prof
    ys = [y for y in left if y_lo <= y <= y_hi]
    if not ys:
        return None
    return min(left[y] for y in ys), max(right[y] for y in ys)


def realign_anchors(base: TTFont, serif_src: str, changed: set) -> int:
    """Put the mark-to-base anchors of every re-drawn letter back on its ink.

    Precomposed accented capitals are repaired by realign_composites, but an
    accent typed as a separate character (A + U+0301, how some input methods and
    decomposed text work) is placed by these GPOS anchors -- which still sat
    where Roboto Serif's letters were: 24 of them more than 25 units off the
    Cinzel letter. Each anchor keeps its *relative* place on the slice of the
    letter it belongs to (the top of the letter for an accent above, the bottom
    for one below), measured per weight, so it lands where the designers put it
    on the old shape -- centred stays centred, over-the-stem stays over the stem.
    """
    def mark_bases(font):
        out = []
        for lookup in font["GPOS"].table.LookupList.Lookup:
            for st in lookup.SubTable:
                st = getattr(st, "ExtSubTable", st)
                if getattr(st, "LookupType", None) == 4:
                    for gname, rec in zip(st.BaseCoverage.glyphs, st.BaseArray.BaseRecord):
                        out.append((gname, rec))
        return out

    targets = [(k, gname, rec, i) for k, (gname, rec) in enumerate(mark_bases(base))
               if gname in changed for i, a in enumerate(rec.BaseAnchor) if a is not None]
    if not targets:
        return 0

    buf = io.BytesIO()
    base.save(buf)
    built_bytes = buf.getvalue()
    positions: dict = defaultdict(list)
    for w in ANCHOR_WGHT:
        loc = {"wght": w, "opsz": 20}
        built = instance(TTFont(io.BytesIO(built_bytes)), loc)
        serif = instance(serif_src, loc)
        orig_records = mark_bases(serif)
        gb, gs = built.getGlyphSet(), serif.getGlyphSet()
        prof_cache: dict = {}
        for k, gname, _, i in targets:
            anchor = orig_records[k][1].BaseAnchor[i]
            ax, ay = anchor.XCoordinate, anchor.YCoordinate
            if gname not in prof_cache:
                prof_cache[gname] = (profiles(gs, gname), profiles(gb, gname))
            p_old, p_new = prof_cache[gname]
            heights = sorted(p_old[0])
            if not heights:
                positions[(k, i)].append(None)
                continue
            mid = (heights[0] + heights[-1]) / 2
            lo, hi = ((heights[-1] - ANCHOR_BAND, heights[-1]) if ay >= mid
                      else (heights[0], heights[0] + ANCHOR_BAND))
            old, new = band_extent(p_old, lo, hi), band_extent(p_new, lo, hi)
            if not old or not new or old[1] - old[0] < 1:
                positions[(k, i)].append(None)
                continue
            t = (ax - old[0]) / (old[1] - old[0])
            positions[(k, i)].append(new[0] + t * (new[1] - new[0]))
        built.close()
        serif.close()

    locations = [{"wght": norm_wght(w)} for w in ANCHOR_WGHT]
    locations = [{a: v for a, v in loc.items() if v != 0} for loc in locations]
    model = VariationModel(locations, axisOrder=["wght", "opsz"])

    plans = []
    for k, gname, rec, i in targets:
        xs = positions[(k, i)]
        if any(x is None for x in xs):
            continue
        deltas = [int(round(d)) for d in model.getDeltas([round(x) for x in xs])]
        plans.append((rec, i, deltas[0], deltas[1:]))
    varying = [p for p in plans if any(p[3])]
    rows = add_variation_rows(base, model.supports[1:], [p[3] for p in varying])
    idx = {id(p): r for p, r in zip(varying, rows)}

    for p in plans:
        rec, i, x0, _ = p
        old = rec.BaseAnchor[i]
        new = ot.Anchor()
        new.Format = 3
        new.XCoordinate = x0
        new.YCoordinate = old.YCoordinate
        new.XDeviceTable = var_builder.buildVarDevTable(idx[id(p)]) if id(p) in idx else None
        new.YDeviceTable = getattr(old, "YDeviceTable", None) if old.Format == 3 else None
        rec.BaseAnchor[i] = new
    log(f"  anchors: {len(plans)} mark anchors re-placed on {len({t[1] for t in targets})} re-drawn letters "
        f"({len(varying)} vary with weight)")
    return len(plans)


def optimize_variation_store(font: TTFont) -> None:
    """Repack GDEF's variation store and renumber every reference into it.

    The kerning and anchor corrections append rows region-by-region; fontTools'
    optimizer (what varLib runs when it compiles a variable font) regroups rows
    by the regions they actually use and packs each column in the fewest bytes.
    Every VarIdx in GDEF and GPOS is remapped in the same pass, so nothing
    points at a moved row.
    """
    from fontTools.varLib import varStore  # noqa: F401  (installs the remap helpers)

    gdef = font["GDEF"].table
    before = len(font.getTableData("GDEF")) + len(font.getTableData("GPOS"))
    varidx_map = gdef.VarStore.optimize()
    gdef.remap_device_varidxes(varidx_map)
    font["GPOS"].table.remap_device_varidxes(varidx_map)
    after = len(font.getTableData("GDEF")) + len(font.getTableData("GPOS"))
    log(f"  variation store optimized: GDEF+GPOS {before:,} -> {after:,} bytes")


def default_to_stylistic_alternate(font: TTFont, feature_tag: str) -> list:
    """Make a stylistic set's alternates the default glyphs, and invert the set.

    Roboto Serif Italic ships its double-story g as `ss03` (g -> g.alt, with the
    accented siblings). To make that the default *everywhere* -- including apps
    that never apply OpenType features -- the alternates have to be what the
    character map returns. So:

      * every Unicode cmap entry that lands on a substituted glyph is
        redirected to its alternate, and
      * the set's substitution is inverted, so the feature now reaches the
        original single-story form.

    Nothing about any outline, advance or variation is touched: each glyph is
    exactly as its designers drew it, kerned by its own kerning classes, with
    accents placed by its own composites. Glyph names now read backwards
    (U+0067 -> "g.alt"); Adobe's glyph-name rules strip the suffix, so text
    extraction still resolves to "g". Composites that name `g` directly
    (Bulgarian de.bgr / de.locl) are left alone on purpose -- they want the
    single-story shape.

    The set must be a single-substitution lookup used by that feature alone;
    anything else would change meaning when inverted, so the build refuses.
    """
    gsub = font["GSUB"].table
    records = gsub.FeatureList.FeatureRecord
    lookup_ids = sorted(
        {li for fr in records if fr.FeatureTag == feature_tag for li in fr.Feature.LookupListIndex}
    )
    if len(lookup_ids) != 1:
        raise RuntimeError(f"{feature_tag}: expected exactly one lookup, found {lookup_ids}")
    lookup_id = lookup_ids[0]

    shared = sorted(
        {fr.FeatureTag for fr in records
         if fr.FeatureTag != feature_tag and lookup_id in fr.Feature.LookupListIndex}
    )
    if shared:
        raise RuntimeError(
            f"{feature_tag}: lookup {lookup_id} is also used by {shared}; "
            f"inverting it would change those features too"
        )

    subtables = [getattr(st, "ExtSubTable", st) for st in gsub.LookupList.Lookup[lookup_id].SubTable]
    if not subtables or any(not hasattr(st, "mapping") for st in subtables):
        raise RuntimeError(f"{feature_tag}: lookup {lookup_id} is not a single-glyph substitution")

    pairs = {}
    for st in subtables:
        pairs.update(st.mapping)
    if any(alt in pairs for alt in pairs.values()):
        raise RuntimeError(f"{feature_tag}: an alternate is itself substituted; refusing to guess")

    redirected = set()
    for table in font["cmap"].tables:
        if not table.isUnicode():
            continue
        for cp, name in list(table.cmap.items()):
            alt = pairs.get(name)
            if alt is not None:
                table.cmap[cp] = alt
                redirected.add(cp)
    if not redirected:
        raise RuntimeError(f"{feature_tag}: no Unicode cmap entry uses a substituted glyph")

    for st in subtables:
        st.mapping = {alt: orig for orig, alt in st.mapping.items()}

    cps = sorted(redirected)
    log(f"  {feature_tag}: {len(cps)} characters now default to their alternates "
        f"({', '.join(f'U+{cp:04X}' for cp in cps)}); {feature_tag} now selects the originals")
    return cps


def set_name(font: TTFont, nameID: int, value: str) -> None:
    font["name"].setName(value, nameID, 3, 1, 0x409)
    font["name"].setName(value, nameID, 1, 0, 0)


def retarget_metadata(font: TTFont, italic: bool) -> None:
    """Rewrite identity so the binary presents as Roboto Sairif."""
    style = "Italic" if italic else "Regular"
    full = f"{FAMILY} Italic" if italic else FAMILY
    ps = f"{PS_FAMILY}-{style}"

    copyright_ = (
        "Roboto Sairif is a composite face for the Roboto SAI brand, derived from "
        "Roboto Serif (Copyright 2020 The Roboto Serif Project Authors), "
        "Cinzel (Copyright 2020 The Cinzel Project Authors) and "
        "Roboto Slab (Copyright 2018 The Roboto Slab Project Authors)."
    )
    designers = (
        "Composite by Roboto SAI. Roboto Serif by Greg Gazdowicz (Commercial Type); "
        "Cinzel by Natanael Gama; Roboto Slab by Google."
    )
    license_ = (
        "Roboto Serif and Cinzel are licensed under the SIL Open Font License, "
        "Version 1.1 (https://scripts.sil.org/OFL). Roboto Slab is licensed under "
        "the Apache License, Version 2.0. This derivative font software is "
        "distributed under the SIL Open Font License, Version 1.1."
    )

    set_name(font, 0, copyright_)
    set_name(font, 1, FAMILY)
    set_name(font, 2, style)
    set_name(font, 3, f"{VERSION};RSAI;{ps}")
    set_name(font, 4, full)
    set_name(font, 5, f"Version {VERSION}")
    set_name(font, 6, ps)
    set_name(font, 8, "Roboto SAI")
    set_name(font, 9, designers)
    set_name(font, 13, license_)
    set_name(font, 14, "https://scripts.sil.org/OFL")
    set_name(font, 16, FAMILY)
    set_name(font, 17, style)
    set_name(font, 25, PS_FAMILY)

    # Roboto and Roboto Slab are Google trademarks; do not restate a trademark
    # claim we have no standing to make.
    for rec in list(font["name"].names):
        if rec.nameID in (7, 11, 12):
            font["name"].removeNames(rec.nameID, rec.platformID, rec.platEncID, rec.langID)

    head = font["head"]
    head.fontRevision = float(VERSION)
    head.macStyle = 0x02 if italic else 0x00
    head.created = head.modified = timestampSinceEpoch(BUILD_EPOCH)

    os2 = font["OS/2"]
    os2.usWeightClass = 400
    os2.usWidthClass = 5
    os2.achVendID = "RSAI"
    if italic:
        os2.fsSelection = (os2.fsSelection & ~0x40) | 0x01
    else:
        os2.fsSelection = (os2.fsSelection & ~0x01) | 0x40

    font["post"].italicAngle = ITALIC_ANGLE if italic else 0.0

    # Keep fvar's named instances readable as Roboto Sairif styles.
    if "fvar" in font:
        name_tbl = font["name"]
        for inst in font["fvar"].instances:
            w = int(round(inst.coordinates.get("wght", 400)))
            base = WEIGHT_NAMES.get(w, str(w))
            if italic:
                label = "Italic" if base == "Regular" else f"{base} Italic"
            else:
                label = base
            name_tbl.setName(label, inst.subfamilyNameID, 3, 1, 0x409)
            name_tbl.setName(label, inst.subfamilyNameID, 1, 0, 0)


# --------------------------------------------------------------------------
# Build
# --------------------------------------------------------------------------


def build(italic: bool, keep_all_axes: bool) -> str:
    style = "Italic" if italic else "Upright"
    log("")
    log(f"=== Building Roboto Sairif ({style}) ===")

    base_src = os.path.join(
        SOURCES,
        "RobotoSerif-Italic-Variable.ttf" if italic else "RobotoSerif-Variable.ttf",
    )
    # recalcTimestamp=False: otherwise fontTools stamps head.modified with the
    # current time at save, and no two builds are ever byte-identical.
    base = TTFont(base_src, recalcTimestamp=False)
    base_upm = base["head"].unitsPerEm
    base_cap = cap_height(base)
    log(f"  base: {os.path.basename(base_src)}  upm={base_upm}  capHeight={base_cap:g}")

    if not keep_all_axes:
        # wdth and GRAD are pinned at their defaults by every brand recipe in
        # colors_and_type.css, and dropping them roughly halves the binary.
        log("  pinning wdth=100, GRAD=0 (keeping wght + opsz)")
        instantiateVariableFont(
            base, {"wdth": 100, "GRAD": 0}, inplace=True, updateFontNames=False, optimize=True
        )
    axes = {a.axisTag: (a.minValue, a.defaultValue, a.maxValue) for a in base["fvar"].axes}
    log(f"  output axes: {axes}")

    shear = 0.0
    if italic:
        import math

        shear = math.tan(math.radians(-ITALIC_ANGLE))

    # Ink centre and advance of *every* glyph before the transplant. Composites
    # nest (Cyrillic Yo -> Cyrillic Ye -> Latin E), so the repair pass needs a
    # baseline for intermediate glyphs too, not just the ones being replaced.
    orig_centres = {n: ink_centre(base["glyf"], n) for n in base.getGlyphOrder()}
    orig_advances = {n: base["hmtx"][n][0] for n in base.getGlyphOrder()}

    # --- Cinzel capitals -------------------------------------------------
    cinzel_src = os.path.join(SOURCES, "Cinzel-Variable.ttf")
    cinzel_scale = donor_scale(base_cap, cinzel_src)
    serif_src = base_src
    matched = cinzel_weights_matching_serif(serif_src, cinzel_src, cinzel_scale,
                                            ITALIC_ANGLE if italic else 0.0)
    log("  Cinzel weights whose stems match Roboto Serif's: "
        + ", ".join(f"{w}->{c:g}" for w, c in matched.items()))
    log("  instantiating Cinzel ladder ...")
    cinzel = {w: cinzel_at(cinzel_src, c) for w, c in matched.items()}
    cinzel_cmap = cinzel[int(WGHT_DEF)].getBestCmap()
    base_cmap = base.getBestCmap()
    taken = transplant(base, cinzel, CAP_STEPS, CAPS, cinzel_scale, shear, "Cinzel A-Z")
    cinzel_names = {base_cmap[cp]: cp for cp in CAPS if base_cmap.get(cp) in taken}

    # Every other capital Roboto Serif draws itself and Cinzel also draws
    # (Ł Ø Æ Œ Þ Đ Ŋ Ħ, the caron capitals, Δ Ω...). Left alone they stayed
    # Roboto Serif and read a grade heavier than the Cinzel letters beside them.
    extended = [cp for cp, name in drawn_capitals(base).items()
                if cp not in CAPS and name not in taken
                and DONOR_ALIASES.get(cp, cp) in cinzel_cmap]
    more = transplant(base, cinzel, CAP_STEPS, extended, cinzel_scale, shear,
                      "Cinzel extended capitals", aliases=DONOR_ALIASES)
    cinzel_names.update({base_cmap[cp]: DONOR_ALIASES.get(cp, cp)
                         for cp in extended if base_cmap.get(cp) in more})
    taken |= more
    for f in cinzel.values():
        f.close()

    # Capitals Cinzel does not draw keep Roboto Serif's own outlines and weight:
    # with the Cinzel capitals matched to Roboto Serif's stems, they already sit
    # together (see MATCH_OPSZ). Only the Cinzel letters were re-drawn.
    redrawn = taken

    # --- Roboto Slab numerals -------------------------------------------
    slab_src = os.path.join(SOURCES, "RobotoSlab-Variable.ttf")
    slab_scale = donor_scale(base_cap, slab_src)
    log("  instantiating Roboto Slab ladder ...")
    slab = instantiate_ladder(slab_src, SLAB_STEPS)
    transplant(base, slab, SLAB_STEPS, DIGITS, slab_scale, shear, "Roboto Slab 0-9")
    for f in slab.values():
        f.close()

    realign_composites(base, orig_centres, orig_advances)

    # Advance widths must now come from gvar phantom points for every glyph;
    # Roboto Serif's HVAR would otherwise pin stale advances on the new outlines.
    if "HVAR" in base:
        del base["HVAR"]
        log("  dropped HVAR (advances vary from gvar phantom points)")

    # Before the kerning correction, which measures the glyphs the character map
    # returns: done after it, the correction was fitted to the single-story g that
    # text never shows, and the double-story g that it does show kept Roboto
    # Serif's kerning against Cinzel -- Q's tail ran into it ("Qg", "Ag", "Rg").
    if italic:
        default_to_stylistic_alternate(base, ITALIC_DEFAULT_ALTERNATE_SET)

    correct_kerning(base, serif_src, cinzel_src, cinzel_scale, cinzel_names, matched)
    realign_anchors(base, serif_src, redrawn)
    optimize_variation_store(base)

    retarget_metadata(base, italic)
    base["maxp"].recalc(base)

    os.makedirs(OUT_DIR, exist_ok=True)
    stem = f"{PS_FAMILY}-Italic-Variable" if italic else f"{PS_FAMILY}-Variable"
    ttf = os.path.join(OUT_DIR, stem + ".ttf")
    base.save(ttf)
    log(f"  wrote {os.path.relpath(ttf, ROOT)}  ({os.path.getsize(ttf):,} bytes)")

    woff2 = os.path.join(OUT_DIR, stem + ".woff2")
    f = TTFont(ttf, recalcTimestamp=False)
    f.flavor = "woff2"
    f.save(woff2)
    f.close()
    log(f"  wrote {os.path.relpath(woff2, ROOT)}  ({os.path.getsize(woff2):,} bytes)")

    base.close()
    return ttf


def main() -> int:
    ap = argparse.ArgumentParser(description="Build the Roboto Sairif variable fonts.")
    ap.add_argument(
        "--keep-all-axes",
        action="store_true",
        help="keep Roboto Serif's wdth and GRAD axes as well (much larger files)",
    )
    ap.add_argument("--upright-only", action="store_true")
    ap.add_argument("--italic-only", action="store_true")
    args = ap.parse_args()

    missing = [
        n
        for n in (
            "RobotoSerif-Variable.ttf",
            "RobotoSerif-Italic-Variable.ttf",
            "Cinzel-Variable.ttf",
            "RobotoSlab-Variable.ttf",
        )
        if not os.path.exists(os.path.join(SOURCES, n))
    ]
    if missing:
        log(f"ERROR: missing source fonts in {SOURCES}: {', '.join(missing)}")
        return 1

    if not args.italic_only:
        build(italic=False, keep_all_axes=args.keep_all_axes)
    if not args.upright_only:
        build(italic=True, keep_all_axes=args.keep_all_axes)

    log("")
    log("Done.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
