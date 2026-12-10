# -*- coding: utf-8 -*-

import base64
import httplib
import json

from decimal import Decimal

with open("/tmp/d16-http-fixture.json") as f:
    fixture = json.load(f)

credentials = base64.b64encode(
    fixture["username"] + ":" + fixture["password"]
)

path = (
    fixture["sample_a"]
    + "/@@"
    + fixture["table_name"]
    + "/set_fields"
)

uid_a = fixture["uid_a"]
uid_b = fixture["uid_b"]

expected = "12.5"

if str(fixture["result_a"]) == expected:
    expected = "13.5"


def require(condition, message):

    if not condition:
        raise RuntimeError(message)


def execute(method, queue, token=None, authenticated=True):

    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json",
        "X-Requested-With": "XMLHttpRequest",
        "Referer": (
            "http://127.0.0.1:8080"
            + fixture["sample_a"]
        ),
    }

    if authenticated:
        headers["Authorization"] = "Basic " + credentials

    if token is not None:
        headers["X-CSRF-TOKEN"] = token

    body = json.dumps({"save_queue": queue})

    connection = httplib.HTTPConnection(
        "127.0.0.1",
        8080,
        timeout=60,
    )

    try:

        connection.request(
            method,
            path,
            body=body,
            headers=headers,
        )

        response = connection.getresponse()

        status = response.status
        content = response.read()

        print("HTTP status: {}".format(status))

        return status, content

    finally:
        connection.close()


def deny(label, method, queue, token=None, authenticated=True):

    status, body = execute(
        method,
        queue,
        token,
        authenticated,
    )

    require(
        status in (401, 403),
        "Unexpected security response: {}".format(status),
    )

    print("[PASS] " + label)


def save():

    status, body = execute(
        "POST",
        {uid_a: {"Result": expected}},
        fixture["csrf"],
    )

    require(status == 200, "Scientific save failed")

    payload = json.loads(body)

    require(
        uid_a in payload.get("uids", []),
        "Updated analysis missing from response",
    )

    rows = [
        row for row in payload.get("folderitems", [])
        if row.get("uid") == uid_a
    ]

    require(len(rows) == 1, "Unexpected response rows")

    require(
        Decimal(str(rows[0]["Result"])) == Decimal(expected),
        "Incorrect result in HTTP response",
    )

    return payload


print("Endpoint: {}".format(path))

print("===== A: HTTP METHOD CONTROL =====")

deny(
    "GET mutation refused",
    "GET",
    {uid_a: {"Result": "91"}},
    fixture["csrf"],
)

print("===== B: CSRF CONTROL =====")

deny(
    "Missing CSRF token refused",
    "POST",
    {uid_a: {"Result": "92"}},
)

deny(
    "Invalid CSRF token refused",
    "POST",
    {uid_a: {"Result": "93"}},
    "invalid-token",
)

print("===== C: ANONYMOUS CONTROL =====")

deny(
    "Anonymous mutation refused",
    "POST",
    {uid_a: {"Result": "94"}},
    authenticated=False,
)

print("===== D: SAMPLE ISOLATION =====")

deny(
    "Foreign sample mutation refused",
    "POST",
    {uid_b: {"Result": "95"}},
    fixture["csrf"],
)

print("===== E: AUTHORIZED HTTP AUTOSAVE =====")

save()

print("[PASS] Analyst HTTP autosave succeeded")
print("[PASS] Scientific JSON response verified")

print("===== F: IDENTICAL HTTP AUTOSAVE =====")

save()

print("[PASS] Repeated HTTP autosave accepted")
print("Expected persistent result: {}".format(expected))
print("Expected revision: {}".format(
    fixture["revision_a"] + 1
))
print("[PASS] HTTP request qualification completed")
