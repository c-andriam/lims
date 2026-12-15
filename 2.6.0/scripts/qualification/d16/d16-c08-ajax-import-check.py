import transaction

from senaite.trimeta.samplefields.security.ajax import (
    INTERIM_TOKEN,
    DeferredAnalysisDataManager,
    apply_ajax_save_queue,
    validate_interim_value,
)

try:

    assert INTERIM_TOKEN.findall(
        "([R1] + [R2]) / 2.0"
    ) == ["R1", "R2"]

    assert INTERIM_TOKEN.findall("[123]") == []

    assert INTERIM_TOKEN.findall("R1") == []

    assert validate_interim_value("12.34") == "12.34"

    assert validate_interim_value("0") == "0"

    assert validate_interim_value("") == ""

    for invalid in (
        "NaN",
        "Infinity",
        "-Infinity",
        "abc",
        "0/0",
    ):

        try:

            validate_interim_value(invalid)

        except ValueError:

            pass

        else:

            raise RuntimeError(
                "Invalid interim accepted: {}".format(invalid)
            )

    print("[PASS] Scientific AJAX module imported")
    print("[PASS] Python 2.7 interim regex executed")
    print("[PASS] Scientific interim validation executed")

finally:

    transaction.abort()
