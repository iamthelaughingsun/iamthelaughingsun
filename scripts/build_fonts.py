#!/usr/bin/env python3
"""Pin variable fonts to the weights the widgets use and subset them to latin+cyrillic."""
import sys
from pathlib import Path

from fontTools import subset
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

FONT_DIR = Path(__file__).resolve().parent.parent / "assets" / "fonts"

UNICODES = list(range(0x20, 0x7F)) + list(range(0xA0, 0x100)) + list(range(0x400, 0x500)) + [
    0x2010, 0x2011, 0x2012, 0x2013, 0x2014, 0x2018, 0x2019, 0x201A, 0x201C, 0x201D, 0x2022,
    0x2026, 0x2030, 0x2032, 0x2116, 0x2190, 0x2191, 0x2192, 0x2193, 0x2197, 0x2212, 0x2605, 0x00D7,
]

TARGETS = {
    "Raleway": {"weights": [700, 800], "axes": {"wght": None}, "features": ["lnum"]},
    "Inter": {"weights": [400, 500, 600], "axes": {"opsz": 16, "wght": None}, "features": ["tnum"]},
}


def feature_map(font: TTFont, tags: list[str]) -> dict[str, str]:
    """Collect GSUB single-substitution maps for the given features."""
    gsub = font["GSUB"].table
    lookups: set[int] = set()
    for fr in gsub.FeatureList.FeatureRecord:
        if fr.FeatureTag in tags:
            lookups.update(fr.Feature.LookupListIndex)
    mapping: dict[str, str] = {}
    for idx in sorted(lookups):
        for st in gsub.LookupList.Lookup[idx].SubTable:
            if hasattr(st, "mapping"):
                mapping.update(st.mapping)
    return mapping


def bake_features(font: TTFont, tags: list[str]) -> None:
    """Make lining/tabular figures the default by pointing cmap at the feature glyphs."""
    mapping = feature_map(font, tags)
    for table in font["cmap"].tables:
        if not table.isUnicode():
            continue
        for cp, name in list(table.cmap.items()):
            if name in mapping:
                table.cmap[cp] = mapping[name]


def build(src_name: str, out_name: str, axes: dict, features: list[str]) -> None:
    font = TTFont(FONT_DIR / src_name)
    font = instantiateVariableFont(font, axes, inplace=True)
    opts = subset.Options()
    opts.layout_features = ["*"]
    opts.name_IDs = ["*"]
    opts.notdef_outline = True
    opts.recalc_bounds = True
    sub = subset.Subsetter(options=opts)
    sub.populate(unicodes=UNICODES)
    sub.subset(font)
    bake_features(font, features)
    tmp = FONT_DIR / out_name
    font.save(tmp)
    print(f"{out_name}: {tmp.stat().st_size // 1024} KiB")


def main() -> None:
    for family, spec in TARGETS.items():
        for w in spec["weights"]:
            axes = {k: (w if v is None else v) for k, v in spec["axes"].items()}
            build(f"{family}.ttf", f"{family}-{w}.ttf", axes, spec["features"])
    for name in ("Raleway.ttf", "Inter.ttf"):
        p = FONT_DIR / name
        if p.exists() and "--keep-variable" not in sys.argv:
            p.unlink()


if __name__ == "__main__":
    main()
