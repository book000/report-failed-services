import datetime
import logging
import os
import time

import pytest

import src


DAY = 86400


@pytest.fixture
def logs_dir(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    directory = tmp_path / "logs"
    directory.mkdir()
    return directory


@pytest.fixture
def init_logger():
    created = []

    def make(name):
        logger = src.init_logger(name)
        created.append(logger)
        return logger

    yield make
    for logger in created:
        for handler in list(logger.handlers):
            handler.close()
            logger.removeHandler(handler)


def make_log(directory, name, age_days):
    path = directory / name
    path.write_text("old")
    mtime = time.time() - age_days * DAY
    os.utime(path, (mtime, mtime))
    return path


def test_prunes_only_matching_files_older_than_retention(logs_dir, init_logger):
    expired = make_log(logs_dir, "2020-01-01.log", 31)
    recent = make_log(logs_dir, "2020-01-02.log", 29)
    unrelated = make_log(logs_dir, "keep.txt", 400)

    init_logger("RetentionPrune")

    assert not expired.exists()
    assert recent.exists()
    assert unrelated.exists()


def test_prune_failure_does_not_break_logger_setup(logs_dir, init_logger, monkeypatch):
    expired = make_log(logs_dir, "2020-01-01.log", 31)

    def unlink(path, *args, **kwargs):
        raise PermissionError("denied")

    monkeypatch.setattr(os, "unlink", unlink)

    logger = init_logger("RetentionPruneFailure")

    assert expired.exists()
    assert any(type(handler) is logging.FileHandler for handler in logger.handlers)
    assert any(type(handler) is logging.StreamHandler for handler in logger.handlers)


def test_writes_to_todays_log_file(logs_dir, init_logger):
    logger = init_logger("RetentionWrite")

    logger.warning("retention write check")
    for handler in logger.handlers:
        handler.flush()

    today = datetime.datetime.now().date().strftime("%Y-%m-%d")
    assert "retention write check" in (logs_dir / (today + ".log")).read_text(encoding="utf-8")
