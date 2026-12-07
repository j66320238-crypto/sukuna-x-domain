from plugins import maintenance


def test_plugin_audit_reports_unregistered_files(tmp_path):
    (tmp_path / "ready.py").write_text("", encoding="utf-8")
    (tmp_path / "failed.py").write_text("", encoding="utf-8")
    (tmp_path / "__init__.py").write_text("", encoding="utf-8")
    (tmp_path / "_private.py").write_text("", encoding="utf-8")

    disk, missing = maintenance._plugin_audit(str(tmp_path), loaded={"ready"})

    assert disk == ["failed", "ready"]
    assert missing == ["failed"]


def test_data_usage_is_bounded_and_reports_aggregate_only(tmp_path, monkeypatch):
    monkeypatch.setattr(maintenance, "DATA_DIR", str(tmp_path))
    (tmp_path / "a.bin").write_bytes(b"123")
    (tmp_path / "b.bin").write_bytes(b"4567")
    (tmp_path / "c.bin").write_bytes(b"89")

    count, size, truncated = maintenance._data_usage(limit=2)

    assert count == 2
    assert size == 7
    assert truncated is True
    assert maintenance._format_bytes(size) == "7 B"
