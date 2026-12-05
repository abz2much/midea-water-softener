"""The test harness: Home Assistant's own pytest-homeassistant, at one exact release.

pytest-homeassistant-custom-component (PHACC) is retired and stops at Home
Assistant 2026.10.4, so a suite on it never runs a newer Home Assistant.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).parents[1]
OLD_HARNESS = "pytest-homeassistant-custom-component"
OLD_MODULE = "pytest_homeassistant_custom_component"


def _requirements() -> list[str]:
    lines = (ROOT / "requirements_test.txt").read_text().splitlines()
    return [line.split("#", 1)[0].strip() for line in lines if line.split("#", 1)[0].strip()]


def test_the_tests_pin_one_exact_pytest_homeassistant_release():
    pins = [line for line in _requirements() if line.startswith("pytest-homeassistant==")]
    assert len(pins) == 1, f"expected one pytest-homeassistant pin, found {pins}"
    assert re.fullmatch(r"pytest-homeassistant==\d+\.\d+\.\d+", pins[0]), (
        f"{pins[0]} is not an exact release"
    )


def test_the_retired_harness_is_not_installed():
    # Its fixtures overlap pytest-homeassistant's.
    assert not [line for line in _requirements() if line.startswith(OLD_HARNESS)]


def test_no_test_imports_the_retired_harness():
    offenders = [
        path.name
        for path in (ROOT / "tests").glob("*.py")
        if path.name != Path(__file__).name and OLD_MODULE in path.read_text()
    ]
    assert offenders == []


# The minimum Home Assistant in hacs.json is one CI tests.
MINIMUM = json.loads((ROOT / "hacs.json").read_text())["homeassistant"]


def test_ci_runs_the_tests_on_the_minimum_home_assistant():
    workflow = (ROOT / ".github" / "workflows" / "ci.yml").read_text()
    assert f"pytest-homeassistant=={MINIMUM}" in workflow, (
        f"no CI job tests the minimum Home Assistant {MINIMUM} from hacs.json"
    )


def test_the_minimum_is_one_pytest_homeassistant_exists_for():
    # pytest-homeassistant starts at 2026.11.0; anything older would need PHACC.
    assert tuple(int(part) for part in MINIMUM.split(".")) >= (2026, 11, 0)


def test_the_readme_states_the_minimum():
    major_minor = ".".join(MINIMUM.split(".")[:2])
    assert f"Home Assistant {major_minor} or newer" in (ROOT / "README.md").read_text()
