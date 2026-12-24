#
# Copyright (C) 2026 Nethesis S.r.l.
# SPDX-License-Identifier: GPL-3.0-or-later
#

import subprocess
import sys
import time

import pytest

from conftest import ROOT

PSQL_PREFIX = ["podman", "exec", "postgres-app", "psql", "-U", "postgres", "-d", "greenlight", "-tAc"]
LOCK_CMD = ["podman", "exec", "-i", "postgres-app", "psql", "-U", "postgres", "-d", "greenlight", "-tA"]
CREATE_CMD = ["podman", "exec", "-i", "-w", "/usr/src/app", "greenlight-app",
              "bundle", "exec", "rails", "runner", "-"]
READY_SQL = ("SELECT to_regclass('public.users') IS NOT NULL AND EXISTS "
             "(SELECT 1 FROM roles WHERE name = 'Administrator' AND provider = 'greenlight')")
LOCK_SQL = "SELECT pg_advisory_lock(72901);\n"
UNLOCK_SQL = "SELECT pg_advisory_unlock(72901);\n"
PASSWORD = "Nethesis,1234"

RUBY = """
role = Role.find_by(name: 'Administrator', provider: 'greenlight')
abort 'the Administrator role is missing: data migrations have not run' unless role

exit 0 if User.joins(:role).where(roles: { name: %w[Administrator SuperAdmin] }).exists?

user = User.new(
  name: "Administrator", email: "admin@nethserver.org", password: "Nethesis,1234",
  provider: 'greenlight', role: role, verified: true,
  status: :active, language: I18n.default_locale
)
abort "rejected: #{user.errors.full_messages.join(', ')}" unless user.save
"""


class Pipe:
    def __init__(self, node):
        self.node = node
        self.closed = False
        self.flushed = False

    def write(self, text):
        if text == LOCK_SQL:
            self.node.events.append("lock")
            self.flushed = False
        elif text == UNLOCK_SQL:
            self.node.events.append("unlock")
        else:
            pytest.fail(f"unexpected statement on the lock session: {text!r}")

    def flush(self):
        self.node.events.append("flush")
        self.flushed = True

    def close(self):
        self.closed = True
        self.node.events.append("close")


class LockProcess:
    def __init__(self, node):
        self.node = node
        self.stdin = Pipe(node)
        self.stdout = self

    def readline(self):
        if not self.stdin.flushed:
            # A real psql never answers a statement that is still in the buffer
            pytest.fail("readline on the lock session before the lock statement was flushed")
        self.node.events.append("lock-answer")
        return "\n"

    def poll(self):
        return None

    def wait(self, timeout=None):
        self.node.events.append("wait")


class Node:
    def __init__(self, monkeypatch):
        self.events = []
        self.argvs = []
        self.now = 0.0
        self.sleeps = []
        self.ready = ["t"]
        self.ready_code = 0
        self.count = ("0\n", "", 0)
        self.create = ("", "", 0)
        self.create_input = None
        self.popen_kwargs = None
        monkeypatch.setattr(subprocess, "run", self.fake_run)
        monkeypatch.setattr(subprocess, "Popen", self.fake_popen)
        monkeypatch.setattr(time, "monotonic", lambda: self.now)
        monkeypatch.setattr(time, "sleep", self.fake_sleep)
        monkeypatch.setattr(sys, "argv", ["seed-default-admin"])

    def fake_sleep(self, seconds):
        self.sleeps.append(seconds)
        self.now += seconds

    def fake_popen(self, cmd, **kwargs):
        self.argvs.append(cmd)
        if cmd != LOCK_CMD:
            pytest.fail(f"command not faked by this test: {cmd}")
        self.popen_kwargs = kwargs
        return LockProcess(self)

    def fake_run(self, cmd, **kwargs):
        self.argvs.append(cmd)
        if cmd[:-1] == PSQL_PREFIX and cmd[-1] == READY_SQL:
            self.events.append("ready")
            answer = self.ready.pop(0) if len(self.ready) > 1 else self.ready[0]
            return subprocess.CompletedProcess(cmd, self.ready_code, stdout=answer + "\n", stderr="")
        if cmd[:-1] == PSQL_PREFIX and cmd[-1].startswith("SELECT count(*)"):
            self.events.append("count")
            self.count_sql = cmd[-1]
            if isinstance(self.count, Exception):
                raise self.count
            out, err, code = self.count
            return subprocess.CompletedProcess(cmd, code, stdout=out, stderr=err)
        if cmd == CREATE_CMD:
            self.events.append("create")
            self.create_input = kwargs.get("input")
            if isinstance(self.create, Exception):
                raise self.create
            out, err, code = self.create
            return subprocess.CompletedProcess(cmd, code, stdout=out, stderr=err)
        pytest.fail(f"command not faked by this test: {cmd}")


@pytest.fixture
def node(monkeypatch, keep_imports):
    monkeypatch.syspath_prepend(str(ROOT / "imageroot/bin"))
    return Node(monkeypatch)


@pytest.fixture
def seed(node, capsys, run_script):
    def go():
        capsys.readouterr()
        try:
            run_script("seed-default-admin")
            code = None
        except SystemExit as ex:
            code = ex.code
        node.err = capsys.readouterr().err
        return code

    return go


LOCKED = ["ready", "lock", "flush", "lock-answer", "count", "create", "unlock", "close", "wait"]
HELD = ["ready", "lock", "flush", "lock-answer", "count", "unlock", "close", "wait"]


def test_creates_the_administrator_in_order(node, seed):
    assert seed() is None
    assert node.events == LOCKED


def test_created_message(node, seed):
    seed()
    assert "no administrator found, creating the bootstrap account" in node.err
    assert ("<4>created the bootstrap administrator admin@nethserver.org "
            "with the password this module ships: sign in and change it") in node.err


def test_ruby_text_goes_on_stdin_whole(node, seed):
    seed()
    assert node.create_input == RUBY
    assert PASSWORD in node.create_input


def test_password_is_in_no_argument_list(node, seed):
    seed()
    assert node.create_input is not None
    assert node.argvs
    for argv in node.argvs:
        for arg in argv:
            assert PASSWORD not in arg
            assert "Nethesis" not in arg
        assert PASSWORD not in " ".join(argv)


def test_lock_session_is_one_process_with_a_pipe(node, seed):
    seed()
    assert node.popen_kwargs["stdin"] == subprocess.PIPE
    assert node.popen_kwargs["stdout"] == subprocess.PIPE
    assert node.argvs.count(LOCK_CMD) == 1


def test_count_asks_for_administrator_and_superadmin(node, seed):
    seed()
    assert "WHERE r.name IN ('Administrator', 'SuperAdmin')" in node.count_sql


@pytest.mark.parametrize("count", ["1\n", "2\n", "10\n"])
def test_existing_administrator_creates_nothing(node, seed, count):
    node.count = (count, "", 0)
    assert seed() == 0
    assert node.events == HELD
    assert CREATE_CMD not in node.argvs


def test_count_that_fails_creates_nothing(node, seed):
    node.count = ("", "ERROR: relation does not exist\n", 1)
    assert seed() == 0
    assert node.events == HELD
    assert node.err.startswith("<4>could not count the administrators, skipping: ERROR: relation does not exist")


def test_count_that_fails_with_a_zero_like_text_creates_nothing(node, seed):
    node.count = ("0\n", "boom\n", 1)
    assert seed() == 0
    assert "create" not in node.events


def test_count_that_raises_still_releases_the_lock(node, seed):
    node.count = subprocess.TimeoutExpired("psql", 30)
    try:
        seed()
    except Exception:
        pass
    assert "create" not in node.events
    assert node.events == HELD


def test_creation_that_raises_has_released_the_lock(node, seed):
    node.create = subprocess.TimeoutExpired("rails", 300)
    try:
        seed()
    except Exception:
        pass
    assert node.events == LOCKED


def test_creation_that_fails_is_reported_and_the_script_exits_zero(node, seed):
    node.create = ("", "ActiveRecord::RecordInvalid: rejected: Email is invalid\n", 1)
    assert seed() == 0
    assert node.events == LOCKED
    assert "<3>could not create the bootstrap administrator" in node.err
    assert "rejected: Email is invalid" in node.err
    assert "created the bootstrap administrator" not in node.err


def test_only_the_end_of_a_long_creation_error_is_shown(node, seed):
    node.create = ("", "x" * 100 + "y" * 500, 1)
    seed()
    assert "y" * 500 in node.err
    assert "x" not in node.err.replace("could not create", "")


def test_ready_at_once_needs_no_wait(node, seed):
    node.ready = ["t"]
    seed()
    assert node.events.count("ready") == 1
    assert node.sleeps == []


def test_not_ready_without_wait_gives_up_at_once(node, seed):
    node.ready = ["f"]
    assert seed() == 0
    assert node.events == ["ready"]
    assert node.sleeps == []
    assert "Greenlight database is not ready, skipping the administrator check" in node.err
    assert node.argvs.count(LOCK_CMD) == 0


def test_ready_at_the_second_try_with_wait(node, seed, monkeypatch):
    monkeypatch.setattr(sys, "argv", ["seed-default-admin", "--wait", "30"])
    node.ready = ["f", "t"]
    assert seed() is None
    assert node.sleeps == [5]
    assert node.events == ["ready", "ready"] + LOCKED[1:]


def test_never_ready_with_wait_stops_at_the_budget(node, seed, monkeypatch):
    monkeypatch.setattr(sys, "argv", ["seed-default-admin", "--wait", "12"])
    node.ready = ["f"]
    assert seed() == 0
    # at 0, 5, 10 and 15 seconds: the last probe is past the 12 seconds
    assert node.events == ["ready"] * 4
    assert node.sleeps == [5, 5, 5]
    assert "not ready" in node.err


def test_database_that_does_not_answer_is_not_ready(node, seed):
    node.ready = ["t"]
    node.ready_code = 2
    assert seed() == 0
    assert node.events == ["ready"]


def test_roles_missing_is_not_ready(node, seed):
    node.ready = [""]
    assert seed() == 0
    assert node.events == ["ready"]

