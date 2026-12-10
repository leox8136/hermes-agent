"""Hardline floor: command-position projections beyond the bare verb (#58642, #71995, #65391, #58736).

The floor must see a verb the shell will run even when it sits behind an exec wrapper, is spelled by
path, or is a literal command string handed to env -S / su -c / runuser -c. Commands that only NAME the
verb (lookup modes, echoed strings, argv data) must stay off the floor.
"""

import pytest

from approval.detection.patterns import detect_hardline_command

_R = "r" + "m"

_BLOCKED = [
    # Literal command strings run by a carrier (#58736).
    "env --split-string='halt'",
    "env -Shalt",
    "env -S 'nice halt'",
    "su -c 'halt'",
    "su root -c halt",
    "su -l -c 'nice halt'",
    "su --command=halt",
    "runuser -c 'halt'",
    "runuser -u root -c 'systemctl poweroff'",
    "sudo env -S halt",
    f"su -c '{_R} -rf /'",
    # Wrappers inside an already-scanned shell -c payload are peeled too.
    "sh -c 'sudo halt'",
    "bash -c 'nice -n 5 halt'",
    "sh -c \"su -c 'halt'\"",
    # Quote/escape-spelled wrappers and leading assignments do not hide the verb.
    "n\\ice halt",
    "'nice' halt",
    "X=1 nice halt",
    "xargs halt",
    "xargs -n1 halt",
    # A quoted verb behind a wrapper or separator is dequoted like the bare `"halt"`.
    'nice "halt"',
    "timeout 5 'halt'",
    "nice 'ha'lt",
    'command "shutdown" -h now',
    f'nice "{_R}" -rf /',
    "su -c 'nice \"halt\"'",
    "sh -c 'nice \"halt\"'",
    'ls; "halt"',
    'ls && sudo "halt"',
    # The busybox/toybox applet (argv[1]) is a command word too.
    'busybox "halt"',
    "toybox 'halt'",
    '/bin/busybox "halt"',
    'nice busybox "halt"',
    "su -c 'busybox \"halt\"'",
    # Payloads carried behind a peeled wrapper (xargs sh -c) are scanned.
    "xargs sh -c 'nice halt'",
    "xargs -n1 sh -c 'nice halt'",
    "xargs sh -c '\"halt\"'",
    "xargs su -c 'nice halt'",
]

_ALLOWED = [
    "su -c 'echo halt'",
    "su -s /bin/sh -c 'echo hi'",
    "runuser -u deploy -- ls",
    "env -S 'echo halt'",
    "command -v halt",
    "command -V shutdown",
    "command -pv halt",
    "ionice -p 1 halt",
    "sh -c 'echo nice halt'",
    "nice -n 5 -- echo halt",
    'nice "echo" halt',
    'command -v "halt"',
    'git commit -m "x; halt"',
    "su -c 'nice \"echo\" halt'",
    "busybox --help halt",
    "busybox --install",
    "xargs sh -c 'echo nice halt'",
]


@pytest.mark.parametrize("command", _BLOCKED)
def test_carried_and_wrapped_verbs_hit_the_floor(command):
    assert detect_hardline_command(command)[0], command


@pytest.mark.parametrize("command", _ALLOWED)
def test_named_but_not_run_verbs_stay_off_the_floor(command):
    assert not detect_hardline_command(command)[0], command


@pytest.mark.parametrize("command", ["nice halt", "/sbin/shutdown -h now", "su -c halt"])
def test_wrapped_verb_is_blocked_end_to_end_under_yolo(command, monkeypatch):
    from approval.gate import check_all_command_guards, disable_session_yolo
    from approval.context import reset_current_session_key, set_current_session_key

    for name in ("HERMES_INTERACTIVE", "HERMES_GATEWAY_SESSION", "HERMES_CRON_SESSION", "HERMES_EXEC_ASK"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("HERMES_YOLO_MODE", "1")
    token = set_current_session_key("hardline_carrier_test")
    try:
        result = check_all_command_guards(command, "local")
    finally:
        disable_session_yolo("hardline_carrier_test")
        reset_current_session_key(token)
    assert result["approved"] is False
    assert result.get("hardline") is True
