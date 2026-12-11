"""Bộ cảm xúc của Zalo (nguồn zca-js 2.3.0, addReaction): TÊN -> (ký hiệu, rType), nguồn (source) luôn 6."""

CAM_XUC = {
    "HAHA": (":>", 0),
    "LIKE": ("/-strong", 3),
    "HEART": ("/-heart", 5),
    "WOW": (":o", 32),
    "CRY": (":-((", 2),
    "ANGRY": (":-h", 20),
    "KISS": (":-*", 8),
    "TEARS_OF_JOY": (":')", 7),
    "SHIT": ("/-shit", 66),
    "ROSE": ("/-rose", 120),
    "BROKEN_HEART": ("/-break", 65),
    "DISLIKE": ("/-weak", 4),
    "LOVE": (";xx", 29),
    "CONFUSED": (";-/", 51),
    "WINK": (";-)", 45),
    "FADE": ("/-fade", 121),
    "SUN": ("/-li", 67),
    "BIRTHDAY": ("/-bd", 126),
    "BOMB": ("/-bome", 127),
    "OK": ("/-ok", 68),
    "PEACE": ("/-v", 69),
    "THANKS": ("/-thanks", 70),
    "PUNCH": ("/-punch", 71),
    "SHARE": ("/-share", 72),
    "PRAY": ("_()_", 73),
    "NO": ("/-no", 131),
    "BAD": ("/-bad", 132),
    "LOVE_YOU": ("/-loveu", 133),
    "SAD": ("--b", 1),
    "VERY_SAD": (":((", 16),
    "COOL": ("x-)", 21),
    "NERD": ("8-)", 22),
    "BIG_SMILE": (";-d", 23),
    "SUNGLASSES": ("b-)", 26),
    "NEUTRAL": (":--|", 30),
    "SAD_FACE": ("p-(", 35),
    "BYE": (":-bye", 36),
    "SLEEPY": ("|-)", 38),
    "WIPE": (":wipe", 39),
    "DIG": (":-dig", 42),
    "ANGUISH": ("&-(", 44),
    "HANDCLAP": (":handclap", 46),
    "ANGRY_FACE": (">-|", 47),
    "F_CHAIR": (":-f", 48),
    "L_CHAIR": (":-l", 49),
    "R_CHAIR": (":-r", 50),
    "SILENT": (";-x", 52),
    "SURPRISE": (":-o", 53),
    "EMBARRASSED": (";-s", 54),
    "AFRAID": (";-a", 60),
    "SAD2": (":-<", 61),
    "BIG_LAUGH": (":))", 62),
    "RICH": ("$-)", 63),
    "BEER": ("/-beer", 99),
}
THEO_KY_HIEU = {s: (s, v) for s, v in CAM_XUC.values()}


def tim(icon):
    """Tên (HEART) hoặc ký hiệu (/-heart) -> (ký hiệu, rType); không biết thì ValueError."""
    k = str(icon or "HEART").strip()
    r = CAM_XUC.get(k.upper()) or THEO_KY_HIEU.get(k)
    if r is None:
        raise ValueError("icon_la")
    return r
