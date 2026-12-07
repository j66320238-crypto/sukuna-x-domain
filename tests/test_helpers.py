import urllib.error
import urllib.request

import pytest

from core.helpers import _open_url


def test_tls_certificate_errors_fail_closed(monkeypatch):
    calls = []

    def fail_verification(request, timeout):
        calls.append((request, timeout))
        raise urllib.error.URLError("CERTIFICATE_VERIFY_FAILED")

    monkeypatch.setattr(urllib.request, "urlopen", fail_verification)
    with pytest.raises(urllib.error.URLError):
        _open_url("https://example.invalid", timeout=1)

    assert len(calls) == 1
