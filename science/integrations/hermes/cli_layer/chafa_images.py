"""Optional Chafa rendering (including Sixel over SSH) for Hermes inline CLI images."""
from __future__ import annotations

import io
import logging
from pathlib import Path
import re
import subprocess

logger = logging.getLogger(__name__)

MAX_IMAGE_BYTES = 20 * 1024 * 1024
MAX_IMAGE_PIXELS = 40_000_000
_INDENT = "  "

# Native graphics packets (APC/Kitty, DCS/Sixel, OSC/iTerm2) bypass ANSI text parsing.
_GRAPHICS_PACKET = re.compile(r"\x1b(?:_[\s\S]*?\x1b\\|P[\s\S]*?\x1b\\|\][\s\S]*?(?:\x07|\x1b\\))")
_FENCED_BLOCK = re.compile(r"```[\s\S]*?```", re.MULTILINE)
_ANSI_SGR = re.compile(r"\x1b\[[0-9;?]*[ -/]*[@-~]")
_MEDIA_LINE = re.compile(r"(?m)^\s*MEDIA:(.+?)\s*$")
_MARKDOWN_IMAGE = re.compile(r"!\[[^\]]*\]\(([^)\n]+)\)")
_BARE_RASTER_PATH = re.compile(r"(?<!://)(?P<path>(?:/|[A-Za-z]:[\\/])[^\s`\"'<>()\[\],;]+\.(?:png|jpg|jpeg|webp|gif|bmp|tif|tiff))", re.IGNORECASE)
_RASTER_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp", ".tif", ".tiff"}


def strip_ansi(text: str) -> str:
    return _ANSI_SGR.sub("", text)


def is_standalone_media_line(line: str) -> bool:
    return bool(_MEDIA_LINE.fullmatch(strip_ansi(line).strip()))


def split_response_image_segments(text: str | None) -> list[tuple[str, str]]:
    """Split *text* into ordered ``('text', chunk)`` and ``('image', resolved_path)`` segments."""
    if not text:
        return []
    segments: list[tuple[str, str]] = []
    text_buf: list[str] = []
    in_fence = False
    seen: set[str] = set()
    for line in text.splitlines():
        if line.lstrip().startswith("```"):
            in_fence = not in_fence
            text_buf.append(line)
            continue
        if in_fence:
            text_buf.append(line)
            continue
        found = [p for p in extract_response_image_paths(line) if p not in seen]
        if not found:
            text_buf.append(line)
            continue
        if not is_standalone_media_line(line):
            text_buf.append(line)
        chunk = "\n".join(text_buf).strip("\n")
        if chunk.strip():
            segments.append(("text", chunk))
        text_buf = []
        for path in found:
            seen.add(path)
            segments.append(("image", path))
    tail = "\n".join(text_buf).strip("\n")
    if tail.strip():
        segments.append(("text", tail))
    return segments


def extract_response_image_paths(text: str | None) -> list[str]:
    """Return existing local raster image paths referenced by MEDIA:, Markdown images, or bare paths."""
    if not text:
        return []
    cleaned = _FENCED_BLOCK.sub("", text)
    candidates: list[str] = []
    for match in _MEDIA_LINE.finditer(cleaned):
        candidates.append(match.group(1).strip().strip('"').strip("'"))
    for match in _MARKDOWN_IMAGE.finditer(cleaned):
        target = match.group(1).strip().strip('"').strip("'")
        if target.startswith("file://"):
            target = target[7:]
        candidates.append(target)
    for match in _BARE_RASTER_PATH.finditer(cleaned):
        candidates.append(match.group("path"))
    seen: set[str] = set()
    resolved: list[str] = []
    for raw in candidates:
        if not raw or "://" in raw:
            continue
        path = Path(raw).expanduser()
        if path.suffix.lower() not in _RASTER_EXTS or not path.is_file():
            continue
        key = str(path.resolve())
        if key not in seen:
            seen.add(key)
            resolved.append(key)
    return resolved


def chafa_preview(data: bytes, *, cols: int, path: str | Path | None = None) -> list[tuple[str, str]] | None:
    """Render *data* via Chafa into ``(row, raw)`` pairs for ``hermes_cli.cli_inline_images``."""
    from PIL import Image
    from hermes_cli.config import load_config_readonly
    from hermes_platform.resolver import locate_command
    from hermes_platform.resolver.known_dirs import homebrew_dirs, user_local_bin
    from tools.environments.local import served_profile_child_env

    display = (load_config_readonly() or {}).get("display") or {}
    if display.get("image_renderer", "auto") == "builtin":
        return None
    command = locate_command("chafa", known_dirs=(*homebrew_dirs(), *user_local_bin())).command
    if not command:
        return None
    if len(data) > MAX_IMAGE_BYTES:
        raise ValueError("Image exceeds the preview size limit")
    with Image.open(io.BytesIO(data)) as source:
        if source.width * source.height > MAX_IMAGE_PIXELS:
            raise ValueError("Image exceeds the preview pixel limit")
    args = [
        *command,
        "--probe=off",
        "--polite=on",
        "--animate=off",
        "--duration=0",
        f"--size={max(4, min(cols, 160))}x72",
        "--bg=white",
        "--fg=black",
    ]
    protocol = display.get("image_protocol", "auto")
    if protocol in {"kitty", "iterm", "sixels", "symbols"}:
        args.append("--format=" + protocol)
    args.append("-")
    try:
        # Probing would read keystrokes from the prompt's input stream. Chafa
        # uses terminal identity here; an explicit protocol handles ambiguous SSH.
        result = subprocess.run(
            args,
            input=data,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env=served_profile_child_env(),
            timeout=10,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        logger.debug("Chafa unavailable: %s", exc)
        return None
    if result.returncode or not result.stdout:
        logger.debug("Chafa returned exit %s", result.returncode)
        return None
    text = result.stdout.decode("utf-8", errors="replace")
    if "\x1b]1337;File=" in text and path is not None:
        # Chafa's iTerm payload is TIFF. Other terminals implementing that
        # protocol (including xterm.js) accept PNG but silently reject TIFF.
        from agent.terminal_image import render_inline_image
        from hermes_cli.cli_inline_images import image_rows

        native = render_inline_image(str(path), mode="iterm", max_cols=max(4, min(cols, 160)), max_rows=32)
        if native is not None:
            return image_rows(native)
    if _GRAPHICS_PACKET.search(text):
        # Emit raw graphics packets (Sixel/Kitty) directly via _cprint(row, raw=raw)
        # so prompt_toolkit never tries to parse or quantize the graphics payload.
        return [("", text)]
    return [(_INDENT + line, "") for line in text.rstrip("\n").split("\n")]


def chafa_image_rows(path: str | Path, *, cols: int, mode: str) -> list[tuple[str, str]] | None:
    """Return Chafa ``(row, raw)`` rows when configured or when Hermes fell back to unicode."""
    from hermes_cli.config import load_config_readonly

    display = (load_config_readonly() or {}).get("display") or {}
    renderer = display.get("image_renderer", "auto")
    protocol = display.get("image_protocol", "auto")
    if renderer == "builtin":
        return None
    # Use Chafa when Hermes would otherwise fall back to half-blocks (e.g. Sixel/SSH),
    # or when the user explicitly pinned Chafa or a specific Chafa protocol.
    if mode != "unicode" and renderer != "chafa" and protocol not in {"sixels", "symbols"}:
        return None
    try:
        data = Path(path).read_bytes()
    except OSError:
        return None
    try:
        return chafa_preview(data, cols=cols, path=path)
    except ValueError as exc:
        logger.debug("Skipping Chafa preview for %s: %s", path, exc)
        return None
