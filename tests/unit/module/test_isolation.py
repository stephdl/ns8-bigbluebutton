#
# Copyright (C) 2026 Nethesis S.r.l.
# SPDX-License-Identifier: GPL-3.0-or-later
#

"""A call that a test did not fake must fail it, even where the module catches every Exception."""

import os
import socket
import subprocess
import urllib.request

import agent
import pytest


def swallow(call):
    try:
        call()
    except Exception:
        pass


def test_agent_call_not_faked():
    with pytest.raises(pytest.fail.Exception, match="agent call not faked"):
        swallow(lambda: agent.set_env("A", "b"))


def test_unknown_agent_name_not_faked():
    # The stub does not define these, and a plain AttributeError would be swallowed
    with pytest.raises(pytest.fail.Exception, match="agent call not faked"):
        swallow(lambda: agent.unset_env("X"))
    with pytest.raises(pytest.fail.Exception, match="agent call not faked"):
        swallow(lambda: agent.assert_exp(False))
    with pytest.raises(pytest.fail.Exception, match="agent call not faked"):
        swallow(lambda: agent.tasks.run("module/x", "action"))


def test_dunder_names_stay_attribute_errors():
    assert not hasattr(agent, "__wrapped__")
    assert not hasattr(agent.tasks, "__wrapped__")


@pytest.mark.parametrize("call", [
    lambda: subprocess.run(["true"]),
    lambda: subprocess.Popen(["true"]),
    lambda: os.system("true"),
    lambda: urllib.request.urlopen("https://example.org"),
    lambda: socket.socket().connect(("127.0.0.1", 9)),
    lambda: socket.socket().connect_ex(("127.0.0.1", 9)),
    lambda: socket.socket(type=socket.SOCK_DGRAM).sendto(b"x", ("127.0.0.1", 9)),
    lambda: socket.getaddrinfo("localhost", 80),
])
def test_command_not_faked(call):
    with pytest.raises(pytest.fail.Exception, match="command not faked"):
        swallow(call)
