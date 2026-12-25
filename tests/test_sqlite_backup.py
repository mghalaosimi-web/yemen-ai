import sqlite3

import pytest

from scripts.sqlite_backup import backup_database, restore_database, verify_backup


def _make_database(path):
    with sqlite3.connect(path) as connection:
        connection.execute("CREATE TABLE records (id INTEGER PRIMARY KEY, value TEXT NOT NULL)")
        connection.execute("INSERT INTO records(value) VALUES ('yemen-ai')")


def test_backup_is_integrity_checked_and_verifiable(tmp_path):
    source = tmp_path / "source.sqlite3"
    output = tmp_path / "backups" / "snapshot.sqlite3"
    _make_database(source)

    created, digest = backup_database(source, output)

    assert created == output.resolve()
    assert len(digest) == 64
    assert verify_backup(output) == digest
    with sqlite3.connect(output) as connection:
        assert connection.execute("SELECT value FROM records").fetchone()[0] == "yemen-ai"


def test_backup_rejects_source_as_destination(tmp_path):
    source = tmp_path / "source.sqlite3"
    _make_database(source)
    with pytest.raises(ValueError):
        backup_database(source, source)


def test_backup_verification_detects_tampering(tmp_path):
    source = tmp_path / "source.sqlite3"
    output = tmp_path / "snapshot.sqlite3"
    _make_database(source)
    backup_database(source, output)
    with output.open("ab") as stream:
        stream.write(b"tampered")
    with pytest.raises(ValueError, match="checksum mismatch"):
        verify_backup(output)


def test_backup_rejects_missing_source(tmp_path):
    with pytest.raises(FileNotFoundError):
        backup_database(tmp_path / "missing.sqlite3", tmp_path / "backup.sqlite3")

def test_restore_creates_verified_database_and_refuses_overwrite_by_default(tmp_path):
    source = tmp_path / "source.sqlite3"
    backup = tmp_path / "backup.sqlite3"
    target = tmp_path / "restored.sqlite3"
    _make_database(source)
    backup_database(source, backup)

    restored, digest = restore_database(backup, target)
    assert restored == target.resolve()
    assert verify_backup(target) == digest
    with sqlite3.connect(target) as connection:
        assert connection.execute("SELECT value FROM records").fetchone()[0] == "yemen-ai"

    with pytest.raises(FileExistsError):
        restore_database(backup, target)


def test_restore_requires_explicit_overwrite(tmp_path):
    source = tmp_path / "source.sqlite3"
    backup = tmp_path / "backup.sqlite3"
    target = tmp_path / "existing.sqlite3"
    _make_database(source)
    _make_database(target)
    backup_database(source, backup)

    restore_database(backup, target, overwrite=True)
    with sqlite3.connect(target) as connection:
        assert connection.execute("SELECT value FROM records").fetchone()[0] == "yemen-ai"
