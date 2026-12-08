import importlib.util
from pathlib import Path

import pytest

FICHIER = Path(__file__).resolve().parent.parent / ".github" / "notes_version.py"
spec = importlib.util.spec_from_file_location("notes_version", FICHIER)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

CHANGELOG = """# Journal
## [Unreleased]
- en cours
## [0.1.2] - 2026-12-10
### Ajouts
- exports
## [0.1.1] - 2026-12-01
- ancien

[0.1.1]: https://exemple.fr/v0.1.1
"""


def test_section_de_la_version():
    assert module.notes("v0.1.2", CHANGELOG, "0.1.2") == "### Ajouts\n- exports\n"
    assert module.notes("v0.1.2-rc1", CHANGELOG, "0.1.2") == "### Ajouts\n- exports\n"
    assert module.notes("v0.1.1", CHANGELOG, "0.1.1") == "- ancien\n"      # sans les liens


def test_unreleased_pour_une_preversion_seulement():
    assert module.notes("v0.2.0-rc1", CHANGELOG, "0.2.0") == "- en cours\n"
    with pytest.raises(ValueError, match="aucune section"):
        module.notes("v0.2.0", CHANGELOG, "0.2.0")


def test_tag_incoherent():
    with pytest.raises(ValueError, match="ne correspond pas"):
        module.notes("v0.1.3", CHANGELOG, "0.1.2")
    with pytest.raises(ValueError, match="tag inattendu"):
        module.notes("version1", CHANGELOG, "0.1.2")
