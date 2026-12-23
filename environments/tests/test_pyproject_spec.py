# Copyright (c) 2025-2026 Datalayer, Inc.
#
# BSD 3-Clause License

"""The spec pyproject_spec.py writes is YAML whatever the title and check hold."""

import shlex
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pyproject_spec  # noqa: E402

PYPROJECT = '[project]\nname = "demo"\ndependencies = ["pandas"]\n'
LOCK = 'version = 1\n\n[[package]]\nname = "pandas"\n'


def spec(title="A title", check="import pandas"):
    text = pyproject_spec.render("pyproject", "demo", title, check, PYPROJECT, LOCK)
    return yaml.safe_load(text)


def command(document):
    (line,) = document["spec"]["commands"]["postInstall"]
    return line


def test_a_check_with_a_colon_and_quotes_stays_one_command():
    check = 'print("status: ready"); print(\'it\\\'s: fine\')'
    line = command(spec(check=check))
    assert isinstance(line, str)
    # What a shell hands to python is the check, character for character.
    assert shlex.split(line) == ["python", "-c", check]


def test_a_check_of_several_lines():
    check = 'import pandas\nprint("rows: 3")'
    assert shlex.split(command(spec(check=check))) == ["python", "-c", check]


def test_a_title_with_a_colon_and_quotes_stays_a_string():
    for title in ("Analysis: customers", 'The "big" one: #1', "Été: données"):
        assert spec(title=title)["metadata"]["title"] == title


def test_the_files_are_carried_whole():
    source = spec()["spec"]["build"]["dependencyFile"]
    assert source["content"] == PYPROJECT
    assert source["lockContent"].rstrip("\n") == LOCK.rstrip("\n")


def test_the_default_spec_reads_as_before():
    document = spec(title="From a pyproject.toml and its uv.lock")
    assert document["metadata"] == {"name": "demo", "title": "From a pyproject.toml and its uv.lock"}
    assert document["kind"] == "Environment"
