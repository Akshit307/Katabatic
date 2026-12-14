"""Tests for .github/scripts/release_notes.py (release pipeline, stage 3)."""

import importlib.util
from pathlib import Path

import pytest

_SCRIPT = (
    Path(__file__).resolve().parents[1] / ".github" / "scripts" / "release_notes.py"
)
_spec = importlib.util.spec_from_file_location("release_notes", _SCRIPT)
release_notes = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(release_notes)

CHANGELOG = """# Changelog

## [Unreleased]

### Added
- Something not yet released.

## [1.2.0] - 2026-12-20

### Added
- Release pipeline.

### Fixed
- A bug.

## [1.1.0] - 2026-09-26

### Added
- TVAE-GAN promoted.
"""


def test_final_release_uses_its_own_section():
    notes = release_notes.build_notes("1.2.0", CHANGELOG, [])
    assert notes.startswith("# katabatic 1.2.0\n")
    assert "- Release pipeline." in notes
    assert "- A bug." in notes
    assert "TVAE-GAN" not in notes
    assert 'pip install "katabatic==1.2.0"' in notes
    assert "test.pypi.org" not in notes


def test_release_candidate_uses_base_version_section():
    notes = release_notes.build_notes("1.2.0rc1", CHANGELOG, [])
    assert "Release candidate for 1.2.0" in notes
    assert "- Release pipeline." in notes
    assert "Changes listed under [1.2.0]" in notes
    assert "--index-url https://test.pypi.org/simple/" in notes


def test_release_candidate_falls_back_to_unreleased():
    notes = release_notes.build_notes("1.3.0rc1", CHANGELOG, [])
    assert "- Something not yet released." in notes
    assert "Changes listed under [Unreleased]" in notes


def test_release_candidate_without_any_entry_still_builds():
    notes = release_notes.build_notes("2.0.0rc1", "# Changelog\n", [])
    assert "No CHANGELOG entry yet" in notes


def test_final_release_without_entry_fails():
    with pytest.raises(release_notes.ReleaseNotesError, match=r"no entry for 1\.3\.0"):
        release_notes.build_notes("1.3.0", CHANGELOG, [])


def test_final_release_with_empty_section_fails():
    changelog = "## [1.3.0] - 2026-12-20\n\n## [1.2.0] - 2026-12-01\n- x\n"
    with pytest.raises(release_notes.ReleaseNotesError):
        release_notes.build_notes("1.3.0", changelog, [])


def test_verification_results_table():
    results = release_notes.parse_results(
        ["Test + build=success", "Verify wheel=success"]
    )
    notes = release_notes.build_notes("1.2.0", CHANGELOG, results)
    assert "| Test + build | success |" in notes
    assert "| Verify wheel | success |" in notes


@pytest.mark.parametrize("bad", ["nolabel", "=success"])
def test_bad_result_argument(bad):
    with pytest.raises(release_notes.ReleaseNotesError):
        release_notes.parse_results([bad])


def test_main_writes_file_and_returns_error_code(tmp_path):
    changelog = tmp_path / "CHANGELOG.md"
    changelog.write_text(CHANGELOG, encoding="utf-8")
    out = tmp_path / "notes.md"
    assert (
        release_notes.main(
            ["--version", "1.2.0", "--changelog", str(changelog), "--output", str(out)]
        )
        == 0
    )
    assert "# katabatic 1.2.0" in out.read_text(encoding="utf-8")
    assert (
        release_notes.main(
            ["--version", "9.9.9", "--changelog", str(changelog), "--output", str(out)]
        )
        == 1
    )


def test_real_changelog_has_current_release():
    real = (Path(__file__).resolve().parents[1] / "CHANGELOG.md").read_text(
        encoding="utf-8"
    )
    notes = release_notes.build_notes("1.1.0", real, [])
    assert "TVAE-GAN" in notes
