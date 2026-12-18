# -*- coding: utf-8 -*-
"""Bounded Code 128-B for native sample IDs; no network, JS or filesystem."""
import base64
from senaite.trimeta.samplefields.compat import to_text

# ISO/IEC 15417 symbol widths (alternating black and white modules).
# Values 0..106, including start and stop; not an application vocabulary.
PATTERNS = (
    "212222 222122 222221 121223 121322 131222 122213 122312 132212 221213 "
    "221312 231212 112232 122132 122231 113222 123122 123221 223211 221132 "
    "221231 213212 223112 312131 311222 321122 321221 312212 322112 322211 "
    "212123 212321 232121 111323 131123 131321 112313 132113 132311 211313 "
    "231113 231311 112133 112331 132131 113123 113321 133121 313121 211331 "
    "231131 213113 213311 213131 311123 311321 331121 312113 312311 332111 "
    "314111 221411 431111 111224 111422 121124 121421 141122 141221 112214 "
    "112412 122114 122411 142112 142211 241211 221114 413111 241112 134111 "
    "111242 121142 121241 114212 124112 124211 411212 421112 421211 212141 "
    "214121 412121 111143 111341 131141 114113 114311 411113 411311 113141 "
    "114131 311141 411131 211412 211214 211232 2331112"
).split()
MAX_LENGTH = 24
QUIET = 10


def symbols(value):
    """Only printable ASCII identifiers that fit the report's physical width."""
    value = to_text(value)
    if not 1 <= len(value) <= MAX_LENGTH or any(not 32 <= ord(ch) <= 126 for ch in value):
        return ()
    codes = [ord(ch) - 32 for ch in value]
    checksum = (104 + sum(index * code for index, code in enumerate(codes, 1))) % 103
    return (104,) + tuple(codes) + (checksum, 106)


def barcode_uri(value):
    """Vector image with explicit white quiet zones and 0.25 mm modules."""
    codes = symbols(value)
    if not codes:
        return ""
    x = QUIET
    bars = []
    for code in codes:
        for index, size in enumerate(PATTERNS[code]):
            width = int(size)
            if index % 2 == 0:
                bars.append('<rect x="%d" y="0" width="%d" height="40"/>' % (x, width))
            x += width
    width = x + QUIET
    # The only interpolated data is computed integer geometry, never raw input.
    svg = ('<svg xmlns="http://www.w3.org/2000/svg" width="%.2fmm" height="10mm" '
           'viewBox="0 0 %d 40"><rect width="%d" height="40" fill="white"/>'
           '<g fill="black">%s</g></svg>') % (width * 0.25, width, width, "".join(bars))
    return "data:image/svg+xml;base64," + base64.b64encode(svg.encode("ascii")).decode("ascii")
