#!/bin/sh
# Tests des API natives dans l'image cible sans demarrage du site.
set -eu
cd "$(dirname "$0")/.."
: "${RESTORE_TEST_IMAGE:=docker.io/senaite/senaite@sha256:74be8f37736980d1615aed616a20562fa5326044173ea6675a28146450181ff3}"
docker run --rm -i --network none --read-only --tmpfs /tmp --tmpfs /data \
    -e PYTHONDONTWRITEBYTECODE=1 -e PYTHONPATH=/audit \
    -v "$PWD/addons/senaite.trimeta.samplefields:/audit:ro" \
    --entrypoint /home/senaite/senaitelims/bin/zopepy "$RESTORE_TEST_IMAGE" /dev/stdin <<'PY'
import sys
import unittest
import senaite

senaite.__path__.append("/audit/senaite")
prefix = "senaite.trimeta.samplefields.tests."
modules = ["test_repetitions", "test_suggestion_access", "test_dashboard_view_sorting",
           "test_coa_precision_pure", "test_coa_result_precision", "test_coa_pagination_native", "test_worksheet_precision_wiring"]
suite = unittest.defaultTestLoader.loadTestsFromNames([prefix + name for name in modules])
sys.exit(not unittest.TextTestRunner().run(suite).wasSuccessful())
PY
