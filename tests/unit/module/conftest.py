#
# Copyright (C) 2026 Nethesis S.r.l.
# SPDX-License-Identifier: GPL-3.0-or-later
#

import os
import pathlib
import runpy
import socket
import subprocess
import sys
import urllib.request

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / "tests/unit/stubs")]

import agent  # noqa: E402,F401


def not_faked(*args, **kwargs):
    pytest.fail(f"command not faked by this test: {args} {kwargs}")


@pytest.fixture(autouse=True)
def guards(monkeypatch):
    """No real command, outside request or socket call, in any test."""
    monkeypatch.setattr(subprocess, "run", not_faked)
    monkeypatch.setattr(subprocess, "Popen", not_faked)
    monkeypatch.setattr(os, "system", not_faked)
    monkeypatch.setattr(urllib.request, "urlopen", not_faked)
    for name in ("connect", "connect_ex", "sendto"):
        monkeypatch.setattr(socket.socket, name, not_faked)
    monkeypatch.setattr(socket, "getaddrinfo", not_faked)


@pytest.fixture
def run_script():
    """Run a script of imageroot/bin whole, as the agent does."""

    def run(name):
        return runpy.run_path(str(ROOT / "imageroot/bin" / name), run_name="__main__")

    return run


@pytest.fixture
def keep_imports():
    """A script that imports greenlight_db from imageroot/bin must not leave it behind."""
    path = list(sys.path)
    modules = set(sys.modules)
    yield
    sys.path[:] = path
    for name in set(sys.modules) - modules:
        del sys.modules[name]
