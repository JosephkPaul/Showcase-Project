"""The jobs need Databricks and cannot run here. But every setting they read must exist."""

import ast
from pathlib import Path

import pytest
import yaml

SERVICE = Path(__file__).parents[1]
BUNDLE = yaml.safe_load((SERVICE / "../../data/resources/agents.yml").read_text())
JOBS = BUNDLE["resources"]["jobs"]


def settings(script: Path) -> set[str]:
    """The names after `add_argument`, such as at_once for "--at-once"."""
    return {
        call.args[0].value.removeprefix("--").replace("-", "_")
        for call in ast.walk(ast.parse(script.read_text()))
        if isinstance(call, ast.Call) and getattr(call.func, "attr", "") == "add_argument"
    }


def used(script: Path) -> set[str]:
    return {
        node.attr
        for node in ast.walk(ast.parse(script.read_text()))
        if isinstance(node, ast.Attribute) and getattr(node.value, "id", "") == "options"
    }


@pytest.mark.parametrize("name", JOBS)
def test_a_job_only_uses_settings_that_exist(name):
    [task] = JOBS[name]["tasks"]
    script = SERVICE / Path(task["spark_python_task"]["python_file"]).name
    known = settings(script)
    if "options_for_all" in script.read_text():
        known |= settings(SERVICE / "compare.py")
    given = {
        parameter.partition("=")[0].removeprefix("--").replace("-", "_")
        for parameter in task["spark_python_task"]["parameters"]
        if parameter.startswith("--")
    }

    assert used(script) | given <= known
