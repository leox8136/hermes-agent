"""Command-carrier behavior contracts for #58742.

Ported onto main's own carrier scan (approval/detection/wrappers.py). Kept: every case the ported
``_bash_exec_payload`` fix and main's carriers satisfy. Left for a follow-up: getopt long-option
abbreviations of env/su/runuser (``env --s=``, ``su --comm``), last-wins repeated ``--command``, and
cases main's floor reads more strictly than this PR did.
"""
import pytest
from approval.detection.patterns import detect_hardline_command

_LONG_CARRIER_PREFIX = "env " + " ".join(f"A{i}=x" for i in range(21))

_CARRIED_HARDLINE_BYPASS = [
    # `+c` is still the command-string flag for bash and dash.
    "bash +c 'halt'",
    "bash +xc 'halt'",
    "sudo -u sh su -c halt",
    "sh -c 'halt'",
    "bash -c 'halt'",
    "dash -c 'halt'",
    "zsh -c 'halt'",
    "ksh -c 'halt'",
    "sh -c 'systemctl poweroff'",
    "bash -c 'shutdown -h now'",
    "sh -c 'rm -rf /'",
    "bash -c 'rm -rf ~'",
    "su -c 'halt'",
    "runuser -c 'halt'",
    "su root -c 'halt'",
    "su --command 'halt' root",
    "su --command='halt' root",
    "su --session-command 'halt' root",
    "su --session-command='halt' root",
    "runuser --command 'halt' root",
    "runuser --command='halt' root",
    "runuser --session-command 'halt' root",
    "runuser --session-command='halt' root",
    "su --command=ha'lt' root",
    "runuser --session-command ha'lt' root",
    "su -c halt -w --command root",
    "runuser -c halt --whitelist-environment --command root",
    "su -c halt -g --command root",
    "runuser -c halt --shell --command root",
    "su -c halt root # --command 'echo safe'",
    "runuser -c halt root # --session-command 'echo safe'",
    "su -c halt root\nprintf safe",
    "runuser -c halt root\nrunuser --command 'echo safe' root",
    'env --split-string="halt"',
    "env --split-string='rm -rf /'",
    "env --split-string halt",
    r'''env -S "sh\_-c\_halt"''',
    "env --b --s halt",
    "env -Shalt",
    "/bin/sh -c 'halt'",
    "sudo sh -c 'halt'",
    "env FOO=1 sh -c 'halt'",
    "env FOO=1 BAR=2 bash -c 'rm -rf /'",
    "sh -c 'sh -c halt'",           # carrier nested in carrier
    "ls; sh -c 'halt'",             # after a separator
    "sh -ec 'halt'",                # clustered short options, -c is last
    "bash -ec 'halt'",
    "dash -ec 'halt'",
    "sh -xc 'rm -rf /'",
    "bash -exc 'rm -rf /'",
    "sh -lc 'halt'",
    "sh -cx 'halt'",                # letters after c are still shell options
    "sh -ce 'halt'",
    "bash -cx 'halt'",
    "bash -ce 'halt'",
    # Shells keep parsing invocation options after seeing c; the first word
    # after the complete option prefix is still the command string.
    "sh -c -x 'halt'",
    "bash -c -e 'rm -rf /'",
    "sh -ce -- 'halt'",
    "bash -c -o nounset 'halt'",
    "su -lc 'halt'",
    # GNU env permits S after no-argument options in a short-option bundle and
    # appends operands after the split string to the resulting argv.
    "env -iS 'halt'",
    "env -viS 'halt'",
    "env -iS 'rm -rf /'",
    "env -iShalt",
    "env -viS/bin/sh -c halt",
    "env -vS/bin/sh -c 'rm -rf /'",
    r"env -S '/bin/sh\_-c\_halt'",
    "env -iC /tmp sh -c halt",
    "env -a custom -S 'sh -c halt'",
    "env --argv0 custom -S 'sh -c halt'",
    # A carrier reached behind wrapper OPTIONS, not just wrapper words and
    # NAME=VALUE assignments. The whole option prefix must be skipped.
    "env -i sh -c 'halt'",
    "env --ignore-environment sh -c 'halt'",
    "env -u FOO sh -c 'halt'",
    "env --unset=FOO sh -c 'halt'",
    "sudo -u root sh -c 'halt'",
    "sudo --user root sh -c 'halt'",
    "sudo -E sh -c 'halt'",
    "sudo -n sh -c 'halt'",
    "sudo -u root -E sh -c 'halt'",
    "sudo -u root sh -c 'rm -rf /'",
    # Wrappers that carry no command of their own but still hide a carrier.
    "nice sh -c 'halt'",
    "nice -n 10 sh -c 'halt'",
    "ionice sh -c 'halt'",
    "stdbuf -oL sh -c 'halt'",
    "timeout 5 sh -c 'halt'",
    "timeout -s KILL 5 sh -c 'halt'",
    "timeout 1.5s sh -c 'halt'",
    "timeout 5 bash -ec 'halt'",
    "doas sh -c 'halt'",
    "doas -u root sh -c 'halt'",
    # Wrappers nested and path-prefixed with options in between.
    "sudo -u root env -i sh -c 'halt'",
    "env -i sudo sh -c 'halt'",
    "/usr/bin/env -i /bin/sh -c 'halt'",
    "/bin/sudo -u root sh -c 'halt'",
    # Options that really do take an operand still reach the carrier after it.
    "ionice -c 2 sh -c 'halt'",
    "ionice -c best-effort sh -c 'halt'",
    "stdbuf -o L sh -c 'halt'",
    "timeout -s KILL 5 sh -c 'halt'",
]

_CARRIED_NOT_A_COMMAND = [
    "sh -c 'echo halt'",
    "bash -c 'git commit -m halt'",
    "sh -c 'systemctl status nginx'",
    "sh -c 'grep -r halt /etc'",
    "bash -c 'ls -la'",
    "env --split-string='echo halt'",
    "env --s='/bin/echo halt'",
    "env --split '/bin/echo halt'",
    '''env --s='$(printf "halt")' ''',
    r"env --unset=$'\U00110000' printf OK",
    "su --command 'echo halt' root",
    "su --session-command='printf halt' root",
    "runuser --command 'echo halt' root",
    "runuser --session-command='printf halt' root",
    "su -- root --command halt",
    "runuser -- root --session-command halt",
    "su --command 'echo safe' --command",
    "runuser --session-command 'echo safe' -c",
    "su -wFOO,chalt root",
    "runuser --whitelist-environment=FOO,chalt root",
    "su -s/bin/sh root",
    # Non-carrier programs whose own `-c` means something else entirely.
    "gcc -c main.c",
    "grep -c halt access.log",
    "env EDITOR=vim git commit",
    "find . -name halt.service",
    "sh -ec 'echo halt'",           # clustered options, benign payload
    "sh -cx 'echo halt'",           # options after c do not become its payload
    "sh -- -c halt",                # option parsing already ended
    "sh /dev/null -c halt",         # script path already selected
    "bash -lc 'ls -la'",
    "env -iS 'echo halt'",
    "env -Svi halt",                # vi is the split-string program
    "env -uS /bin/echo halt",       # S is the operand of -u, not an option
    "env -S/bin/echo halt",
    r"env -S '/bin/echo\_halt'",
    "env -- /bin/echo -iS halt",
    "env /bin/echo -viS halt",
    # Wrapped commands with options, but no carrier or a benign payload, must
    # not be swept up by the option-skipping prefix walk.
    "sudo -u root ls",
    "sudo -u root sh",                # interactive shell, no -c payload
    "timeout 5 curl https://example.com",
    "nice -n 10 make -j4",
    "env -i printenv",
    "env -u FOO make",
    "stdbuf -oL grep halt app.log",
    "sudo -E git push",
    "doas -u root ls",
    "timeout 5 sh -c 'echo halt'",
    "sudo -u root sh -c 'echo halt'",
    # Interpreter carriers run another language rather than a shell command
    # string, so they are the runtime-computed / arbitrary-code class and are
    # deliberately left to the softer guards, not the shell-carrier extractor.
    "python3 -c 'import os; os.system(\"halt\")'",
    "perl -e 'system(\"halt\")'",
    # A no-operand wrapper flag must not consume the wrapper's real program, so
    # its arguments (which merely look like a carrier) are not rescanned. Here
    # `echo` is the program and `sh -c halt` are the words it prints.
    "sudo -E echo sh -c halt",
    "sudo -n echo sh -c halt",
    "sudo -H echo sh -c halt",
    "env -v echo sh -c halt",
    "stdbuf -oL echo sh -c halt",
    # `nice -n` takes a numeric operand, so a non-numeric next token is the
    # program, not the niceness value.
    # `env` must only parse its own option/assignment prefix for `-S` /
    # `--split-string`. After `--` or after the program word, later tokens are
    # data for that program, not an env-carried command string.
    "env -- echo --split-string halt",
    "env echo --split-string halt",
    "env -i echo --split-string halt",
    "env FOO=1 echo --split-string halt",
]


@pytest.mark.parametrize("command", _CARRIED_HARDLINE_BYPASS)
def test_carried_commands_are_blocked(command):
    assert detect_hardline_command(command)[0] is True


@pytest.mark.parametrize("command", _CARRIED_NOT_A_COMMAND)
def test_carried_data_stays_allowed(command):
    assert detect_hardline_command(command)[0] is False
