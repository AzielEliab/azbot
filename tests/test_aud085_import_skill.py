import json
from pathlib import Path

import pytest

from azbot.skills_loader import (
    PROVENANCE_FILE,
    SkillCollisionError,
    discover_skills,
    import_skill,
    skill_provenance,
)


def _write(path: Path, name: str, body: str) -> Path:
    path.write_text(f"---\nname: {name}\ndescription: Test skill {name}.\n---\n\n{body}\n", encoding="utf-8")
    return path


def test_import_records_untrusted_provenance_sidecar(tmp_path: Path) -> None:
    src = _write(tmp_path / "incoming.md", "prov-demo", "original body")
    root = tmp_path / "root"
    root.mkdir()
    imported = import_skill(src, root=root)
    assert imported.path.read_bytes() == src.read_bytes()
    prov = skill_provenance(imported.path.parent)
    assert prov is not None
    assert prov["trust"] == "untrusted-import"
    assert prov["slug"] == "prov-demo"
    assert prov["imported_from"] == "incoming.md"
    assert prov["replaced_existing"] is False
    assert len(prov["source_sha256"]) == 64
    assert str(tmp_path) not in json.dumps(prov)
    assert any(s.slug == "prov-demo" for s in discover_skills(root))


def test_import_refuses_existing_slug_by_default(tmp_path: Path) -> None:
    root = tmp_path / "root"
    root.mkdir()
    first = _write(tmp_path / "first.md", "dup-demo", "first body")
    second = _write(tmp_path / "second.md", "dup-demo", "second body")
    imported = import_skill(first, root=root)
    before = imported.path.read_bytes()
    with pytest.raises(SkillCollisionError):
        import_skill(second, root=root)
    assert imported.path.read_bytes() == before
    assert skill_provenance(imported.path.parent)["imported_from"] == "first.md"


def test_import_overwrite_opt_in_replaces_and_marks_provenance(tmp_path: Path) -> None:
    root = tmp_path / "root"
    root.mkdir()
    first = _write(tmp_path / "first.md", "dup-demo", "first body")
    second = _write(tmp_path / "second.md", "dup-demo", "second body")
    import_skill(first, root=root)
    replaced = import_skill(second, root=root, overwrite=True)
    assert "second body" in replaced.body
    prov = skill_provenance(replaced.path.parent)
    assert prov["imported_from"] == "second.md"
    assert prov["replaced_existing"] is True
    assert prov["trust"] == "untrusted-import"


def test_reimport_of_installed_skill_is_noop(tmp_path: Path) -> None:
    root = tmp_path / "root"
    root.mkdir()
    src = _write(tmp_path / "incoming.md", "same-demo", "body")
    imported = import_skill(src, root=root)
    again = import_skill(imported.path, root=root)
    assert again.path == imported.path
    assert (imported.path.parent / PROVENANCE_FILE).is_file()
