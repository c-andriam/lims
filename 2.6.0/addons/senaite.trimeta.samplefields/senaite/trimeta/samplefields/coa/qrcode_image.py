# -*- coding: utf-8 -*-
"""Server-side QR image for the native sample URL, never a public access token."""
import base64
try:
    from urllib.parse import urlsplit
except ImportError:
    from urlparse import urlsplit

from senaite.trimeta.samplefields.compat import to_text


def qr_uri(value):
    value = to_text(value)
    payload = value.encode("utf-8")
    if not payload or len(payload) > 256 or any(
            ch.isspace() or ord(ch) < 32 or ord(ch) == 127 for ch in value):
        return ""
    try:
        parts = urlsplit(value)
        if (parts.scheme not in ("http", "https") or not parts.hostname
                or parts.username is not None or parts.password is not None
                or parts.query or parts.fragment):
            return ""
    except ValueError:
        return ""
    # Pinned Python 2.7-compatible dependency. No remote service or URL fetch.
    import qrcode
    from qrcode.constants import ERROR_CORRECT_M
    qr = qrcode.QRCode(error_correction=ERROR_CORRECT_M, box_size=1, border=4)
    qr.add_data(payload)
    qr.make(fit=True)
    matrix = qr.get_matrix()
    size = len(matrix)
    # Matrix includes the four-module quiet zone. Integer-only geometry.
    path = []
    for y, row in enumerate(matrix):
        for x, dark in enumerate(row):
            if dark:
                path.append("M%d %dh1v1h-1z" % (x, y))
    svg = ('<svg xmlns="http://www.w3.org/2000/svg" width="25mm" height="25mm" '
           'viewBox="0 0 %d %d"><rect width="%d" height="%d" fill="white"/>'
           '<path fill="black" d="%s"/></svg>') % (
               size, size, size, size, "".join(path))
    return "data:image/svg+xml;base64," + base64.b64encode(svg.encode("ascii")).decode("ascii")
