"""Truth and pacing gate for research explainer storyboards."""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

NUMBER = re.compile(r"(?<![A-Za-z])[+-]?(?:\d+(?:\.\d+)?|\.\d+)(?:e[+-]?\d+)?%?(?![A-Za-z])", re.I)
FORBIDDEN = re.compile(r"\b(validated|confirmed binding|high affinity|experimental structure)\b", re.I)
UI_WORDS = re.compile(r"\b(camera rotates?|viewpoint|bar chart shows|on screen|click|button)\b", re.I)
PURPOSES = {"hook_and_question", "primary_3d_structure", "quantitative_evidence", "negative_or_missing_finding", "caveats_and_next_step",
            "hook_and_fold", "dual_panel_confidence", "caveats_and_limits", "closing_next_step",
            "question_and_fold", "confidence_and_metrics", "missing_result", "structural_interpretation", "limitations_and_next_step"}
TRANSITIONS = {"cut", "cross_dissolve", "zoom_focus"}
STATUSES = {"observed_data", "computational_prediction", "missing_or_failed", "limitation", "next_step",
            "verified_data", "method_limitation", "recommended_next_step"}


def _norm(value: str) -> str:
    return value.rstrip("%")


def lint(storyboard: Path) -> dict[str, Any]:
    story = json.loads(storyboard.read_text(encoding="utf-8"))
    folder = storyboard.parent
    manifest_path = folder / "case_study_manifest.json"
    claims_path = folder / "claims.json"
    if not manifest_path.is_file() or not claims_path.is_file():
        raise ValueError("case_study_manifest.json and claims.json are required before rendering")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    claims = json.loads(claims_path.read_text(encoding="utf-8")).get("claims", [])
    known = {_norm(str(item.get("value"))) for item in claims if isinstance(item, dict) and "value" in item}
    for item in claims:
        if not isinstance(item, dict) or not all(item.get(key) is not None and item.get(key) != "" for key in ("claim_id", "label", "value", "source_file", "epistemic_status")):
            raise ValueError("Every claims.json entry requires claim_id, label, value, source_file and epistemic_status")
    experimental_validation = bool(manifest.get("experimental_validation")) or any(
        isinstance(item, dict) and (item.get("experimental_validation") is True or item.get("epistemic_status") == "experimental_validation")
        for item in claims
    )
    scenes = story.get("scenes")
    if story.get("protocol_version") != 3 or not isinstance(scenes, list) or not scenes:
        raise ValueError("Storyboard must use protocol_version 3 with scenes")
    if not manifest.get("study_modality") or not manifest.get("story_spine", {}).get("traveling_fact"):
        raise ValueError("Story spine must include traveling_fact")
    presets: set[str] = set()
    previous_layout = None
    previous_preset = None
    total_words = 0
    errors: list[str] = []
    for index, scene in enumerate(scenes, 1):
        narration = str(scene.get("narration") or "")
        headline = str(scene.get("on_screen_headline") or "")
        words = narration.split()
        total_words += len(words)
        if not 16 <= len(words) <= 24:
            errors.append(f"scene {index}: narration must contain 16–24 words")
        if len(headline.split()) > 6:
            errors.append(f"scene {index}: headline exceeds six words")
        if scene.get("purpose") not in PURPOSES:
            errors.append(f"scene {index}: invalid purpose")
        if scene.get("scientific_status") not in STATUSES:
            errors.append(f"scene {index}: invalid scientific_status")
        if scene.get("transition") not in TRANSITIONS:
            errors.append(f"scene {index}: invalid transition")
        visual = scene.get("visual")
        if not isinstance(visual, dict) or visual.get("layout") not in {"dual_panel", "single_focus"}:
            errors.append(f"scene {index}: visual layout is required")
        elif visual.get("layout") == previous_layout:
            errors.append(f"scene {index}: consecutive scenes cannot repeat the same layout")
        preset = str(visual.get("molstar_preset") or "") if isinstance(visual, dict) else ""
        if preset:
            if preset in presets:
                errors.append(f"scene {index}: duplicate Mol* preset {preset}")
            if preset == previous_preset:
                errors.append(f"scene {index}: consecutive scenes cannot repeat the same Mol* preset")
            presets.add(preset)
        if isinstance(visual, dict) and isinstance(visual.get("chart"), dict):
            for value in visual["chart"].get("values", []):
                if _norm(str(value)) not in known:
                    errors.append(f"scene {index}: chart value {value} is not registered")
        body = str(visual.get("body_text", "")) if isinstance(visual, dict) else ""
        if body:
            spoken = {word.lower().strip(".,:;!?()[]{}") for word in narration.split() if len(word) > 2}
            shown = {word.lower().strip(".,:;!?()[]{}") for word in body.split() if len(word) > 2}
            if shown and len(spoken & shown) / len(shown) > 0.60:
                errors.append(f"scene {index}: narration repeats more than 60% of on-screen body text")
        if not isinstance(scene.get("evidence"), list) or not scene["evidence"]:
            errors.append(f"scene {index}: evidence claim IDs are required")
        for token in NUMBER.findall(f"{headline} {narration}"):
            if _norm(token) not in known:
                errors.append(f"scene {index}: unregistered number {token}")
        if FORBIDDEN.search(f"{headline} {narration}") and not experimental_validation:
            errors.append(f"scene {index}: unsupported experimental claim")
        if UI_WORDS.search(narration):
            errors.append(f"scene {index}: narration describes UI or camera movement")
        previous_layout = visual.get("layout") if isinstance(visual, dict) else None
        previous_preset = preset
    if scenes[-1].get("purpose") not in {"caveats_and_next_step", "closing_next_step", "limitations_and_next_step"}:
        errors.append("final scene must be caveats_and_next_step")
    final = scenes[-1]
    final_text = f"{final.get('narration', '')} {final.get('on_screen_headline', '')}".lower()
    if not any(word in final_text for word in ("next", "follow-up", "test", "assay", "run", "measure", "validate")):
        errors.append("final scene must include a concrete next step")
    if errors:
        raise ValueError("; ".join(errors))
    spoken_duration = total_words / 2.3
    target = max(30, min(90, round(max(len(scenes) * 8.5, spoken_duration))))
    report = {"protocol_version": 3, "scene_count": len(scenes), "spoken_words": total_words,
              "spoken_duration_sec": round(spoken_duration, 2), "target_duration_sec": target,
              "molstar_presets": sorted(presets), "status": "passed"}
    return report


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("storyboard", type=Path)
    args = parser.parse_args()
    print(json.dumps(lint(args.storyboard.resolve(strict=True)), indent=2))
