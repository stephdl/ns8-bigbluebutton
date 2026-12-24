#
# Copyright (C) 2026 Nethesis S.r.l.
# SPDX-License-Identifier: GPL-3.0-or-later
#

import json
import runpy
import subprocess

import pytest

from conftest import ROOT

SCRIPT = ROOT / "imageroot/actions/list-recordings/20list"
HOST = "bbb.example.org"
VOLUME_CMD = ["podman", "volume", "inspect", "bigbluebutton", "--format", "{{.Mountpoint}}"]
PSQL_PREFIX = ["podman", "exec", "postgres-app", "psql", "-U", "postgres", "-d", "greenlight", "-tAc"]


def recording_xml(start="1000", end="2000", link=None, duration="500", size="4096",
                  meta_name="Maths", meta_id="ext-1", meeting='<meeting id="x" externalId="m-ext" name="Meeting name"/>'):
    parts = ["<recording>"]
    if start is not None:
        parts.append(f"<start_time>{start}</start_time>")
    if end is not None:
        parts.append(f"<end_time>{end}</end_time>")
    parts.append(meeting)
    parts.append("<meta>")
    if meta_name is not None:
        parts.append(f"<meetingName>{meta_name}</meetingName>")
    if meta_id is not None:
        parts.append(f"<meetingId>{meta_id}</meetingId>")
    parts.append("</meta><playback>")
    if link is not None:
        parts.append(f"<link>{link}</link>")
    if duration is not None:
        parts.append(f"<duration>{duration}</duration>")
    if size is not None:
        parts.append(f"<size>{size}</size>")
    parts.append("</playback></recording>")
    return "".join(parts)


class Server:
    def __init__(self, tmp_path, monkeypatch, capsys):
        self.volume = tmp_path / "volume"
        self.presentation = self.volume / "published" / "presentation"
        self.presentation.mkdir(parents=True)
        self.monkeypatch = monkeypatch
        self.capsys = capsys
        self.volume_answer = (f"{self.volume}\n", "", 0)
        self.psql_answer = ("[]\n", "", 0)
        self.psql_calls = []
        self.run_calls = []
        monkeypatch.setenv("AGENT_INSTALL_DIR", str(ROOT / "imageroot"))
        monkeypatch.setenv("TRAEFIK_HOST", HOST)
        monkeypatch.delenv("ENABLE_RECORDING", raising=False)
        monkeypatch.delenv("RECORDING_MAX_AGE_DAYS", raising=False)
        monkeypatch.setattr(subprocess, "run", self.fake_run)

    def fake_run(self, cmd, **kwargs):
        self.run_calls.append(cmd)
        if cmd == VOLUME_CMD:
            out, err, code = self.volume_answer
        elif cmd[:-1] == PSQL_PREFIX:
            self.psql_calls.append(cmd[-1])
            answer = self.psql_answer
            if isinstance(answer, Exception):
                raise answer
            out, err, code = answer
        else:
            pytest.fail(f"command not faked by this test: {cmd}")
        return subprocess.CompletedProcess(cmd, code, stdout=out, stderr=err)

    def add(self, name, xml, extra=None):
        directory = self.presentation / name
        directory.mkdir()
        (directory / "metadata.xml").write_text(xml)
        for relative, content in (extra or {}).items():
            target = directory / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(content)
        return directory

    def owners(self, rows):
        self.psql_answer = (json.dumps(rows) + "\n", "", 0)

    def run(self):
        self.capsys.readouterr()
        runpy.run_path(str(SCRIPT), run_name="__main__")
        captured = self.capsys.readouterr()
        self.err = captured.err
        return json.loads(captured.out)


@pytest.fixture
def server(tmp_path, monkeypatch, capsys, keep_imports):
    return Server(tmp_path, monkeypatch, capsys)


def test_complete_recording(server):
    server.add("rec1", recording_xml(
        start="1700000000000", end="1700000900000", duration="880000", size="5120",
        link="https://old.example.com/playback/presentation/2.3/rec1",
        meta_name="Maths, group B", meta_id="ext-1"))
    server.owners([{"meeting_id": "ext-1", "name": "Ada Lovelace", "email": "ada@example.org"}])
    out = server.run()
    assert out == {
        "enabled": True,
        "max_age_days": 0,
        "recordings": [{
            "meeting_id": "rec1",
            "name": "Maths, group B",
            "owner_name": "Ada Lovelace",
            "owner_email": "ada@example.org",
            "start_time": 1700000000000,
            "end_time": 1700000900000,
            "duration": 880000,
            "size": 5120,
            "url": "https://bbb.example.org/playback/presentation/2.3/rec1",
        }],
    }


def test_database_asked_once_for_the_whole_table(server):
    server.add("rec1", recording_xml())
    server.add("rec2", recording_xml())
    server.run()
    assert len(server.psql_calls) == 1
    assert "FROM rooms r LEFT JOIN users u ON u.id = r.user_id" in server.psql_calls[0]


def test_newest_first(server):
    server.add("a", recording_xml(start="2000"))
    server.add("b", recording_xml(start="3000"))
    server.add("c", recording_xml(start="1000"))
    ids = [r["meeting_id"] for r in server.run()["recordings"]]
    assert ids == ["b", "a", "c"]


def test_order_does_not_depend_on_the_folder_name(server):
    server.add("z", recording_xml(start="1000"))
    server.add("m", recording_xml(start="2000"))
    server.add("a", recording_xml(start="3000"))
    ids = [r["meeting_id"] for r in server.run()["recordings"]]
    assert ids == ["a", "m", "z"]


def test_broken_xml_is_skipped_between_two_good_ones(server):
    server.add("a", recording_xml(start="3000"))
    bad = server.add("b", "<recording><start_time>1")
    server.add("c", recording_xml(start="1000"))
    out = server.run()
    assert [r["meeting_id"] for r in out["recordings"]] == ["a", "c"]
    assert server.err.startswith("<4>skipping ")
    assert f"skipping {bad}/metadata.xml: " in server.err
    assert server.err.count("skipping") == 1


def test_empty_metadata_file_is_skipped(server):
    server.add("a", recording_xml())
    server.add("b", "")
    out = server.run()
    assert [r["meeting_id"] for r in out["recordings"]] == ["a"]
    assert "skipping" in server.err


def test_folder_without_metadata_is_ignored(server):
    server.add("a", recording_xml())
    (server.presentation / "empty").mkdir()
    (server.volume / "published" / "podcast" / "x").mkdir(parents=True)
    (server.volume / "published" / "podcast" / "x" / "metadata.xml").write_text(recording_xml())
    out = server.run()
    assert [r["meeting_id"] for r in out["recordings"]] == ["a"]
    assert server.err == ""


def test_missing_fields_give_default_values(server):
    server.add("a", "<recording/>", {"video.webm": b"x" * 10})
    out = server.run()
    assert out["recordings"] == [{
        "meeting_id": "a",
        "name": "",
        "owner_name": "",
        "owner_email": "",
        "start_time": 0,
        "end_time": 0,
        "duration": 0,
        "size": 10 + len("<recording/>"),
        "url": "https://bbb.example.org/playback/presentation/2.3/a",
    }]


def test_empty_elements_give_default_values(server):
    xml = ("<recording><start_time/><end_time></end_time><meta><meetingName/></meta>"
           "<playback><link/><duration/><size/></playback></recording>")
    server.add("a", xml)
    rec = server.run()["recordings"][0]
    assert (rec["name"], rec["start_time"], rec["end_time"], rec["duration"]) == ("", 0, 0, 0)
    assert rec["url"] == "https://bbb.example.org/playback/presentation/2.3/a"


@pytest.mark.parametrize("text", ["abc", "1.5", "12 34", "1e3"])
def test_text_that_is_not_a_number_gives_zero(server, text):
    server.add("a", recording_xml(start=text, end=text, duration=text, size=text))
    rec = server.run()["recordings"][0]
    assert (rec["start_time"], rec["end_time"], rec["duration"]) == (0, 0, 0)
    # a bad size is a missing size: the folder is measured, here metadata.xml only
    assert rec["size"] == len(recording_xml(start=text, end=text, duration=text, size=text))


def test_spaces_around_a_number_and_a_name_are_removed(server):
    server.add("a", recording_xml(start=" 42 ", meta_name="  Maths  "))
    rec = server.run()["recordings"][0]
    assert rec["start_time"] == 42
    assert rec["name"] == "Maths"


def test_name_and_external_id_come_from_the_meeting_element(server):
    xml = recording_xml(meta_name=None, meta_id=None,
                        meeting='<meeting id="x" externalId="m-ext" name="Meeting name"/>')
    server.add("a", xml)
    server.owners([{"meeting_id": "m-ext", "name": "Bob", "email": "bob@example.org"}])
    rec = server.run()["recordings"][0]
    assert rec["name"] == "Meeting name"
    assert rec["owner_name"] == "Bob"


def test_meta_elements_win_over_the_meeting_element(server):
    server.add("a", recording_xml(meta_name="From meta", meta_id="ext-1"))
    server.owners([
        {"meeting_id": "ext-1", "name": "Right", "email": "r@example.org"},
        {"meeting_id": "m-ext", "name": "Wrong", "email": "w@example.org"},
    ])
    rec = server.run()["recordings"][0]
    assert rec["name"] == "From meta"
    assert rec["owner_name"] == "Right"


def test_no_meeting_element_and_no_meta(server):
    server.add("a", "<recording><start_time>5</start_time></recording>")
    rec = server.run()["recordings"][0]
    assert (rec["name"], rec["owner_name"], rec["start_time"]) == ("", "", 5)


def test_owner_for_each_recording(server):
    server.add("a", recording_xml(start="2000", meta_id="ext-a"))
    server.add("b", recording_xml(start="1000", meta_id="ext-b"))
    server.owners([
        {"meeting_id": "ext-a", "name": "Ann", "email": "ann@example.org"},
        {"meeting_id": "ext-b", "name": "Ben", "email": "ben@example.org"},
    ])
    recs = server.run()["recordings"]
    assert [(r["meeting_id"], r["owner_name"], r["owner_email"]) for r in recs] == [
        ("a", "Ann", "ann@example.org"), ("b", "Ben", "ben@example.org")]


def test_recording_without_owner(server):
    server.add("a", recording_xml(meta_id="ext-9"))
    server.owners([{"meeting_id": "ext-1", "name": "Ada", "email": "ada@example.org"}])
    rec = server.run()["recordings"][0]
    assert (rec["owner_name"], rec["owner_email"]) == ("", "")


def test_owner_without_email(server):
    server.add("a", recording_xml(meta_id="ext-1"))
    server.owners([{"meeting_id": "ext-1", "name": "Ada", "email": None}])
    rec = server.run()["recordings"][0]
    assert (rec["owner_name"], rec["owner_email"]) == ("Ada", "")


def test_room_with_no_user_gives_empty_owner(server):
    server.add("a", recording_xml(meta_id="ext-1"))
    server.owners([{"meeting_id": "ext-1", "name": None, "email": None}])
    rec = server.run()["recordings"][0]
    assert (rec["owner_name"], rec["owner_email"]) == ("", "")


def test_room_without_meeting_id_is_not_an_owner_of_an_empty_id(server):
    server.add("a", recording_xml(meta_name="Maths", meta_id=None,
                                  meeting='<meeting id="x"/>'))
    server.owners([{"meeting_id": None, "name": "Ghost", "email": "g@example.org"},
                   {"meeting_id": "", "name": "Ghost", "email": "g@example.org"}])
    assert server.run()["recordings"][0]["owner_name"] == ""


def test_size_is_computed_from_the_files_when_missing(server):
    xml = recording_xml(size=None)
    server.add("a", xml, {"video.webm": b"x" * 100, "slides/s1.svg": b"y" * 20, "slides/deep/s2.svg": b"z" * 3})
    assert server.run()["recordings"][0]["size"] == len(xml) + 100 + 20 + 3


def test_size_is_computed_when_it_is_zero(server):
    xml = recording_xml(size="0")
    server.add("a", xml, {"video.webm": b"x" * 7})
    assert server.run()["recordings"][0]["size"] == len(xml) + 7


def test_size_in_the_file_wins_over_the_files(server):
    server.add("a", recording_xml(size="123"), {"video.webm": b"x" * 100})
    assert server.run()["recordings"][0]["size"] == 123


def test_size_counts_only_the_folder_of_the_recording(server):
    xml = recording_xml(size=None)
    server.add("a", xml, {"video.webm": b"x" * 5})
    server.add("b", recording_xml(size="9"), {"video.webm": b"x" * 1000})
    sizes = {r["meeting_id"]: r["size"] for r in server.run()["recordings"]}
    assert sizes["a"] == len(xml) + 5


def test_link_is_rehosted_and_keeps_its_path(server):
    server.add("rec1", recording_xml(link="https://old-host.example.com/playback/presentation/3.0/rec1"))
    assert server.run()["recordings"][0]["url"] == "https://bbb.example.org/playback/presentation/3.0/rec1"


def test_link_query_and_port_are_dropped(server):
    server.add("rec1", recording_xml(link="http://old:8080/playback/x/rec1?a=1#top"))
    assert server.run()["recordings"][0]["url"] == "https://bbb.example.org/playback/x/rec1"


def test_host_of_today_is_read_when_the_script_runs(server, monkeypatch):
    server.add("rec1", recording_xml(link="https://old.example.com/p/rec1"))
    monkeypatch.setenv("TRAEFIK_HOST", "new.example.net")
    assert server.run()["recordings"][0]["url"] == "https://new.example.net/p/rec1"


def test_no_link_gives_the_default_player_path(server):
    server.add("rec7", recording_xml(link=None))
    assert server.run()["recordings"][0]["url"] == "https://bbb.example.org/playback/presentation/2.3/rec7"


def test_link_without_a_path_gives_the_default_player_path(server):
    server.add("rec7", recording_xml(link="https://old.example.com"))
    assert server.run()["recordings"][0]["url"] == "https://bbb.example.org/playback/presentation/2.3/rec7"


def test_no_volume_gives_an_empty_list_and_no_database_call(server):
    server.add("a", recording_xml())
    server.volume_answer = ("", "Error: no such volume bigbluebutton\n", 125)
    out = server.run()
    assert out == {"enabled": True, "max_age_days": 0, "recordings": []}
    assert server.psql_calls == []
    assert server.err.startswith("<4>cannot resolve the bigbluebutton volume")
    assert "no such volume bigbluebutton" in server.err


def test_volume_folder_without_published_gives_an_empty_list(server, tmp_path):
    other = tmp_path / "bare"
    other.mkdir()
    server.volume_answer = (f"{other}\n", "", 0)
    assert server.run()["recordings"] == []


def test_database_that_fails_costs_only_the_owners(server):
    server.add("a", recording_xml(start="2000", meta_id="ext-1"))
    server.add("b", recording_xml(start="1000", meta_id="ext-2"))
    server.psql_answer = ("", "FATAL: down\n", 2)
    recs = server.run()["recordings"]
    assert [(r["meeting_id"], r["owner_name"], r["owner_email"]) for r in recs] == [("a", "", ""), ("b", "", "")]
    assert server.err == "<4>cannot read the room owners: FATAL: down\n"


def test_database_that_raises_costs_only_the_owners(server):
    server.add("a", recording_xml(meta_id="ext-1"))
    server.psql_answer = subprocess.TimeoutExpired("psql", 30)
    recs = server.run()["recordings"]
    assert [r["meeting_id"] for r in recs] == ["a"]
    assert recs[0]["owner_name"] == ""
    assert server.err.startswith("<4>cannot read the room owners: ")


@pytest.mark.parametrize("answer", ["oops\n", "", "<html>502</html>"])
def test_database_that_does_not_answer_json_costs_only_the_owners(server, answer):
    server.add("a", recording_xml(meta_id="ext-1"))
    server.psql_answer = (answer, "", 0)
    recs = server.run()["recordings"]
    assert [r["meeting_id"] for r in recs] == ["a"]
    assert recs[0]["owner_email"] == ""
    assert server.err.startswith("<4>cannot read the room owners: ")


def test_volume_asked_first_then_the_database_once(server):
    server.add("a", recording_xml())
    server.run()
    assert server.run_calls[0] == VOLUME_CMD
    assert [c[:3] for c in server.run_calls[1:]] == [["podman", "exec", "postgres-app"]]


def test_enabled_and_retention_default(server):
    out = server.run()
    assert (out["enabled"], out["max_age_days"]) == (True, 0)


@pytest.mark.parametrize("value,expected", [("true", True), ("false", False)])
def test_enable_recording(server, monkeypatch, value, expected):
    monkeypatch.setenv("ENABLE_RECORDING", value)
    assert server.run()["enabled"] is expected


def test_retention_in_days(server, monkeypatch):
    monkeypatch.setenv("RECORDING_MAX_AGE_DAYS", "30")
    out = server.run()
    assert out["max_age_days"] == 30
    assert isinstance(out["max_age_days"], int)


def test_policy_is_given_when_there_is_no_volume(server, monkeypatch):
    monkeypatch.setenv("ENABLE_RECORDING", "false")
    monkeypatch.setenv("RECORDING_MAX_AGE_DAYS", "7")
    server.volume_answer = ("", "", 1)
    assert server.run() == {"enabled": False, "max_age_days": 7, "recordings": []}

