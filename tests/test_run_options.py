"""Tests of hil_host/core/run_options.py: the file, the values and the environment of a run.

No board, no Textual. Every file of these tests is written in tmp_path, with
options and colours made up for the tests:
  - the options file and the file of the values of a choice, and the error
    that names the faulty field, also for a file that is not UTF-8, a type
    or a values_from key that is not a text;
  - the values kept or refused for each type, aliases and case included, and
    an int of thousands of digits;
  - the environment of a run: a default value is not sent, and initial()
    takes the values of the environment of the TUI when they are valid.

Not tested here: the Options window (tests/test_ui_options.py), the
environment that reaches pytest (tests/test_runner.py), and that no code of
hil-host names an option (tests/test_isolation.py). That the tests of a
project read each of its options is a test of that project.

Version: 1.1
Date: 30/11/2026
Author: Z. BEN-AKKA
History:
  1.0  23/11/2026  Initial version.
  1.1  30/11/2026  Moved from stm32f7508-dk-baremetal tests/host/tui/tests/test_run_options.py, version 1.0.
"""

from pathlib import Path

import pytest

from hil_host.core.run_options import OptionsError, ValueRefused, load

COLORS = """\
colors:
  black: {rgb565: "0x0000", aliases: [noir]}
  red: {rgb565: "0xF800", aliases: [rouge]}
  cyan: {rgb565: "0x07FF", aliases: []}
"""
GOOD = """\
schema_version: 1
options:
  FAKE_OPERATOR: {type: bool, label: Operator, help: Runs more tests.}
  FAKE_COLOUR:
    type: choice
    label: Colour
    help: Colour of the test.
    values_from: {file: colors.yaml, key: colors}
    other: {pattern: "0x[0-9A-F]{4}", hint: "0x and 4 digits"}
    default: black
  FAKE_SEED: {type: int, label: Seed, help: Replays a run., min: 0, max: 99}
"""
NOT_UTF8 = b"\xff\xfe: 1\n"


def write(folder: Path, text: str, colors: str = COLORS) -> Path:
    (folder / "colors.yaml").write_text(colors, encoding="utf-8")
    path = folder / "run_options.yaml"
    path.write_text(text, encoding="utf-8")
    return path


def refused(path: Path) -> str:
    """The message of the OptionsError."""
    with pytest.raises(OptionsError) as failure:
        load(path)
    return str(failure.value)


@pytest.fixture
def options(tmp_path):
    return load(write(tmp_path, GOOD))


# File

def test_load(options):
    assert [option.name for option in options.options] == ["FAKE_OPERATOR", "FAKE_COLOUR", "FAKE_SEED"]
    assert [option.type for option in options.options] == ["bool", "choice", "int"]
    assert options.defaults() == {"FAKE_OPERATOR": False, "FAKE_COLOUR": "black", "FAKE_SEED": ""}
    operator, colour, seed = options.options
    assert (operator.label, operator.help) == ("Operator", "Runs more tests.")
    assert colour.choices == (("black", ("noir",)), ("red", ("rouge",)), ("cyan", ()))
    assert (colour.pattern, colour.hint) == ("0x[0-9A-F]{4}", "0x and 4 digits")
    assert (seed.low, seed.high) == (0, 99)


def test_choice_without_other(tmp_path):
    colour = load(write(tmp_path, GOOD.replace('    other: {pattern: "0x[0-9A-F]{4}", hint: "0x and 4 digits"}\n',
                                               ""))).options[1]
    assert (colour.pattern, colour.hint) == ("", "")
    for value in ("0xF800", ""):
        with pytest.raises(ValueRefused) as failure:
            colour.check(value)
        assert failure.value.message == "one of black, red, cyan"


BAD = {
    "missing-field": (GOOD.replace("label: Operator, ", ""), "FAKE_OPERATOR: missing fields ['label']"),
    "unknown-field": (GOOD.replace("max: 99", "max: 99, step: 2"), "FAKE_SEED: unknown fields ['step'] for type int"),
    "unknown-fields-of-two-types": (GOOD.replace("max: 99", "max: 99, 1: x, step: 2"),
                                    "FAKE_SEED: unknown fields ['1', 'step'] for type int"),
    "type": (GOOD.replace("type: int", "type: float"), "FAKE_SEED.type: must be one of bool, choice, int"),
    "name": (GOOD.replace("FAKE_SEED", "fake seed"), "fake seed: invalid variable name"),
    "not-a-mapping-entry": (GOOD.replace("{type: bool, label: Operator, help: Runs more tests.}", "bool"),
                            "FAKE_OPERATOR: not a mapping"),
    "label": (GOOD.replace("label: Operator", "label: 5"), "FAKE_OPERATOR.label: must be a non-empty string"),
    "help": (GOOD.replace("help: Runs more tests.", "help: ''"), "FAKE_OPERATOR.help: must be a non-empty string"),
    "range": (GOOD.replace("min: 0", "min: 100"), "FAKE_SEED: min and max must be whole numbers, 0 <= min <= max"),
    "negative": (GOOD.replace("min: 0", "min: -1"), "FAKE_SEED: min and max must be whole numbers, 0 <= min <= max"),
    "boolean-bound": (GOOD.replace("min: 0", "min: false"),
                      "FAKE_SEED: min and max must be whole numbers, 0 <= min <= max"),
    "default": (GOOD.replace("default: black", "default: pink"), "FAKE_COLOUR.default: must be one of the values"),
    "default-alias": (GOOD.replace("default: black", "default: noir"), "FAKE_COLOUR.default: must be one of the values"),
    "pattern": (GOOD.replace("{4}", "{4}["), "FAKE_COLOUR.other.pattern: "),
    "other": (GOOD.replace(', hint: "0x and 4 digits"', ""), "FAKE_COLOUR.other: must be {pattern, hint}"),
    "empty-hint": (GOOD.replace('hint: "0x and 4 digits"', 'hint: ""'),
                   "FAKE_COLOUR.other: pattern and hint must be non-empty strings"),
    "values-elsewhere": (GOOD.replace("file: colors.yaml", "file: ../colors.yaml"),
                         "FAKE_COLOUR.values_from.file: must be a file name of the folder of the options file"),
    "values-not-file-key": (GOOD.replace("{file: colors.yaml, key: colors}", "[colors.yaml]"),
                            "FAKE_COLOUR.values_from: must be {file, key}"),
    "values-extra-key": (GOOD.replace("key: colors}", "key: colors, sort: true}"),
                         "FAKE_COLOUR.values_from: must be {file, key}"),
    "values-key": (GOOD.replace("key: colors", "key: tints"),
                   "FAKE_COLOUR.values_from: tints of colors.yaml must be a non-empty mapping"),
    "no-options": ("schema_version: 1\noptions: {}\n", "run_options.yaml: options must be a non-empty mapping"),
    "version": (GOOD.replace("schema_version: 1", "schema_version: 2"), "run_options.yaml: schema_version must be 1"),
    "top-key": (GOOD + "extra: 1\n", "run_options.yaml: unknown keys ['extra']"),
    "top-keys-of-two-types": (GOOD + "1: x\nextra: 1\n", "run_options.yaml: unknown keys ['1', 'extra']"),
    "not-a-mapping": ("- 1\n", "run_options.yaml: not a mapping"),
}


@pytest.mark.parametrize("text, message", BAD.values(), ids=BAD)
def test_bad_file_names_the_field(tmp_path, text, message):
    found = refused(write(tmp_path, text))
    assert found == message or (message.endswith(": ") and found.startswith(message))


def test_not_yaml(tmp_path):
    path = write(tmp_path, "options: [")
    assert refused(path).startswith(f"{path}: ")


def test_missing_file(tmp_path):
    path = tmp_path / "nothing.yaml"
    assert refused(path).startswith(f"{path}: ")


def test_missing_values_file(tmp_path):
    path = write(tmp_path, GOOD.replace("file: colors.yaml", "file: missing.yaml"))
    assert refused(path).startswith(f"FAKE_COLOUR.values_from: {tmp_path / 'missing.yaml'}: ")


@pytest.mark.parametrize("colors, message", [
    (COLORS.replace("[rouge]", "[Noir]"), "Noir of colors.yaml is defined twice"),
    (COLORS.replace("[rouge]", "[1]"), "red of colors.yaml: the value and its aliases must be texts"),
    (COLORS.replace("[rouge]", "rouge"), "red of colors.yaml: the value and its aliases must be texts"),
    ("- a\n", "colors.yaml: not a mapping"),
    ("colors: {}\n", "colors of colors.yaml must be a non-empty mapping"),
], ids=["twice", "number", "not-a-list", "list", "empty"])
def test_bad_values_file(tmp_path, colors, message):
    assert refused(write(tmp_path, GOOD, colors)) == f"FAKE_COLOUR.values_from: {message}"


# Files that once ended in a Python error

def test_options_file_not_utf8(tmp_path):
    path = tmp_path / "run_options.yaml"
    path.write_bytes(NOT_UTF8)
    message = refused(path)
    assert message.startswith(f"{path}: ") and "utf-8" in message


def test_values_file_not_utf8(tmp_path):
    path = write(tmp_path, GOOD)
    (tmp_path / "colors.yaml").write_bytes(NOT_UTF8)
    message = refused(path)
    assert message.startswith(f"FAKE_COLOUR.values_from: {tmp_path / 'colors.yaml'}: ") and "utf-8" in message


@pytest.mark.parametrize("kind", ["[int]", "{int: 1}"], ids=["list", "mapping"])
def test_type_not_a_text(tmp_path, kind):
    assert refused(write(tmp_path, GOOD.replace("type: int", f"type: {kind}"))) == (
        "FAKE_SEED.type: must be one of bool, choice, int")


@pytest.mark.parametrize("source, message", [
    ("{file: colors.yaml, key: [colors]}", "FAKE_COLOUR.values_from.key: must be a non-empty text"),
    ("{file: colors.yaml, key: ''}", "FAKE_COLOUR.values_from.key: must be a non-empty text"),
    ("{file: '', key: colors}", "FAKE_COLOUR.values_from.file: must be a file name of the folder of the options file"),
], ids=["key-list", "key-empty", "file-empty"])
def test_values_from_not_a_text(tmp_path, source, message):
    assert refused(write(tmp_path, GOOD.replace("{file: colors.yaml, key: colors}", source))) == message


# Values

@pytest.mark.parametrize("value, kept", [("red", "red"), ("ROUGE", "red"), (" noir ", "black"), ("Cyan", "cyan"),
                                         ("0xF800", "0xF800")])
def test_choice_kept(options, value, kept):
    assert options.options[1].check(value) == kept


@pytest.mark.parametrize("value", ["", "pink", "0xF80", "F800", "0xF8000", "0xf800"])
def test_choice_refused(options, value):
    with pytest.raises(ValueRefused) as failure:
        options.options[1].check(value)
    assert failure.value.name == "FAKE_COLOUR"
    assert failure.value.message == "one of black, red, cyan, or 0x and 4 digits"
    assert str(failure.value) == "FAKE_COLOUR: one of black, red, cyan, or 0x and 4 digits"


@pytest.mark.parametrize("value, kept", [("", ""), ("0", "0"), ("99", "99"), (" 42 ", "42"), (7, "7")])
def test_int_kept(options, value, kept):
    assert options.options[2].check(value) == kept


@pytest.mark.parametrize("value", ["100", "-1", "07", "1.5", "x", "²", "1" * 5000, "0" * 3],
                         ids=["above", "negative", "leading-zero", "decimal", "letter", "superscript", "5000-digits",
                              "zeros"])
def test_int_refused(options, value):
    with pytest.raises(ValueRefused) as failure:
        options.options[2].check(value)
    assert failure.value.message == "a whole number from 0 to 99, or nothing"


@pytest.mark.parametrize("value, kept", [(True, True), (False, False), ("x", True), ("", False)])
def test_bool_kept(options, value, kept):
    assert options.options[0].check(value) is kept


# Environment

def test_defaults_are_not_sent(options):
    assert options.environment(options.defaults()) == dict.fromkeys(options.defaults())
    assert options.environment({}) == dict.fromkeys(options.defaults())
    assert options.text(options.defaults()) == ""


def test_chosen_values_are_sent(options):
    values = {"FAKE_OPERATOR": True, "FAKE_COLOUR": "rouge", "FAKE_SEED": "42"}
    assert options.environment(values) == {"FAKE_OPERATOR": "1", "FAKE_COLOUR": "red", "FAKE_SEED": "42"}
    assert options.text(values) == "FAKE_OPERATOR=1 FAKE_COLOUR=red FAKE_SEED=42"


def test_empty_option_is_not_sent(options):
    assert options.environment({"FAKE_OPERATOR": True, "FAKE_COLOUR": "noir", "FAKE_SEED": ""}) == {
        "FAKE_OPERATOR": "1", "FAKE_COLOUR": None, "FAKE_SEED": None}


def test_unknown_names_are_not_sent(options):
    assert options.environment({"OTHER": "x"}) == dict.fromkeys(options.defaults())


@pytest.mark.parametrize("values", [{"FAKE_COLOUR": "pink"}, {"FAKE_SEED": "1" * 5000}], ids=["choice", "long-int"])
def test_environment_refuses_a_bad_value(options, values):
    with pytest.raises(ValueRefused) as failure:
        options.environment(values)
    assert failure.value.name in values


def test_initial_values_come_from_the_environment(options):
    environ = {"FAKE_OPERATOR": "1", "FAKE_COLOUR": "Rouge", "FAKE_SEED": "7", "OTHER": "x"}
    assert options.initial(environ) == {"FAKE_OPERATOR": True, "FAKE_COLOUR": "red", "FAKE_SEED": "7"}


@pytest.mark.parametrize("environ", [
    {"FAKE_OPERATOR": "0", "FAKE_COLOUR": "pink", "FAKE_SEED": "-1"},
    {"FAKE_OPERATOR": "yes", "FAKE_SEED": "1" * 5000},
    {},
], ids=["bad-values", "long-int", "empty"])
def test_initial_ignores_bad_values(options, environ):
    assert options.initial(environ) == options.defaults()


def test_initial_keeps_the_default_of_an_absent_variable(tmp_path):
    options = load(write(tmp_path, GOOD.replace('pattern: "0x[0-9A-F]{4}"', 'pattern: "[0-9]*"')))
    assert options.options[1].check("") == ""  # The pattern accepts an empty text
    assert options.initial({}) == options.defaults()
