from pathlib import Path


def _parse_frontmatter(skill_md: Path) -> dict[str, str]:
    text = skill_md.read_text(encoding="utf-8")
    assert text.startswith("---\n") or text.startswith("---\r\n"), f"Missing YAML frontmatter: {skill_md}"
    parts = text.split("---", 2)
    assert len(parts) >= 3, f"Unclosed YAML frontmatter: {skill_md}"
    meta: dict[str, str] = {}
    for line in parts[1].splitlines():
        if ":" in line and not line.startswith((" ", "\t")):
            key, _, value = line.partition(":")
            meta[key.strip()] = value.strip().strip('"').strip("'")
    return meta


def test_atomistic_skills_bundled_and_valid():
    candidate = Path(__file__).resolve().parents[2] / "science" / "skills"
    if not (candidate / "atomistic-skills").is_dir():
        from plugins.boltzmann.host import prototype_root
        candidate = prototype_root() / "distribution" / "science" / "skills"
    skills_root = candidate
    atomistic_root = skills_root / "atomistic-skills"

    assert (atomistic_root / "LICENSE").is_file()

    atomistic_skills = sorted(atomistic_root.glob("*/SKILL.md"))
    assert len(atomistic_skills) == 133

    # No symlinks anywhere inside the vendored skill tree.
    symlinks = [p for p in atomistic_root.rglob("*") if p.is_symlink()]
    assert symlinks == []

    # Every SKILL.md has valid frontmatter with name and description.
    for skill_md in atomistic_skills:
        meta = _parse_frontmatter(skill_md)
        assert meta.get("name"), f"Missing frontmatter name in {skill_md}"
        assert meta.get("description"), f"Missing frontmatter description in {skill_md}"

    # No duplicate skill folder names across science/skills.
    all_names = [p.parent.name for p in skills_root.rglob("SKILL.md")]
    assert len(all_names) == len(set(all_names)), "Duplicate skill names found under science/skills"
