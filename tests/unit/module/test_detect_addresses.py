#
# Copyright (C) 2026 Nethesis S.r.l.
# SPDX-License-Identifier: GPL-3.0-or-later
#

import json
import subprocess
import urllib.error
import urllib.request

import agent
import pytest

PUBLIC4 = "93.184.216.34"
PUBLIC4_B = "8.8.8.8"
PUBLIC6 = "2606:4700:4700::1111"
LAN4 = "192.168.1.10"

IPIFY4 = "https://api.ipify.org"
ICANHAZIP4 = "https://ipv4.icanhazip.com"
IPIFY6 = "https://api6.ipify.org"
ICANHAZIP6 = "https://ipv6.icanhazip.com"


def route4(src):
    return f"1.1.1.1 via 192.168.1.1 dev eth0 src {src} uid 1000 \n    cache \n"


def route6(src):
    return f"2606:4700:4700::1111 from :: via fe80::1 dev eth0 src {src} metric 100 pref medium\n"


class Answer:
    def __init__(self, body):
        self.body = body

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def read(self):
        return self.body


@pytest.fixture
def detect(monkeypatch, capsys, run_script):
    """Run detect-addresses with fake routes and fake echo services.

    routes: {"-4": output or exception, "-6": ...}. A missing flag is a call the test did not expect.
    services: {url: bytes or exception}. A missing url is a call the test did not expect.
    """

    def go(routes, services=None):
        services = services or {}
        ip_calls, url_calls, env = [], [], []

        def fake_run(cmd, **kwargs):
            ip_calls.append((cmd, kwargs))
            result = routes[cmd[1]]
            if isinstance(result, Exception):
                raise result
            return subprocess.CompletedProcess(cmd, 0, stdout=result, stderr="")

        def fake_urlopen(url, **kwargs):
            url_calls.append((url, kwargs))
            result = services[url]
            if isinstance(result, Exception):
                raise result
            return Answer(result)

        monkeypatch.setattr(subprocess, "run", fake_run)
        monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
        monkeypatch.setattr(agent, "set_env", lambda name, value: env.append((name, value)), raising=False)
        # A normal return, not SystemExit: the action must never fail
        run_script("detect-addresses")
        out = json.loads(capsys.readouterr().out)
        return out, env, ip_calls, url_calls

    return go


NO_ROUTE = subprocess.CalledProcessError(2, "ip")


def test_public_ipv4_asks_no_service(detect):
    out, env, ip_calls, url_calls = detect({"-4": route4(PUBLIC4)})
    assert url_calls == []
    assert out == {"private_address": PUBLIC4, "public_address": PUBLIC4}
    # Only the IPv4 path is looked up, IPv6 is a fallback
    assert [cmd for cmd, _ in ip_calls] == [["ip", "-4", "route", "get", "1.1.1.1"]]
    assert ip_calls[0][1]["timeout"] == 5
    assert env == [("DETECTED_PRIVATE_IP", PUBLIC4), ("DETECTED_PUBLIC_IP", PUBLIC4)]


def test_nat_takes_first_answer(detect):
    out, env, _, url_calls = detect(
        {"-4": route4(LAN4)},
        {IPIFY4: (PUBLIC4 + "\n").encode(), ICANHAZIP4: PUBLIC4_B.encode()},
    )
    assert out == {"private_address": LAN4, "public_address": PUBLIC4}
    assert url_calls == [(IPIFY4, {"timeout": 5})]
    assert env == [("DETECTED_PRIVATE_IP", LAN4), ("DETECTED_PUBLIC_IP", PUBLIC4)]


@pytest.mark.parametrize("bad", [
    b"10.1.2.3", b"192.168.0.5", b"172.16.4.4", b"100.64.0.1", b"127.0.0.1", b"169.254.1.1",
    b"::1", b"fd00::5", b"not an address",
    b"<html><body>Sign in to the hotspot</body></html>", b"", b"93.184.216.34 extra",
])
def test_nat_ignores_a_bad_answer(detect, bad):
    out, _, _, url_calls = detect({"-4": route4(LAN4)}, {IPIFY4: bad, ICANHAZIP4: PUBLIC4_B.encode()})
    assert out == {"private_address": LAN4, "public_address": PUBLIC4_B}
    assert [url for url, _ in url_calls] == [IPIFY4, ICANHAZIP4]


@pytest.mark.parametrize("error", [
    urllib.error.URLError("no route"),
    TimeoutError("timed out"),
    OSError("reset"),
])
def test_nat_uses_second_service_after_an_error(detect, error):
    out, _, _, url_calls = detect({"-4": route4(LAN4)}, {IPIFY4: error, ICANHAZIP4: PUBLIC4_B.encode()})
    assert out == {"private_address": LAN4, "public_address": PUBLIC4_B}
    assert [url for url, _ in url_calls] == [IPIFY4, ICANHAZIP4]


def test_nat_without_answer_leaves_public_empty(detect):
    # No IPv6 either, so the private address is kept and the public field stays empty
    out, env, _, url_calls = detect(
        {"-4": route4(LAN4), "-6": NO_ROUTE},
        {IPIFY4: OSError("down"), ICANHAZIP4: b"10.0.0.1"},
    )
    assert out == {"private_address": LAN4, "public_address": ""}
    assert [url for url, _ in url_calls] == [IPIFY4, ICANHAZIP4]
    assert env == [("DETECTED_PRIVATE_IP", LAN4), ("DETECTED_PUBLIC_IP", "")]


def test_no_route_at_all_is_empty(detect):
    out, env, ip_calls, url_calls = detect({"-4": NO_ROUTE, "-6": NO_ROUTE})
    assert out == {"private_address": "", "public_address": ""}
    assert env == [("DETECTED_PRIVATE_IP", ""), ("DETECTED_PUBLIC_IP", "")]
    assert [cmd[1] for cmd, _ in ip_calls] == ["-4", "-6"]
    assert url_calls == []


def test_route_output_without_source_is_empty(detect):
    out, _, _, _ = detect({"-4": "unreachable\n", "-6": ""})
    assert out == {"private_address": "", "public_address": ""}


def test_ipv6_used_when_there_is_no_ipv4(detect):
    out, env, ip_calls, url_calls = detect({"-4": NO_ROUTE, "-6": route6(PUBLIC6)})
    assert out == {"private_address": PUBLIC6, "public_address": PUBLIC6}
    assert url_calls == []
    assert [cmd[:2] for cmd, _ in ip_calls] == [["ip", "-4"], ["ip", "-6"]]
    assert env == [("DETECTED_PRIVATE_IP", PUBLIC6), ("DETECTED_PUBLIC_IP", PUBLIC6)]


def test_ipv6_behind_nat_asks_the_ipv6_services(detect):
    out, _, _, url_calls = detect(
        {"-4": NO_ROUTE, "-6": route6("fd12:3456::10")},
        {IPIFY6: b"not an address", ICANHAZIP6: (PUBLIC6 + "\n").encode()},
    )
    assert out == {"private_address": "fd12:3456::10", "public_address": PUBLIC6}
    assert [url for url, _ in url_calls] == [IPIFY6, ICANHAZIP6]


def test_ipv4_wins_when_both_exist(detect):
    out, _, ip_calls, _ = detect({"-4": route4(PUBLIC4), "-6": route6(PUBLIC6)})
    assert out == {"private_address": PUBLIC4, "public_address": PUBLIC4}
    assert len(ip_calls) == 1


def test_ipv4_behind_nat_with_answer_wins_over_ipv6(detect):
    out, _, ip_calls, _ = detect(
        {"-4": route4(LAN4), "-6": route6(PUBLIC6)},
        {IPIFY4: PUBLIC4.encode()},
    )
    assert out == {"private_address": LAN4, "public_address": PUBLIC4}
    assert len(ip_calls) == 1


def test_link_local_ipv4_is_ignored(detect):
    out, _, _, url_calls = detect({"-4": route4("169.254.3.4"), "-6": NO_ROUTE})
    assert out == {"private_address": "", "public_address": ""}
    assert url_calls == []


def test_link_local_ipv6_is_ignored(detect):
    out, env, _, url_calls = detect({"-4": NO_ROUTE, "-6": route6("fe80::1234")})
    assert out == {"private_address": "", "public_address": ""}
    assert url_calls == []
    assert env == [("DETECTED_PRIVATE_IP", ""), ("DETECTED_PUBLIC_IP", "")]


def test_link_local_ipv4_falls_back_to_public_ipv6(detect):
    out, _, _, _ = detect({"-4": route4("169.254.3.4"), "-6": route6(PUBLIC6)})
    assert out == {"private_address": PUBLIC6, "public_address": PUBLIC6}


def test_nat_without_answer_falls_back_to_public_ipv6(detect):
    out, env, _, url_calls = detect(
        {"-4": route4(LAN4), "-6": route6(PUBLIC6)},
        {IPIFY4: OSError("down"), ICANHAZIP4: urllib.error.URLError("down")},
    )
    assert out == {"private_address": PUBLIC6, "public_address": PUBLIC6}
    assert env == [("DETECTED_PRIVATE_IP", PUBLIC6), ("DETECTED_PUBLIC_IP", PUBLIC6)]
    assert [url for url, _ in url_calls] == [IPIFY4, ICANHAZIP4]


def test_nat_without_answer_keeps_ipv4_when_ipv6_has_no_public_address(detect):
    out, env, _, url_calls = detect(
        {"-4": route4(LAN4), "-6": route6("fd12:3456::10")},
        {IPIFY4: OSError("down"), ICANHAZIP4: OSError("down"), IPIFY6: OSError("down"),
         ICANHAZIP6: urllib.error.URLError("down")},
    )
    assert out == {"private_address": LAN4, "public_address": ""}
    assert env == [("DETECTED_PRIVATE_IP", LAN4), ("DETECTED_PUBLIC_IP", "")]
    assert [url for url, _ in url_calls] == [IPIFY4, ICANHAZIP4, IPIFY6, ICANHAZIP6]
