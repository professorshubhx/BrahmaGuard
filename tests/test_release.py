"""Acceptance checks against the installed distribution."""
from importlib.metadata import distribution
from importlib.resources import files

import pytest

from brahmaguard.cli import main


def test_installed_version(capsys):
    dist = distribution("brahmaguard")
    with pytest.raises(SystemExit) as result:
        main(["--version"])
    assert result.value.code == 0
    assert capsys.readouterr().out.strip() == f"brahmaguard {dist.version}"
    assert dist.metadata["License-Expression"] == "MIT"
    assert any(ep.name == "brahmaguard" and ep.group == "console_scripts"
               for ep in dist.entry_points)


def test_installed_resources():
    root = files("brahmaguard")
    assert root.joinpath("templates/assessment.html").is_file()
    assert root.joinpath("adapters/lab.sh").is_file()
