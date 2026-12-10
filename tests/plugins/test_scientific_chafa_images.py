"""Tests for Chafa / Sixel CLI inline image rendering and Hermes hook integration."""
from __future__ import annotations

import io
from types import SimpleNamespace
from unittest.mock import patch

from PIL import Image

from science_layer import chafa_images


def _png_bytes(width: int = 16, height: int = 16) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (width, height), (40, 120, 200)).save(buf, format="PNG")
    return buf.getvalue()


def test_chafa_preview_respects_builtin_renderer():
    with patch("hermes_cli.config.load_config_readonly", return_value={"display": {"image_renderer": "builtin"}}):
        assert chafa_images.chafa_preview(_png_bytes(), cols=80) is None


def test_chafa_preview_emits_raw_sixel_packet():
    sixel_payload = b"\x1bPq#0;2;0;0;0#0~~\x1b\\"
    fake_res = SimpleNamespace(command=["/usr/bin/chafa"])
    fake_proc = SimpleNamespace(returncode=0, stdout=sixel_payload, stderr=b"")
    with (
        patch("hermes_cli.config.load_config_readonly", return_value={"display": {"image_protocol": "sixels"}}),
        patch("hermes_platform.resolver.locate_command", return_value=fake_res),
        patch("tools.environments.local.served_profile_child_env", return_value={"PATH": "/usr/bin"}),
        patch("subprocess.run", return_value=fake_proc) as run_mock,
    ):
        rows = chafa_images.chafa_preview(_png_bytes(), cols=80)

    assert rows == [("", sixel_payload.decode("utf-8"))]
    called_args = run_mock.call_args[0][0]
    assert "--format=sixels" in called_args
    assert "--probe=off" in called_args


def test_chafa_preview_emits_indented_symbol_lines():
    fake_res = SimpleNamespace(command=["/usr/bin/chafa"])
    fake_proc = SimpleNamespace(returncode=0, stdout=b"\x1b[31m##\x1b[0m\n\x1b[32m##\x1b[0m\n", stderr=b"")
    with (
        patch("hermes_cli.config.load_config_readonly", return_value={"display": {"image_protocol": "symbols"}}),
        patch("hermes_platform.resolver.locate_command", return_value=fake_res),
        patch("tools.environments.local.served_profile_child_env", return_value={"PATH": "/usr/bin"}),
        patch("subprocess.run", return_value=fake_proc),
    ):
        rows = chafa_images.chafa_preview(_png_bytes(), cols=60)

    assert rows == [("  \x1b[31m##\x1b[0m", ""), ("  \x1b[32m##\x1b[0m", "")]


def test_chafa_image_rows_skips_when_native_kitty_active(tmp_path):
    img = tmp_path / "fig.png"
    img.write_bytes(_png_bytes())
    with patch("hermes_cli.config.load_config_readonly", return_value={"display": {}}):
        assert chafa_images.chafa_image_rows(img, cols=80, mode="kitty") is None


def test_cli_inline_images_uses_chafa_hook_on_unicode_fallback(tmp_path):
    from hermes_cli import cli_inline_images

    img = tmp_path / "rxn.png"
    img.write_bytes(_png_bytes())
    printed = []

    fake_cli = SimpleNamespace(_inline_images_mode="auto")
    fake_stdout = SimpleNamespace(isatty=lambda: True)
    with (
        patch.object(cli_inline_images.sys, "__stdout__", fake_stdout),
        patch.object(cli_inline_images, "resolve_inline_mode", return_value="unicode"),
        patch("cli._terminal_columns", return_value=100),
        patch("cli._cprint", side_effect=lambda row, raw="": printed.append((row, raw))),
        patch("science_layer.chafa_images.chafa_image_rows", return_value=[("", "\x1bPqSIXEL\x1b\\")]),
    ):
        cli_inline_images.print_inline_images(fake_cli, [str(img)])

    assert printed == [("", "\x1bPqSIXEL\x1b\\")]


def test_extract_response_image_paths_handles_media_and_markdown_outside_fences(tmp_path):
    fig1 = tmp_path / "aldol.png"
    fig2 = tmp_path / "pfd.png"
    fig3 = tmp_path / "bare.png"
    ignored = tmp_path / "fenced.png"
    for p in (fig1, fig2, fig3, ignored):
        p.write_bytes(_png_bytes())
    text = (
        "Stepwise mechanism:\n\n"
        f"MEDIA:{fig1}\n\n"
        f"![PFD]({fig2})\n\n"
        f"Output file: {fig3}\n\n"
        f"```\nMEDIA:{ignored}\n```\n"
        "MEDIA:/does/not/exist.png\n"
        "![remote](https://example.com/a.png)\n"
    )
    paths = chafa_images.extract_response_image_paths(text)
    assert paths == [str(fig1.resolve()), str(fig2.resolve()), str(fig3.resolve())]


def test_split_response_image_segments_preserves_inline_position(tmp_path):
    fig1 = tmp_path / "step1.png"
    fig2 = tmp_path / "step2.png"
    for p in (fig1, fig2):
        p.write_bytes(_png_bytes())
    text = (
        "Step 1 explanation.\n"
        f"MEDIA:{fig1}\n"
        "Step 2 explanation.\n"
        f"![Step 2]({fig2})\n"
        "Final summary."
    )
    segments = chafa_images.split_response_image_segments(text)
    assert segments == [
        ("text", "Step 1 explanation."),
        ("image", str(fig1.resolve())),
        ("text", f"Step 2 explanation.\n![Step 2]({fig2})"),
        ("image", str(fig2.resolve())),
        ("text", "Final summary."),
    ]
