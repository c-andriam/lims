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
    + "/do_action_for"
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

    body = json.dumps({
        "uids": queue,
        "transition": "submit",
        "chained_uids": queue,
    })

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



def deny(label, method, uids, token=None, authenticated=True):

    status, body = execute(
        method, uids, token, authenticated
    )

    require(
        status in (401, 403),
        "Unexpected response: {}".format(status),
    )

    print("[PASS] " + label)


print("===== REAL HTTP SUBMISSION SECURITY =====")

deny(
    "GET submission refused",
    "GET",
    [uid_a],
    fixture["csrf"],
)

deny(
    "Missing CSRF token refused",
    "POST",
    [uid_a],
)

deny(
    "Invalid CSRF token refused",
    "POST",
    [uid_a],
    "invalid-token",
)

deny(
    "Anonymous submission refused",
    "POST",
    [uid_a],
    authenticated=False,
)

deny(
    "Foreign analysis batch refused",
    "POST",
    [uid_a, uid_b],
    fixture["csrf"],
)

print("===== AUTHORIZED HTTP SUBMISSION =====")

status, body = execute(
    "POST",
    [uid_a],
    fixture["csrf"],
)

require(status == 200, "HTTP submission failed")

payload = json.loads(body)

require(
    not payload.get("errors"),
    "Unexpected scientific transition errors",
)

require(
    uid_a in payload.get("uids", []),
    "Submitted analysis missing",
)

print("[PASS] Authorized Analyst HTTP submission")
print("[PASS] Native JSON response verified")
