from __future__ import annotations

from pathlib import Path
from textwrap import dedent

from github_is_my_cms.builder import SiteBuilder


def _write_text(path: Path, content: str) -> None:
    path.write_text(dedent(content), encoding="utf-8")


def _write_builder_fixture(root: Path) -> None:
    data_dir: Path = root / "data"
    data_dir.mkdir(parents=True, exist_ok=True)

    templates_dir: Path = root / "src" / "github_is_my_cms" / "templates" / "default"
    templates_dir.mkdir(parents=True, exist_ok=True)

    _write_text(
        root / "readme_cms.toml",
        """
        [mode]
        current = "project_promotion"

        [languages]
        default = "en"
        supported = ["en"]
        """,
    )

    _write_text(
        data_dir / "identity.toml",
        """
        name = "Example Person"
        tagline = "Example Tagline"
        """,
    )

    _write_text(
        data_dir / "skills.toml",
        """
        [[skills]]
        category = "Languages"
        [[skills.skills]]
        name = "Python"
        aliases = ["py"]
        """,
    )

    _write_text(
        data_dir / "projects.toml",
        """
        [[projects]]
        slug = "project-one"
        name = "Project One"
        description = "Example project"
        tags = ["py"]
        primary_language = "Go"
        """,
    )

    _write_text(
        data_dir / "pypi_projects.toml",
        """
        [[packages]]
        package_name = "example-pkg"
        summary = "Example package"
        """,
    )

    _write_text(
        data_dir / "work_experience.toml",
        """
        experience = []
        """,
    )

    _write_text(
        data_dir / "resumes.toml",
        """
        resumes = []
        """,
    )


def test_builder_maps_skill_relationships(tmp_path: Path) -> None:
    _write_builder_fixture(tmp_path)

    builder = SiteBuilder(str(tmp_path))
    builder._map_relationships()

    python_projects = builder.projects_by_skill.get("Python")

    assert python_projects is not None
    assert {item.__class__.__name__ for item in python_projects} == {
        "Project",
        "PyPIPackage",
    }
    assert builder.skill_lookup_map["py"] == "python"


def test_professional_profile_modes() -> None:
    from github_is_my_cms.models import SiteMode

    builder = SiteBuilder(str(Path(__file__).resolve().parents[2]))
    config = builder.config
    notice = config.identity.content.internal_search_intro
    assert notice
    for mode, internal, visible in [
        (SiteMode.JOB_HUNTING, True, True),
        (SiteMode.JOB_HUNTING, False, False),
        (SiteMode.PROJECT_PROMOTION, True, False),
    ]:
        config.modes.current = mode
        config.modes.job_hunting.internal_job_search = internal
        builder.env.globals["mode"] = config.current_mode_settings
        for page in ("ROOT_README.md", "index.html"):
            rendered = builder.env.get_template(f"pages/{page}.j2").render()
            assert (notice in rendered) == visible
            assert ("last_code_before_ai" in rendered) == (mode == SiteMode.JOB_HUNTING)
            assert "HTTPX2 migration verification" not in rendered
            if page == "ROOT_README.md":
                assert rendered.count("pypi-profile-proof:") == 1
            assert ("AI Projects" in rendered) == (mode == SiteMode.JOB_HUNTING)
            if visible:
                assert rendered.index("Handwritten code samples") < rendered.index("AI Projects")
                for repo in ("ghost", "ai_shell", "paipi"):
                    assert f"github.com/matthewdeanmartin/{repo}" in rendered
                for repo in ("bash2gitlab", "bitrab", "c7n_make"):
                    assert f"github.com/matthewdeanmartin/{repo}" not in rendered
                assert rendered.count(".pdf") == 12
                assert rendered.count(".docx") == 12
                for resume in config.resumes:
                    if resume.status == "active":
                        assert resume.docx_url and resume.docx_url in rendered
                        assert (Path(__file__).resolve().parents[2] / "docs/resumes" /
                                resume.docx_url.split("/")[-1]).is_file()
                assert rendered.count("Matthew_Martin_complete.pdf") == 1
                assert "capital_one" not in rendered
                assert "Novelty Resume" not in rendered
