import pytest
from approval.detection.patterns import detect_hardline_command

_WRAPPER_PATH_BYPASS = [
    "nice -n -10 halt",
    # shutdown / halt family behind a wrapper or a path
    "nice halt",
    "command halt",
    "command shutdown -h now",
    "command systemctl poweroff",
    "ionice poweroff",
    "nice init 0",
    "command telinit 0",
    "timeout 5 halt",
    "nice -n 10 halt",
    "nice -10 halt",
    "timeout -k 5s 10 halt",
    "/bin/halt",
    "/sbin/shutdown -h now",
    "/usr/bin/systemctl poweroff",
    "./halt",
    # root / protected / home wipe behind a wrapper or a path
    "command rm -rf /",
    "nice rm -rf /",
    "ionice rm -rf /",
    "stdbuf -oL rm -rf /",
    "timeout 5 rm -rf /",
    "/bin/rm -rf /",
    "/usr/bin/rm -rf /",
    "./rm -rf /",
    "command rm -rf /etc",
    "nice rm -rf ~",
    'nice rm -rf "/"',
    # Wrapper flags whose operand is non-numeric command metadata (a signal
    # name, an ionice class, a stdbuf mode) must be consumed too, so the verb
    # after them still anchors. Consuming only flags and digit-leading operands
    # left these outside the floor.
    "timeout -s KILL 5 halt",
    "timeout --signal KILL 5 halt",
    "ionice -c best-effort rm -rf /",
    "stdbuf -o L rm -rf /",
    "env FOO=1 timeout --signal KILL 5 rm -rf /",
    # sudo/env/doas are wrappers too, and their OPTIONS (not just env
    # assignments and sudo flags-without-operands) must be consumed so the verb
    # after them still anchors. `env -i halt` and `sudo -u root halt` were
    # left outside the floor by the narrower per-wrapper handling.
    "env -i halt",
    "env --ignore-environment halt",
    "env -u FOO halt",
    "env -i systemctl poweroff",
    "env --unset=FOO rm -rf /",
    "sudo -u root halt",
    "sudo -u root rm -rf /",
    # Operand-taking flags whose operand is case-distinct from a no-operand
    # sibling: `sudo -h host` (lowercase) vs `sudo -H` (uppercase, no operand).
    # Matching options case-insensitively would drop one side of this pair.
    "sudo -h host halt",
    "sudo --host host halt",
    "doas halt",
    "doas -u root rm -rf /",
    # A path to the WRAPPER executable (not just to the verb) must be consumed
    # too, so `/usr/bin/nice halt` anchors like `nice halt` does. The path
    # prefix previously applied only in front of the final verb.
    "/usr/bin/nice halt",
    "/usr/bin/timeout 5 halt",
    "/usr/bin/env -i halt",
    "/usr/bin/sudo -u root halt",
    "/usr/bin/env --unset=FOO rm -rf /",
    "/bin/nice rm -rf /",
    "./env -i halt",
    "../bin/env -i halt",
    # A slash-containing RELATIVE path names the same executable as its absolute
    # form (identical after `cd /`), so a relative path whose first segment is a
    # bare name (no leading `/`, `./`, or `../`) must be consumed too. These
    # slipped the anchor while the shell still ran the system binary.
    "usr/bin/env -i halt",
    "usr/bin/nice halt",
    "bin/halt",
    "bin/rm -rf /",
    "sbin/shutdown -h now",
    "usr/bin/systemctl poweroff",
    "cd / && usr/bin/env -i halt",
    "cd / && bin/rm -rf /",
    "C:/Windows/System32/shutdown.exe /s",
    "$HOME/bin/halt",
    # `sudo -k cmd` still runs cmd (only -K / -l / -v take no command).
    "nice sudo -k halt",
    "sudo -k nice halt",
]

_WRAPPER_PREFIX_NOT_A_HARDLINE = [
    "nice grep halt log.txt",
    "timeout 5 echo halt",
    "nice -n 10 grep halt file",
    "command grep halt",
    "command ls",
    "nice make -j4",
    "timeout 30 pytest tests/",
    "ionice -c3 cp big.iso /mnt/backup/",
    "echo /bin/halt",
    "nice rm -rf ./build",
    "timeout 5 rm -rf /tmp/scratch",
    # A flag operand must not be mistaken for the command: the benign command
    # after an operand-taking flag stays runnable.
    "ionice -c best-effort tar -cf out.tar /etc",
    "timeout -s KILL 5 echo halt",
    "nice -n 10 grep -c halt file",
    # sudo/env/doas options and assignments in front of a benign command stay
    # runnable, and a non-destructive systemctl verb after a wrapper option is
    # not on the floor.
    "sudo apt update",
    "env EDITOR=vim git commit",
    "env -i make",
    "sudo -u deploy systemctl status nginx",
    "doas -u deploy ls",
    # A path to a NON-wrapper program is not a wrapper prefix, and a path that
    # merely contains a trigger word is not the verb at command position.
    "/usr/bin/grep halt file",
    "/usr/local/bin/my-halt-log --tail",
    "/home/user/nice-tool halt-helper",
    # A slash-containing relative path to a NON-wrapper program, or a relative
    # path that merely contains a trigger word, is not the verb at command
    # position and stays runnable.
    "usr/bin/grep halt file",
    "usr/local/bin/my-halt-log --tail",
    "git log origin/halt-branch",
    # No-operand wrapper flags must never swallow the real program as their
    # "operand" and re-anchor its arguments as a command. These all blocked
    # when the anchor regex treated every wrapper option as maybe-consuming an
    # operand. `sudo -H` is a no-operand flag (set HOME) while `sudo -h` takes
    # a host operand, so option matching has to be case-sensitive.
    "env -i echo halt",
    "sudo -n echo halt",
    "doas -n echo halt",
    "timeout --foreground echo halt",
    "env -i echo rm -rf /",
    "nice -n echo halt",
    "sudo -E echo rm -rf /",
    "sudo -H echo halt",
    "timeout --preserve-status echo halt",
    # A path built from a $(...) substitution is an argument, not a path to the verb.
    "ls $(pwd)/halt",
    'ls "$(pwd)"/halt',
    "mkdir -p $(pwd)/poweroff",
    "cat $(pwd)/halt.log",
    "echo hi > $(pwd)/halt.txt",
    "$CATALINA_HOME/bin/shutdown.sh",
    # A script whose name only starts with the verb is not the verb.
    "./bin/shutdown.sh",
    "docker/halt-workers.sh",
]

@pytest.mark.parametrize("command", _WRAPPER_PATH_BYPASS)
def test_wrapper_commands_blocked(command):
    assert detect_hardline_command(command)[0]

@pytest.mark.parametrize("command", _WRAPPER_PREFIX_NOT_A_HARDLINE)
def test_wrapper_data_allowed(command):
    assert not detect_hardline_command(command)[0]
