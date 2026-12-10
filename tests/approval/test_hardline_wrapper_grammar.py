"""Wrapper option grammar behind the hardline floor: what the shell runs is what gets checked."""

import pytest

from approval.detection.patterns import detect_hardline_command

_RUNS_THE_VERB = [
    # Command starts discovered out of offset order (an `if` body after a later command).
    "if nice true; nice halt; then true; fi",
    "if nice true; then nice true; fi; nice halt",
    # GNU timeout takes strtod durations.
    "timeout .5 halt",
    "timeout infinity halt",
    "timeout 1e3 halt",
    "timeout -s KILL .5s halt",
    "timeout +5 halt",
    "timeout +.5 halt",
    "timeout -- 5 halt",
    "timeout -s KILL -- 5 halt",
    # A carrier exposed only once its payload is wrapper-peeled.
    "su -c \"xargs su -c 'nice halt'\"",
    "xargs env -S 'nice halt'",
    "xargs env -S halt",
    # env -S inside a short-option bundle still carries the command (`-iS` = -i plus -S).
    "env -iS 'nice' halt",
    "env -vS 'nice' halt",
    "env -iS halt",
    "env -iSnice halt",
    "env -iS '-S halt'",
    "env -S '-S halt'",
    "env -S '-S -S halt'",
    # In `sudo -ul`, `l` is -u's value (the user), not --list.
    "sudo -ul halt",
]

_PRINTS_THE_VERB = [
    # The -I replacement string is attached: `fooI` is its value, `echo` is the program.
    "xargs -IfooI echo halt",
    "xargs -I{} echo halt",
    # The env -S split string is the program; following words are its arguments.
    "env -S 'echo' halt",
    "env -S echo halt",
    "env -S'echo' halt",
    "env --split-string='echo' halt",
    "env -iS echo halt",
    "env -S '-S echo' halt",
    "timeout -- 5 echo halt",
    "timeout -- echo halt",  # `echo` is not a duration: timeout errors out
]


@pytest.mark.parametrize("command", _RUNS_THE_VERB)
def test_verb_behind_wrapper_grammar_blocked(command):
    assert detect_hardline_command(command)[0]


@pytest.mark.parametrize("command", _PRINTS_THE_VERB)
def test_wrapper_argument_data_not_blocked(command):
    assert not detect_hardline_command(command)[0]
