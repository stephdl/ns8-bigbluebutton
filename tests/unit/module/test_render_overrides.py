#
# Copyright (C) 2026 Nethesis S.r.l.
# SPDX-License-Identifier: GPL-3.0-or-later
#

import datetime
import hashlib
import json
import os
import subprocess

import agent
import pytest
from conftest import ROOT
from cryptography import x509
from cryptography.hazmat.primitives import serialization

ENVIRONMENT = {
    "REDIS_PORT": "20015",
    "TRAEFIK_HOST": "bbb.example.org",
    "PUBLIC_IP": "93.184.216.34",
    "PRIVATE_IP": "192.168.1.10",
    "LIVEKIT_PORT": "20020",
    "LIVEKIT_MIN_PORT": "50000",
    "LIVEKIT_MAX_PORT": "50100",
    "TURN_RELAY_MIN_PORT": "51000",
    "TURN_RELAY_MAX_PORT": "51100",
    "TURN_ENABLED": "true",
}
PASSWORDS = {
    "LIVEKIT_SECRET": "livekit-secret-1",
    "POSTGRES_PASSWORD": "pg-pass-1",
    "SHARED_SECRET": "shared-secret-1",
    "RAILS_SECRET": "rails-secret-1",
    "TURN_SECRET": "turn-secret-1",
}

# Written by hand: a file that appears or disappears must show up here
COPIED = [
    "turn-stun-servers.xml", "bbb-apps-akka.conf", "webrtc-sfu.nginx", "learning-dashboard.nginx",
    "nginx-default.conf", "default.pdf", "bbb-web.properties.tmpl", "pod-trust-lib.sh",
]
ENTRYPOINTS = [
    "greenlight-entrypoint.sh", "recordings-entrypoint.sh", "apps-akka-entrypoint.sh",
    "bbb-web-entrypoint.sh", "eturnal-entrypoint.sh",
]
RENDERED = ["webrtc-sfu-config.yaml", "nginx.conf", "eturnal.yml", "livekit.yaml", "livekit.nginx"]
SECRET_FILES = [
    "overrides/livekit.yaml", "overrides/greenlight.env", "overrides/bbb-webrtc-recorder.env",
    "overrides/internal.key", "eturnal.env",
]


def write_env(path, values):
    path.write_text("".join(f"{key}={value}\n" for key, value in values.items()))


class Node:
    def __init__(self, tmp_path, monkeypatch, run_script):
        self.state = tmp_path / "state"
        self.state.mkdir()
        self.overrides = self.state / "overrides"
        self.env = dict(ENVIRONMENT)
        self.passwords = dict(PASSWORDS)
        self.relay = ("10.9.8.7\n", 0)
        self.relay_calls = []
        self.warnings = []
        self.run_script = run_script
        monkeypatch.setenv("AGENT_INSTALL_DIR", str(ROOT / "imageroot"))
        monkeypatch.setenv("AGENT_STATE_DIR", str(self.state))
        monkeypatch.setattr(subprocess, "run", self.fake_run)

        def assert_exp(ok, msg=""):
            # Like the core: SystemExit, which `except Exception` does not catch
            if not ok:
                raise SystemExit(2)

        monkeypatch.setattr(agent, "assert_exp", assert_exp, raising=False)

    def fake_run(self, cmd, **kwargs):
        self.relay_calls.append(cmd)
        if cmd[0] != "turn-relay-address":
            pytest.fail(f"command not faked by this test: {cmd}")
        out, code = self.relay
        return subprocess.CompletedProcess(cmd, code, stdout=out, stderr="")

    def render(self, capsys):
        write_env(self.state / "environment", self.env)
        write_env(self.state / "passwords.env", self.passwords)
        capsys.readouterr()
        self.run_script("render-overrides")
        return capsys.readouterr().err

    def text(self, relative):
        return (self.state / relative).read_text()

    def mode(self, relative):
        return os.stat(self.state / relative).st_mode & 0o777


@pytest.fixture
def node(tmp_path, monkeypatch, run_script):
    return Node(tmp_path, monkeypatch, run_script)


@pytest.fixture
def rendered(node, capsys):
    node.render(capsys)
    return node


def test_no_placeholder_left_in_any_file(rendered):
    files = [p for p in rendered.state.rglob("*") if p.is_file()]
    assert files
    for path in files:
        assert b"@@" not in path.read_bytes(), path


def test_files_written(rendered):
    written = sorted(p.name for p in rendered.overrides.iterdir())
    expected = COPIED + ENTRYPOINTS + RENDERED + [
        "greenlight.env", "bbb-webrtc-recorder.env", "internal.crt", "internal.key",
    ]
    assert written == sorted(expected)
    assert sorted(p.name for p in rendered.state.iterdir()) == [
        "environment", "eturnal.env", "initdb.d", "overrides", "passwords.env", "render-manifest.json",
    ]


@pytest.mark.parametrize("relative", SECRET_FILES)
def test_secret_files_are_private(rendered, relative):
    assert rendered.mode(relative) == 0o600


def test_every_file_with_a_secret_is_private(rendered):
    found = set()
    for path in rendered.state.rglob("*"):
        # passwords.env is the input of the run, not a file it writes
        if not path.is_file() or path.name == "passwords.env":
            continue
        data = path.read_text(errors="replace")
        if any(secret in data for secret in PASSWORDS.values()):
            found.add(str(path.relative_to(rendered.state)))
            assert rendered.mode(str(path.relative_to(rendered.state))) == 0o600, path
    assert found == set(SECRET_FILES) - {"overrides/internal.key"}


def test_other_files_are_not_private(rendered):
    for name in COPIED + RENDERED:
        if name != "livekit.yaml":
            assert rendered.mode("overrides/" + name) == 0o644, name


@pytest.mark.parametrize("name", ENTRYPOINTS)
def test_entrypoints_are_executable(rendered, name):
    assert rendered.mode("overrides/" + name) == 0o755


def test_sourced_library_is_not_executable(rendered):
    assert rendered.mode("overrides/pod-trust-lib.sh") == 0o644


def test_initdb_script_is_executable(rendered):
    assert rendered.mode("initdb.d/10-create-databases.sh") == 0o755
    source = (ROOT / "imageroot/overrides/postgres-initdb.sh").read_text()
    assert rendered.text("initdb.d/10-create-databases.sh") == source


@pytest.mark.parametrize("umask", [0o000, 0o077])
def test_modes_do_not_depend_on_the_umask(node, capsys, umask):
    old = os.umask(umask)
    try:
        node.render(capsys)
    finally:
        os.umask(old)
    assert node.mode("overrides/livekit.yaml") == 0o600
    assert node.mode("overrides/nginx.conf") == 0o644
    assert node.mode("overrides/greenlight-entrypoint.sh") == 0o755


def test_existing_files_get_their_mode_back(node, capsys):
    node.render(capsys)
    os.chmod(node.overrides / "livekit.yaml", 0o644)
    os.chmod(node.overrides / "nginx.conf", 0o600)
    node.render(capsys)
    assert node.mode("overrides/livekit.yaml") == 0o600
    assert node.mode("overrides/nginx.conf") == 0o644


def test_livekit_yaml_content(rendered):
    lines = rendered.text("overrides/livekit.yaml").splitlines()
    for line in [
        "port: 20020",
        "  port_range_start: 50000",
        "  port_range_end: 50100",
        "  node_ip: 93.184.216.34",
        "  address: 127.0.0.1:20015",
        "  bbb: livekit-secret-1",
    ]:
        assert line in lines


def test_other_templates_content(rendered):
    assert "  relay_ipv4_addr: \"10.9.8.7\"" in rendered.text("overrides/eturnal.yml")
    assert "  relay_min_port: 51000" in rendered.text("overrides/eturnal.yml").splitlines()
    assert "  relay_max_port: 51100" in rendered.text("overrides/eturnal.yml").splitlines()
    assert "  realm: \"bbb.example.org\"" in rendered.text("overrides/eturnal.yml").splitlines()
    assert "            return 301 https://bbb.example.org$request_uri;" in rendered.text(
        "overrides/nginx.conf").splitlines()
    assert "        server_name bbb.example.org;" in rendered.text("overrides/nginx.conf").splitlines()
    assert "redisPort: 20015" in rendered.text("overrides/webrtc-sfu-config.yaml").splitlines()
    assert "  host: http://127.0.0.1:20020" in rendered.text("overrides/webrtc-sfu-config.yaml").splitlines()
    assert "    proxy_pass http://10.0.2.2:20020/;" in rendered.text("overrides/livekit.nginx").splitlines()


def test_verbatim_files_are_copied(rendered):
    for name in COPIED + ENTRYPOINTS:
        assert (rendered.overrides / name).read_bytes() == (ROOT / "imageroot/overrides" / name).read_bytes()


def test_greenlight_env(rendered):
    assert agent.read_envfile(rendered.overrides / "greenlight.env") == {
        "DATABASE_URL": "postgres://postgres:pg-pass-1@127.0.0.1:5432/greenlight",
        "REDIS_URL": "redis://127.0.0.1:6379",
        "BIGBLUEBUTTON_ENDPOINT": "https://bbb.example.org/bigbluebutton/api",
        "BIGBLUEBUTTON_SECRET": "shared-secret-1",
        "SECRET_KEY_BASE": "rails-secret-1",
        "RELATIVE_URL_ROOT": "/",
    }


def test_recorder_env(rendered):
    assert agent.read_envfile(rendered.overrides / "bbb-webrtc-recorder.env") == {
        "BBBRECORDER_LIVEKIT_APIKEY": "bbb",
        "BBBRECORDER_LIVEKIT_APISECRET": "livekit-secret-1",
        "BBBRECORDER_LIVEKIT_HOST": "ws://127.0.0.1:20020",
    }


def test_eturnal_env(rendered):
    env = agent.read_envfile(rendered.state / "eturnal.env")
    assert env["ETURNAL_SECRET"] == "turn-secret-1"
    assert len(env["ETURNAL_COOKIE"]) == 64
    int(env["ETURNAL_COOKIE"], 16)


def test_whitelist_peers_public_and_private(rendered):
    assert "  whitelist_peers: [\"93.184.216.34\", \"192.168.1.10\"]" in rendered.text(
        "overrides/eturnal.yml").splitlines()


def test_whitelist_peers_listed_once_without_nat(node, capsys):
    node.env["PRIVATE_IP"] = node.env["PUBLIC_IP"]
    node.render(capsys)
    assert "  whitelist_peers: [\"93.184.216.34\"]" in node.text("overrides/eturnal.yml").splitlines()


def test_manifest_has_the_digest_of_every_rendered_file(rendered):
    manifest = json.loads(rendered.text("render-manifest.json"))
    assert sorted(manifest) == sorted(COPIED + ENTRYPOINTS + RENDERED)
    for name, digest in manifest.items():
        assert digest == hashlib.sha256((rendered.overrides / name).read_bytes()).hexdigest(), name


def load_cert(node):
    return x509.load_pem_x509_certificate((node.overrides / "internal.crt").read_bytes())


def test_internal_certificate(rendered):
    cert = load_cert(rendered)
    assert cert.subject.rfc4514_string() == "CN=bbb.example.org"
    names = cert.extensions.get_extension_for_class(x509.SubjectAlternativeName).value
    assert names.get_values_for_type(x509.DNSName) == ["bbb.example.org"]
    now = datetime.datetime.now(datetime.timezone.utc)
    assert cert.not_valid_before_utc < now < cert.not_valid_after_utc
    # Written by hand: a 10 year certificate
    assert (cert.not_valid_after_utc - now).days > 3640
    key = serialization.load_pem_private_key((rendered.overrides / "internal.key").read_bytes(), None)
    assert key.public_key().public_numbers() == cert.public_key().public_numbers()


def test_second_run_keeps_certificate_key_and_cookie(node, capsys):
    node.render(capsys)
    before = {name: (node.state / name).read_bytes() for name in
              ["overrides/internal.crt", "overrides/internal.key", "eturnal.env"]}
    err = node.render(capsys)
    for name, content in before.items():
        assert (node.state / name).read_bytes() == content, name
    assert "issued an internal certificate" not in err


def test_cookie_kept_when_the_certificate_changes(node, capsys):
    node.render(capsys)
    cookie = node.text("eturnal.env")
    node.env["TRAEFIK_HOST"] = "other.example.org"
    node.render(capsys)
    assert node.text("eturnal.env") == cookie


def test_cookie_is_made_again_when_empty(node, capsys):
    node.render(capsys)
    (node.state / "eturnal.env").write_text("ETURNAL_SECRET=x\nETURNAL_COOKIE=\n")
    node.render(capsys)
    assert len(agent.read_envfile(node.state / "eturnal.env")["ETURNAL_COOKIE"]) == 64


def test_other_host_name_gives_a_new_certificate(node, capsys):
    node.render(capsys)
    old_crt = (node.overrides / "internal.crt").read_bytes()
    old_key = (node.overrides / "internal.key").read_bytes()
    node.env["TRAEFIK_HOST"] = "other.example.org"
    err = node.render(capsys)
    cert = load_cert(node)
    assert (node.overrides / "internal.crt").read_bytes() != old_crt
    assert (node.overrides / "internal.key").read_bytes() != old_key
    assert cert.subject.rfc4514_string() == "CN=other.example.org"
    names = cert.extensions.get_extension_for_class(x509.SubjectAlternativeName).value
    assert names.get_values_for_type(x509.DNSName) == ["other.example.org"]
    key = serialization.load_pem_private_key((node.overrides / "internal.key").read_bytes(), None)
    assert key.public_key().public_numbers() == cert.public_key().public_numbers()
    assert "issued an internal certificate for other.example.org" in err
    assert node.mode("overrides/internal.key") == 0o600


def test_unreadable_certificate_is_replaced(node, capsys):
    node.render(capsys)
    (node.overrides / "internal.crt").write_text("not a certificate")
    node.render(capsys)
    assert load_cert(node).subject.rfc4514_string() == "CN=bbb.example.org"


def test_custom_pdf_wins(node, capsys):
    (node.state / "custom").mkdir()
    (node.state / "custom/default.pdf").write_bytes(b"%PDF-1.7 custom")
    err = node.render(capsys)
    assert (node.overrides / "default.pdf").read_bytes() == b"%PDF-1.7 custom"
    assert "not a PDF" not in err


def test_file_that_is_not_a_pdf_is_refused(node, capsys):
    (node.state / "custom").mkdir()
    (node.state / "custom/default.pdf").write_bytes(b"GIF89a, not a document")
    err = node.render(capsys)
    assert (node.overrides / "default.pdf").read_bytes() == (ROOT / "imageroot/overrides/default.pdf").read_bytes()
    assert f"{node.state}/custom/default.pdf is not a PDF, keeping the bundled one" in err


def test_empty_custom_file_is_refused(node, capsys):
    (node.state / "custom").mkdir()
    (node.state / "custom/default.pdf").write_bytes(b"")
    err = node.render(capsys)
    assert "is not a PDF" in err
    assert (node.overrides / "default.pdf").read_bytes() == (ROOT / "imageroot/overrides/default.pdf").read_bytes()


def test_unreadable_custom_pdf_is_refused(node, capsys, monkeypatch):
    custom = node.state / "custom/default.pdf"
    custom.parent.mkdir()
    custom.write_bytes(b"%PDF-1.7 custom")
    real_open = open

    def fake_open(path, *args, **kwargs):
        if str(path) == str(custom):
            raise PermissionError(13, "Permission denied")
        return real_open(path, *args, **kwargs)

    monkeypatch.setattr("builtins.open", fake_open)
    err = node.render(capsys)
    assert f"could not read {custom}: " in err
    assert (node.overrides / "default.pdf").read_bytes() == (ROOT / "imageroot/overrides/default.pdf").read_bytes()


def test_hand_edited_file_gives_a_warning(node, capsys):
    node.render(capsys)
    (node.overrides / "greenlight-entrypoint.sh").write_text("#!/bin/sh\necho patched\n")
    err = node.render(capsys)
    assert err.count("overwriting locally modified") == 1
    assert "overwriting locally modified greenlight-entrypoint.sh" in err
    assert (node.overrides / "greenlight-entrypoint.sh").read_bytes() == (
        ROOT / "imageroot/overrides/greenlight-entrypoint.sh").read_bytes()


def test_untouched_files_give_no_warning(node, capsys):
    node.render(capsys)
    assert "overwriting locally modified" not in node.render(capsys)


def test_hand_edited_rendered_file_gives_a_warning(node, capsys):
    node.render(capsys)
    (node.overrides / "livekit.yaml").write_text("edited\n")
    err = node.render(capsys)
    assert "overwriting locally modified livekit.yaml" in err
    assert "bbb: livekit-secret-1" in node.text("overrides/livekit.yaml")


def test_relay_address_with_an_answer(rendered):
    assert rendered.relay_calls == [["turn-relay-address", "192.168.1.10", "93.184.216.34"]]
    assert 'relay_ipv4_addr: "10.9.8.7"' in rendered.text("overrides/eturnal.yml")


def test_relay_address_without_answer_warns_when_turn_is_on(node, capsys):
    node.relay = ("", 1)
    err = node.render(capsys)
    assert "no announced IPv4 address on this node, the TURN relay will not work" in err
    assert 'relay_ipv4_addr: "127.0.0.1"' in node.text("overrides/eturnal.yml")


def test_relay_address_without_answer_is_quiet_when_turn_is_off(node, capsys):
    node.relay = ("", 1)
    node.env["TURN_ENABLED"] = "false"
    err = node.render(capsys)
    assert "TURN relay" not in err
    assert 'relay_ipv4_addr: "127.0.0.1"' in node.text("overrides/eturnal.yml")


def test_missing_livekit_port_stops(node, capsys):
    del node.env["LIVEKIT_PORT"]
    with pytest.raises(SystemExit) as exc:
        node.render(capsys)
    assert exc.value.code == 2
    # Nothing that holds a secret is written before the check
    assert not (node.overrides / "livekit.yaml").exists()
    assert not (node.overrides / "greenlight.env").exists()


def test_missing_livekit_secret_stops(node, capsys):
    del node.passwords["LIVEKIT_SECRET"]
    with pytest.raises(SystemExit) as exc:
        node.render(capsys)
    assert exc.value.code == 2
    assert not (node.overrides / "livekit.yaml").exists()
