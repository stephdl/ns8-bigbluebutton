#
# Copyright (C) 2026 Nethesis S.r.l.
# SPDX-License-Identifier: GPL-3.0-or-later
#

"""A clone, a move and a restore copy every setting of their source, only Let's Encrypt goes off."""

import io
import json
import os
import pathlib
import runpy
import subprocess
import types

import agent
import pytest

ACTIONS = pathlib.Path(__file__).resolve().parents[3] / "imageroot/actions"
SCHEMA = json.loads((ACTIONS / "configure-module/validate-input.json").read_text())

SOURCE = {
    "MODULE_ID": "bigbluebutton2",
    "TRAEFIK_HOST": "bbb.example.org",
    "TRAEFIK_LETS_ENCRYPT": "true",
    "PUBLIC_IP": "203.0.113.10",
    "PRIVATE_IP": "192.168.1.10",
    "TURN_ENABLED": "true",
    "TURN_EXT_SERVER": "turns:turn.example.org:443?transport=tcp",
    "ENABLE_RECORDING": "true",
    "RECORDING_MAX_AGE_DAYS": "30",
    "ENABLE_LEARNING_DASHBOARD": "false",
    "ENABLE_EXTERNAL_VIDEOS": "false",
    "ENABLE_BREAKOUT_ROOMS": "false",
    "SHOW_PRESENTATION_ON_JOIN": "false",
    "ENABLE_AUDIO_CAPTIONS": "true",
    "AUDIO_CAPTIONS_LANGUAGE": "fr-FR",
    "LEARNING_DASHBOARD_MAX_AGE_DAYS": "5",
    "WELCOME_MESSAGE": "Hello",
    "WELCOME_FOOTER": "Bye",
}


@pytest.fixture
def copy(monkeypatch):
    """Run the last step of an action and return what configure-module receives."""

    def run(action, env, relay=True):
        sent = []
        monkeypatch.setattr(os, "environ", dict(env))
        monkeypatch.setattr(subprocess, "run", lambda cmd, **kwargs: types.SimpleNamespace(
            returncode=0 if cmd[0] == "turn-relay-address" and relay else 1))
        monkeypatch.setattr(agent.tasks, "run", lambda agent_id, action, data: sent.append(data)
                            or {"exit_code": 0}, raising=False)
        monkeypatch.setattr(agent, "assert_exp", lambda ok, msg="": None, raising=False)
        try:
            runpy.run_path(str(ACTIONS / action / "50call-configure-module"), run_name="__main__")
        except SystemExit as ex:
            assert not ex.code
        return sent

    return run


@pytest.mark.parametrize("action", ["clone-module", "restore-module"])
def test_same_settings_without_certificate(copy, action):
    assert copy(action, SOURCE) == [{
        "host": "bbb.example.org",
        "lets_encrypt": False,
        "public_address": "203.0.113.10",
        "private_address": "192.168.1.10",
        "turn_enabled": True,
        "turn_ext_server": "turns:turn.example.org:443?transport=tcp",
        "enable_recording": True,
        "recording_max_age_days": 30,
        "enable_learning_dashboard": False,
        "enable_external_videos": False,
        "enable_breakout_rooms": False,
        "show_presentation_on_join": False,
        "enable_audio_captions": True,
        "audio_captions_language": "fr-FR",
        "learning_dashboard_max_age_days": 5,
        "welcome_message": "Hello",
        "welcome_footer": "Bye",
    }]


def test_every_input_field_is_passed(copy):
    # The secret stays in passwords.env, which the copy has
    assert set(copy("clone-module", SOURCE)[0]) == set(SCHEMA["properties"]) - {"turn_ext_secret"}


def test_turn_without_an_address_of_the_node(copy):
    assert copy("clone-module", SOURCE, relay=False)[0]["turn_enabled"] is False


def test_turn_off_stays_off(copy):
    assert copy("clone-module", {**SOURCE, "TURN_ENABLED": "false"})[0]["turn_enabled"] is False


def test_addresses_of_the_new_node(copy):
    sent = copy("clone-module", {**SOURCE, "DETECTED_PUBLIC_IP": "203.0.113.20",
                                 "DETECTED_PRIVATE_IP": "192.168.1.20"})[0]
    assert (sent["public_address"], sent["private_address"]) == ("203.0.113.20", "192.168.1.20")


@pytest.mark.parametrize("action", ["clone-module", "restore-module"])
def test_never_configured(copy, action):
    assert copy(action, {"MODULE_ID": "bigbluebutton2"}) == []


def test_restore_copies_every_setting(monkeypatch):
    copied = {}
    monkeypatch.setattr("sys.stdin", io.StringIO(json.dumps({"environment": SOURCE})))
    monkeypatch.setattr(agent, "set_env", copied.__setitem__, raising=False)
    runpy.run_path(str(ACTIONS / "restore-module/06copyenv"), run_name="__main__")
    assert copied == {k: v for k, v in SOURCE.items()
                      if k not in ("MODULE_ID", "TRAEFIK_LETS_ENCRYPT")}


@pytest.mark.parametrize("host,refused", [("bbb.example.org", False), ("other.example.org", True)])
def test_host_in_use(monkeypatch, host, refused):
    # The source still has a route on the host of its copy: only a new host is checked
    status = []
    monkeypatch.setattr(os, "environ", dict(SOURCE))
    monkeypatch.setattr("sys.stdin", io.StringIO(json.dumps({"host": host})))
    monkeypatch.setattr(agent, "set_weight", lambda *args: None, raising=False)
    monkeypatch.setattr(agent, "http_route_in_use", lambda domain: True, raising=False)
    monkeypatch.setattr(agent, "set_status", status.append, raising=False)
    try:
        runpy.run_path(str(ACTIONS / "configure-module/01Hostname_validation"), run_name="__main__")
    except SystemExit as ex:
        assert ex.code == 2
    assert status == (["validation-failed"] if refused else [])
