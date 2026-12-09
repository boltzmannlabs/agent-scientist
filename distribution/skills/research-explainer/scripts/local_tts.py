"""Small local TTS adapter for research videos.

Uses an installed local engine only; it never calls a hosted speech API.
"""
from __future__ import annotations

import shutil
import subprocess
from pathlib import Path


def synthesize(text: str, output: Path) -> None:
    engine = shutil.which("espeak-ng") or shutil.which("espeak") or shutil.which("flite")
    if not engine:
        try:
            import pyttsx3
        except ImportError as error:
            raise RuntimeError("No local TTS engine is installed. Install a reviewed local TTS provider before rendering.") from error
        voice = pyttsx3.init(); voice.save_to_file(text, str(output)); voice.runAndWait(); return
    if Path(engine).name == "flite":
        command = [engine, "-t", text, str(output)]
    else:
        command = [engine, "-w", str(output), text]
    subprocess.run(command, check=True, capture_output=True, text=True)
