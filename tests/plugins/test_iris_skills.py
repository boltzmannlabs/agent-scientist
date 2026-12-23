from pathlib import Path


EXPECTED_IRIS_SKILLS = (
    "ask-viz",
    "colorblind-friendly",
    "compose-figure",
    "figure-series",
    "graphical-abstract",
    "illustrate-science",
    "improve-figure",
    "infographic",
    "integrate-evidence",
    "iris",
    "journal-ready",
    "learn-figure-style",
    "prototype-figure",
    "review-figure",
    "show-individuals",
    "stress-test-figure",
    "verify-evidence",
)


def test_iris_skills_and_pypubfigs_available():
    import pypubfigs

    assert hasattr(pypubfigs, "theme_simple")
    assert hasattr(pypubfigs, "friendly_pal")

    iris_root = Path(__file__).resolve().parents[2] / "science" / "skills" / "visualization" / "iris"
    if not (iris_root / "LICENSE").is_file():
        from plugins.boltzmann.host import prototype_root
        iris_root = prototype_root() / "distribution" / "science" / "skills" / "visualization" / "iris"
    assert (iris_root / "LICENSE").is_file()
    for name in EXPECTED_IRIS_SKILLS:
        assert (iris_root / name / "SKILL.md").is_file(), f"Missing SKILL.md for {name}"
