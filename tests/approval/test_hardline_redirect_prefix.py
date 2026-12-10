"""Hardline floor: a leading redirection, an abbreviated sudo long option or Git Bash's ``rm.exe``
does not move the verb off the command position (#155258 review, cases from #82830)."""
import pytest

from approval.detection.patterns import detect_hardline_command

_BLOCKED = [
    # The shell applies a redirection before the first word and runs the next one.
    "2>/dev/null halt",
    "</dev/null shutdown -h now",
    "&>/dev/null /sbin/halt",
    "2>&1 halt",
    ">>/tmp/log halt",
    "ls && >/dev/null halt",
    "X=1 2>/dev/null halt",
    # ... also between a wrapper and its program, and between wrapper options.
    "nice 2>/dev/null halt",
    "sudo 2>/dev/null halt",
    "2>/dev/null nice -n 5 halt",
    # sudo parses long options with getopt_long: any unambiguous prefix names the option.
    "sudo --use root /sbin/shutdown",
    "sudo --chd /tmp /sbin/shutdown",
    "sudo --us root rm -rf /etc",
    "sudo --auth=x halt",
    # sudo's other valued short options.
    "sudo -a type /sbin/shutdown",
    "sudo -r role -t type halt",
    # Git Bash runs `rm.exe` as `rm`.
    "rm.exe -rf /",
    "C:/Git/usr/bin/rm.exe -rf /",
    "./rm.exe -rf /etc",
]

_ALLOWED = [
    # A redirection after the command name is an argument position, not the verb.
    "echo 2>/dev/null halt",
    "2>/dev/null echo halt",
    "2>&1 grep halt log",
    "ls 2>halt.log",
    ">halt",
    "echo hi >halt",
    "<<<halt cat",
    "cat <(echo halt)",
    # `--ch` is ambiguous (--chdir / --chroot), so sudo refuses it.
    "sudo --ch /tmp halt",
    "rm.exe -rf ./build",
    "echo rm.exe -rf /",
]


@pytest.mark.parametrize("command", _BLOCKED)
def test_verb_behind_redirect_or_prefix_is_hardline(command):
    assert detect_hardline_command(command)[0], command


@pytest.mark.parametrize("command", _ALLOWED)
def test_redirect_targets_and_arguments_stay_off_the_floor(command):
    assert detect_hardline_command(command) == (False, None)
