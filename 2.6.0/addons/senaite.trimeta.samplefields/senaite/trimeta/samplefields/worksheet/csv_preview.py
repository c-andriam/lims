# -*- coding: utf-8 -*-
"""Read-only comparison against a trusted worksheet projection, no ZODB I/O."""
import csv
import io
import re
import sys

from senaite.trimeta.samplefields.compat import to_text

MAX_BYTES = 4 * 1024 * 1024
PY2 = sys.version_info[0] == 2
DECIMAL = re.compile(r"^[+-]?[0-9]+(?:[.,][0-9]+)?\Z")


class PreviewError(ValueError):
    """Return a reason and line without echoing laboratory values."""

    def __init__(self, reason, line=0):
        self.reason = reason
        self.line = line
        ValueError.__init__(self, "%s (line %d)" % (reason, line))


def _rows(data, delimiter):
    if isinstance(data, bytes) and len(data) > MAX_BYTES:
        raise PreviewError("too_large")
    if not isinstance(data, bytes) or b"\x00" in data:
        raise PreviewError("invalid_bytes")
    try:
        text = data.decode("utf-8-sig")
    except UnicodeError:
        raise PreviewError("invalid_utf8")
    # The Python 2 csv module requires bytes, Python 3 requires text.
    stream = (io.BytesIO(text.encode("utf-8")) if PY2 else
              io.StringIO(text, newline=""))
    reader = csv.reader(stream, delimiter=str(delimiter), strict=True)
    try:
        for row in reader:
            yield reader.line_num, tuple(to_text(value) for value in row)
    except csv.Error:
        raise PreviewError("invalid_csv", reader.line_num)


def preview_numeric_results(data, columns, expected_rows, key_column,
                            result_column, delimiter, decimal_mark):
    """Compare a complete synthetic batch. Never guess a column or locale.

    columns and expected_rows must come from trusted server-side context.
    Only one numeric cell per uniquely identified analysis can differ.
    Return an immutable proposed batch in trusted order, or raise.
    """
    if delimiter not in (",", ";") or decimal_mark not in (".", ",", "both"):
        raise PreviewError("invalid_dialect")
    headers = tuple(to_text(name) for name in columns)
    if (not headers or any(not name.strip() for name in headers)
            or len(set(headers)) != len(headers)
            or key_column not in headers or result_column not in headers
            or key_column == result_column):
        raise PreviewError("invalid_schema")
    key = headers.index(key_column)
    result = headers.index(result_column)
    expected = {}
    order = []
    for source in expected_rows:
        row = tuple(to_text(value) for value in source)
        if (len(row) != len(headers) or not row[key].strip()
                or row[key] != row[key].strip() or row[key] in expected):
            raise PreviewError("invalid_scope")
        expected[row[key]] = row
        order.append(row[key])
    if not order:
        raise PreviewError("invalid_scope")
    rows = _rows(data, delimiter)
    if next(rows, (0, ()))[1] != headers:
        raise PreviewError("header_mismatch", 1)
    proposed = {}
    seen = set()
    for line, row in rows:
        if len(row) != len(headers):
            raise PreviewError("column_count", line)
        uid = row[key]
        if uid not in expected or uid in seen:
            raise PreviewError("unexpected_or_duplicate_key", line)
        if any(row[i] != value for i, value in enumerate(expected[uid])
               if i != result):
            raise PreviewError("changed_context", line)
        seen.add(uid)
        value = row[result]
        if not value:
            continue
        other_mark = "," if decimal_mark == "." else "."
        if (not DECIMAL.match(value) or
                (decimal_mark != "both" and other_mark in value)):
            raise PreviewError("invalid_measurement", line)
        proposed[uid] = value.replace(",", ".")
    if len(seen) != len(expected):
        raise PreviewError("missing_rows")
    return tuple((uid, proposed[uid]) for uid in order if uid in proposed)
