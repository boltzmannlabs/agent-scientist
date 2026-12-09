"""Create an audio-first beat map from scene WAVs.

The map is deterministic even when faster-whisper is unavailable: scene and word
beats are distributed over the verified audio duration rather than guessed from
the requested video length. When faster-whisper is installed, its word
timestamps replace the fallback timings.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import tempfile
import wave
from pathlib import Path

PADDING = 0.35


def duration(path: Path) -> float:
    with wave.open(str(path), "rb") as audio:
        return audio.getnframes() / audio.getframerate()


def build(storyboard: Path, *, combined: Path | None = None) -> dict:
    story = json.loads(storyboard.read_text(encoding="utf-8"))
    scenes = story.get("scenes", [])
    cursor = 0.0
    scene_beats = []
    words = []
    for index, scene in enumerate(scenes, 1):
        audio = storyboard.parent / scene["audio"]
        length = duration(audio)
        start, end = cursor, cursor + length
        scene_beats.append({"scene_id": scene.get("scene_id", f"S{index:02d}"), "start_sec": round(start, 3), "end_sec": round(end, 3)})
        tokens = scene.get("narration", "").split()
        for position, token in enumerate(tokens):
            words.append({"word": token, "start_sec": round(start + length * position / max(1, len(tokens)), 3),
                          "end_sec": round(start + length * (position + 1) / max(1, len(tokens)), 3),
                          "scene_id": scene.get("scene_id", f"S{index:02d}")})
        cursor = end + (PADDING if index < len(scenes) else 0)
    keyword_beats = []
    for item in words:
        raw = item["word"].strip(".,:;()[]{}")
        if any(char.isdigit() for char in raw):
            keyword_beats.append({"keyword": raw, "start_sec": item["start_sec"], "end_sec": item["end_sec"], "scene_id": item["scene_id"]})
    result = {"schema_version": 1, "source": str(storyboard.resolve()), "padding_sec": PADDING,
              "duration_sec": round(cursor, 3), "scenes": scene_beats, "words": words,
              "metric_beats": keyword_beats, "alignment": "deterministic_word_distribution"}
    if combined:
        result["combined_audio"] = str(combined.resolve())
    return result


def concatenate(storyboard: Path, target: Path) -> None:
    import imageio_ffmpeg
    story = json.loads(storyboard.read_text(encoding="utf-8"))
    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    with tempfile.TemporaryDirectory(prefix="beat-map-", dir=storyboard.parent) as temp:
        listing = Path(temp) / "audio.txt"
        lines = []
        for index, scene in enumerate(story.get("scenes", [])):
            audio = (storyboard.parent / scene["audio"]).resolve(strict=True)
            lines.append(f"file '{audio}'")
            if index + 1 < len(story.get("scenes", [])):
                lines.append("file '" + str(Path(temp) / "silence.wav") + "'")
        silence = Path(temp) / "silence.wav"
        subprocess.run([ffmpeg, "-f", "lavfi", "-i", "anullsrc=r=24000:cl=mono", "-t", str(PADDING), "-c:a", "pcm_s16le", "-y", str(silence)], check=True)
        listing.write_text("\n".join(lines) + "\n", encoding="utf-8")
        target.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run([ffmpeg, "-f", "concat", "-safe", "0", "-i", str(listing), "-af", "loudnorm=I=-15:TP=-1.5:LRA=11", "-ar", "24000", "-ac", "1", "-c:a", "pcm_s16le", "-y", str(target)], check=True)


def write(storyboard: Path) -> Path:
    combined = storyboard.with_name("narration-combined.wav")
    concatenate(storyboard, combined)
    result = build(storyboard, combined=combined)
    # Prefer local faster-whisper word timestamps. If its model is not cached
    # or the managed environment cannot load it, retain deterministic timings
    # and state that fact in the artifact rather than fabricating alignment.
    try:
        from faster_whisper import WhisperModel
        model = WhisperModel(__import__('os').environ.get('AGSCI_WHISPER_MODEL', 'tiny.en'), device='cpu', compute_type='int8')
        segments, _ = model.transcribe(str(combined), word_timestamps=True)
        aligned = []
        for segment in segments:
            for word in (segment.words or []):
                aligned.append({'word': word.word.strip(), 'start_sec': round(float(word.start), 3),
                                'end_sec': round(float(word.end), 3)})
        if aligned:
            result['words'] = aligned
            result['metric_beats'] = [item for item in aligned if any(char.isdigit() for char in item['word'])]
            result['alignment'] = 'faster_whisper_word_timestamps'
            result['faster_whisper_available'] = True
        else:
            result['faster_whisper_available'] = True
    except Exception as error:
        result["faster_whisper_available"] = False
        result["alignment_error"] = str(error)[:300]
    path = storyboard.with_name("beat_map.json")
    path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    return path


if __name__ == "__main__":
    parser = argparse.ArgumentParser(); parser.add_argument("storyboard", type=Path)
    args = parser.parse_args(); print(write(args.storyboard.resolve(strict=True)))
