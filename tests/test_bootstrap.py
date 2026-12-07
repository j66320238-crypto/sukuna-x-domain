import os
import tempfile

import userbot


def test_instance_lock_is_cross_platform(monkeypatch, tmp_path):
    monkeypatch.setattr(userbot, "DATA_DIR", str(tmp_path))
    lock = userbot._acquire_instance_lock()
    assert lock is not None
    try:
        assert os.path.exists(tmp_path / "sukuna.lock")
        assert userbot._acquire_instance_lock() is None
    finally:
        lock.close()
