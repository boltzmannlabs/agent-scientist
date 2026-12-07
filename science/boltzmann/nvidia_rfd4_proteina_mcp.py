"""Validate configurations and submit design requests to NVIDIA's hosted RFD4-Proteina API."""

import asyncio
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import time

import httpx
from jsonschema import ValidationError, validate
from mcp import types
from mcp.server.lowlevel import Server
from mcp.server.stdio import stdio_server

if __package__:
    from .research_provider_defaults import (
        NVIDIA_KEY,
        NVIDIA_RFD4_PROTEINA_GENERATE_TOOL,
        NVIDIA_RFD4_PROTEINA_TOOL,
        is_nvidia_build_key,
    )
else:
    from research_provider_defaults import (
        NVIDIA_KEY,
        NVIDIA_RFD4_PROTEINA_GENERATE_TOOL,
        NVIDIA_RFD4_PROTEINA_TOOL,
        is_nvidia_build_key,
    )


# Read from NVIDIA's pages on 2026-12-04. The record next to the Boltzmann tools skill
# (skills/boltzmann-tools/references/nvidia-rfd4-proteina-hosted.md) carries the sources;
# re-read them before changing anything here.
PROVIDER = "NVIDIA"
MODEL = "RFD4-Proteina"
DEPLOYMENT = "NVIDIA-hosted API"
ENDPOINT = "https://health.api.nvidia.com/v1/biology/ipd/rfd4-proteina/generative"
STATUS_BASE_URL = "https://health.api.nvidia.com/v1/status"
API_VERSION = "1.0.0"
NVCF_POLL_SECONDS = 300
REQUEST_TIMEOUT_SECONDS = 600
MAX_REQUEST_BYTES = 32 * 1024 * 1024
MAX_INLINE_FILE_BYTES = 16 * 1024 * 1024
MAX_SEED = 9223372036854776000
_REQID_RE = re.compile(r"^[A-Za-z0-9._-]{1,128}$")
_SAFE_SEGMENT_RE = re.compile(r"[^A-Za-z0-9._-]+")

DOCUMENTATION = {
    "model_card": "https://build.nvidia.com/ipd/rfd4-proteina",
    "api_reference": "https://build.nvidia.com/ipd/rfd4-proteina/apireference",
    "nim_overview": "https://docs.nvidia.com/nim/bionemo/rfd4-proteina/overview",
    "reference_card": "https://docs.api.nvidia.com/nim/reference/ipd-rfd4-proteina",
}
LICENSE = ("BSD 3-Clause License for the model (Institute for Protein Design, University of Washington); "
           "NVIDIA lists the model as ready for commercial or non-commercial use.")
TERMS = ("The hosted endpoint is a trial service governed by the NVIDIA API Trial Service Terms of Use. "
         "NVIDIA's pages state no rate limit or service-level commitment for it.")
TASKS = {
    "generation": "Standard generation: generated regions start from noise while supplied conditions are preserved.",
    "motif_scaffolding": "Build a scaffold around motif segments held at their given chain positions.",
    "enzyme_design": "Scaffold an unindexed catalytic site, letting the model choose where each residue lands.",
    "small_molecule_binder": "Design a protein around an atomized small molecule held at its given pose.",
    "antibody_design": "Redesign CDR loops on a fixed antibody (or TCR) framework, optionally against a fixed antigen.",
    "partial_diffusion": "Refine an existing design by restarting the trajectory partway along the schedule.",
    "inverse_folding": "Hold an input backbone fixed and resample the sequence and side chains for it.",
}
INPUT_FORMATS = ("annotated_cif", "condition_spec")
RECYCLE_STRATEGIES = ("thinking_low", "thinking_medium", "thinking_high")
STRUCTURE_FORMATS = ("mmcif", "none")
REQUEST_FIELDS = ("task", "input", "sampling", "partial", "search", "metrics", "output")
SAMPLING_BOUNDS = (
    ("num_steps", 1, 1000),
    ("num_replicates", 1, None),
    ("batch_size", 1, None),
    ("seed", 0, MAX_SEED),
)

VALIDATE_SCHEMA = {
    "type": "object",
    "properties": {
        "request": {
            "type": "object",
            "description": "Proposed RFD4-Proteina request configuration to check locally: task, input.format, "
                           "sampling, partial, search, metrics and output. It is compared with NVIDIA's documented "
                           "facts and is never sent anywhere; file and spec contents are not inspected.",
        },
        "endpoint_url": {
            "type": "string",
            "description": "Optional endpoint saved or configured elsewhere. It is reported only as matching or not "
                           "matching the documented NVIDIA-hosted endpoint; nothing is sent to it.",
        },
    },
    "additionalProperties": False,
}

_INLINE_FILE_SCHEMA = {
    "type": "object",
    "properties": {
        "filename": {
            "type": "string",
            "minLength": 1,
            "maxLength": 255,
            "description": "Bare mmCIF filename (no path separators), e.g. target.cif. Defaults to the basename of file_path.",
        },
        "content": {
            "type": "string",
            "minLength": 1,
            "description": "UTF-8 mmCIF content (PDB is not accepted). Omit when supplying file_path.",
        },
        "file_path": {
            "type": "string",
            "minLength": 1,
            "description": "Local path to a UTF-8 mmCIF file on disk (preferred for large structures so mmCIF text "
                           "is not repeated in tool arguments). Relative paths resolve under the profile workspace.",
        },
    },
    "additionalProperties": False,
}

GENERATE_SCHEMA = {
    "type": "object",
    "properties": {
        "request_file": {
            "type": "string",
            "minLength": 1,
            "description": "Path to a complete JSON request body on disk (matching NVIDIA's DesignRequest schema, "
                           "such as an example request JSON). Do not combine with top-level task or input.",
        },
        "task": {
            "type": "string",
            "enum": list(TASKS),
            "description": "Sampler mode to run. Required unless request_file is supplied.",
        },
        "input": {
            "type": "object",
            "description": "Input dialect object: either {format: 'annotated_cif', example_id?, file: {filename?, content? | file_path?}} "
                           "or {format: 'condition_spec', example_id?, spec: {...}, files: [{filename?, content? | file_path?}]}. "
                           "Required unless request_file is supplied.",
            "properties": {
                "format": {"type": "string", "enum": list(INPUT_FORMATS)},
                "example_id": {"type": "string", "minLength": 1},
                "file": _INLINE_FILE_SCHEMA,
                "spec": {"type": "object"},
                "files": {"type": "array", "minItems": 1, "items": _INLINE_FILE_SCHEMA},
            },
            "required": ["format"],
            "additionalProperties": False,
        },
        "sampling": {
            "type": "object",
            "description": "Optional rollout controls: num_steps (1-1000), recycle_strategy (thinking_low|thinking_medium|thinking_high), "
                           "recycle_schedule (list of [steps, depth] bands), num_replicates (>=1), batch_size (>=1), seed.",
        },
        "partial": {
            "type": ["object", "null"],
            "description": "Start times (trajectory_fraction_steps or t_backbone/t_latent, couple_partial_t). "
                           "Required by partial_diffusion and rejected for every other task.",
        },
        "search": {
            "type": ["object", "null"],
            "description": "Optional reward-guided search: step_checkpoints, reward_metrics_tags, weights, n_branch, "
                           "beam_width, clip_values, checkpoint_overrides, intermediate_save_min_reward, scoring_chunk_size.",
        },
        "metrics": {
            "type": "object",
            "description": "Optional metric families to report, e.g. {tags: ['design']}.",
        },
        "output": {
            "type": "object",
            "description": "Optional output controls: structure_format ('mmcif' or 'none', default 'mmcif'), include_sequence (bool, default true).",
        },
        "include_runtime_metrics": {
            "type": "boolean",
            "description": "When true, sends X-Include-Runtime-Metrics: true so each design includes per-stage timing.",
        },
        "output_folder": {
            "type": "string",
            "minLength": 1,
            "description": "Optional directory where returned mmCIF structures and response_summary.json are saved. "
                           "Defaults to <profile workspace>/outputs/nvidia-rfd4-proteina/<run_id>.",
        },
    },
    "additionalProperties": False,
}

# Backwards-compatible alias for tests or callers referencing the validator schema.
SCHEMA = VALIDATE_SCHEMA


class Rfd4ConfigError(ValueError):
    """An error safe to show without echoing credentials or raw private response text."""


class Rfd4ApiError(RuntimeError):
    """Sanitized remote API or transport error."""


def _is_integer(value, minimum, maximum=None):
    return type(value) is int and value >= minimum and (maximum is None or value <= maximum)


def _scrub(text, api_key=None):
    clean = str(text or "")
    if api_key:
        clean = clean.replace(api_key, "[redacted]")
    clean = re.sub(r"nvapi-[A-Za-z0-9._-]+", "[redacted]", clean)
    clean = re.sub(r"Bearer\s+\S+", "Bearer [redacted]", clean, flags=re.IGNORECASE)
    return "".join(ch for ch in clean if ch in "\n\t" or (ord(ch) >= 32 and not 127 <= ord(ch) < 160))


def _is_bare_filename(name):
    return (
        isinstance(name, str)
        and 1 <= len(name) <= 255
        and "/" not in name
        and "\\" not in name
        and name not in {".", ".."}
        and ".." not in Path(name).parts
    )


def _looks_like_pdb_not_mmcif(content):
    """Catch obvious PDB files before sending; NVIDIA's endpoint accepts mmCIF only."""
    lines = [line.strip() for line in content.splitlines()[:40] if line.strip()]
    if any(line.startswith(("data_", "_atom_site.", "_rfd_design.", "loop_")) for line in lines):
        return False
    return any(line.startswith(("ATOM  ", "HETATM", "HEADER", "REMARK", "TITLE ", "MODEL ")) for line in lines)


def _workspace_dir():
    hermes_home = os.environ.get("HERMES_HOME", "").strip()
    if hermes_home:
        return (Path(hermes_home).expanduser() / "workspace").resolve()
    return Path.cwd().resolve()


def _resolve_input_path(raw_path):
    path = Path(raw_path).expanduser()
    if not path.is_absolute():
        path = _workspace_dir() / path
    return path.resolve()


def _read_text_file(raw_path, *, max_bytes, label):
    path = _resolve_input_path(raw_path)
    if path.name == ".env" or path.name.startswith(".env."):
        raise Rfd4ConfigError(f"{label}: reading environment secret files is not allowed.")
    if not path.is_file():
        raise Rfd4ConfigError(f"{label}: file not found.")
    size = path.stat().st_size
    if size <= 0:
        raise Rfd4ConfigError(f"{label}: file is empty.")
    if size > max_bytes:
        raise Rfd4ConfigError(f"{label}: file exceeds the {max_bytes // (1024 * 1024)} MiB local inspection limit.")
    try:
        return path.name, path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        raise Rfd4ConfigError(f"{label}: could not read file as UTF-8 text.") from None


def _materialize_inline_file(entry, label):
    if not isinstance(entry, dict):
        raise Rfd4ConfigError(f"{label}: expected an object with filename/content or file_path.")
    has_content = "content" in entry and entry["content"] is not None
    has_path = "file_path" in entry and entry["file_path"] is not None
    if has_content == has_path:
        raise Rfd4ConfigError(f"{label}: supply either inline content or local file_path, not both.")
    if has_path:
        basename, content = _read_text_file(entry["file_path"], max_bytes=MAX_INLINE_FILE_BYTES, label=label)
        filename = entry.get("filename") or basename
    else:
        filename = entry.get("filename")
        content = entry.get("content")
        if not isinstance(content, str) or not content.strip():
            raise Rfd4ConfigError(f"{label}.content: expected a non-empty UTF-8 mmCIF string.")
        if len(content.encode("utf-8")) > MAX_INLINE_FILE_BYTES:
            raise Rfd4ConfigError(f"{label}.content: exceeds the {MAX_INLINE_FILE_BYTES // (1024 * 1024)} MiB limit.")
    if not _is_bare_filename(filename):
        raise Rfd4ConfigError(f"{label}.filename: required bare filename (1-255 chars, no path separators).")
    if _looks_like_pdb_not_mmcif(content):
        raise Rfd4ConfigError(f"{label}: input looks like PDB format. RFD4-Proteina accepts mmCIF only, not PDB.")
    return {"filename": filename, "content": content}


def _build_wire_request(args):
    """Build and strictly validate the JSON request body to POST to NVIDIA."""
    if "request_file" in args:
        conflicting = set(args) & set(REQUEST_FIELDS)
        if conflicting:
            raise Rfd4ConfigError("Do not combine request_file with top-level task/input/request fields.")
        _, raw_json = _read_text_file(args["request_file"], max_bytes=MAX_REQUEST_BYTES, label="request_file")
        try:
            payload = json.loads(raw_json)
        except ValueError:
            raise Rfd4ConfigError("request_file: file is not valid JSON.") from None
        if not isinstance(payload, dict):
            raise Rfd4ConfigError("request_file: top-level JSON value must be an object.")
    else:
        if "task" not in args or "input" not in args:
            raise Rfd4ConfigError("Supply task and input, or supply request_file.")
        payload = {key: args[key] for key in REQUEST_FIELDS if key in args and args[key] is not None}

    errors, _, _ = check_request(payload, require_input_files=True)
    if errors:
        raise Rfd4ConfigError("Request validation failed: " + " ".join(errors))

    wire = dict(payload)
    source = dict(payload["input"])
    if source["format"] == "annotated_cif":
        source["file"] = _materialize_inline_file(source["file"], "request.input.file")
    else:
        source["files"] = [
            _materialize_inline_file(item, f"request.input.files[{idx}]")
            for idx, item in enumerate(source["files"])
        ]
    wire["input"] = source

    encoded = json.dumps(wire, ensure_ascii=False).encode("utf-8")
    if len(encoded) > MAX_REQUEST_BYTES:
        raise Rfd4ConfigError(
            f"Serialized request is {len(encoded)} bytes, exceeding the {MAX_REQUEST_BYTES}-byte (32 MiB) limit."
        )
    return wire, encoded


def check_request(request, *, require_input_files=False):
    """Check a proposed request against the documented facts. Nothing is sent or submitted."""
    errors, checked, unchecked = [], [], []
    if not isinstance(request, dict):
        return ["request: expected an object."], checked, unchecked
    for name in sorted(set(request) - set(REQUEST_FIELDS), key=str):
        # Echo a field name only when it is plain text, so reports stay safe to print.
        label = name if isinstance(name, str) and re.fullmatch(r"[A-Za-z0-9_.-]{1,64}", name) else "(unnamed)"
        errors.append(f"request.{label}: undocumented request field.")
    task = request.get("task")
    if task not in TASKS:
        errors.append("request.task: required; use one documented identifier: " + ", ".join(TASKS) + ".")
    checked.append("task")
    source = request.get("input")
    if not isinstance(source, dict) or source.get("format") not in INPUT_FORMATS:
        errors.append("request.input.format: required; use annotated_cif or condition_spec.")
    elif require_input_files:
        if source["format"] == "annotated_cif":
            if not isinstance(source.get("file"), dict):
                errors.append("request.input.file: required for annotated_cif input.")
        else:
            if not isinstance(source.get("spec"), dict):
                errors.append("request.input.spec: required object for condition_spec input.")
            files = source.get("files")
            if not isinstance(files, list) or not files:
                errors.append("request.input.files: required non-empty array for condition_spec input.")
    checked.append("input.format")
    partial = request.get("partial")
    if task == "partial_diffusion" and not isinstance(partial, dict):
        errors.append("request.partial: required by the partial_diffusion task.")
    elif task != "partial_diffusion" and partial is not None:
        errors.append("request.partial: rejected for every task other than partial_diffusion.")
    checked.append("partial")
    for name in ("sampling", "search", "metrics", "output"):
        if name in request and request[name] is not None and not isinstance(request[name], dict):
            errors.append(f"request.{name}: expected an object.")
    sampling = request.get("sampling")
    if isinstance(sampling, dict):
        for field, minimum, maximum in SAMPLING_BOUNDS:
            if field in sampling and sampling[field] is not None:
                checked.append("sampling." + field)
                if not _is_integer(sampling[field], minimum, maximum):
                    limit = f"from {minimum}" + (f" to {maximum}" if maximum is not None else " upward")
                    errors.append(f"request.sampling.{field}: expected a whole number {limit}.")
        if "recycle_strategy" in sampling and sampling["recycle_strategy"] is not None:
            checked.append("sampling.recycle_strategy")
            if sampling["recycle_strategy"] not in RECYCLE_STRATEGIES:
                errors.append("request.sampling.recycle_strategy: use one documented strategy: "
                              + ", ".join(RECYCLE_STRATEGIES) + ".")
        if (sampling.get("recycle_strategy") is not None and sampling.get("recycle_schedule") is not None):
            checked.append("sampling.recycle_schedule")
            errors.append("request.sampling: recycle_strategy and recycle_schedule cannot be combined.")
    search = request.get("search")
    if isinstance(search, dict):
        checked.append("search")
        for req in ("step_checkpoints", "reward_metrics_tags", "weights"):
            if req not in search or not search[req]:
                errors.append(f"request.search.{req}: required when search is enabled.")
    output = request.get("output")
    if isinstance(output, dict):
        if "structure_format" in output and output["structure_format"] not in STRUCTURE_FORMATS:
            checked.append("output.structure_format")
            errors.append("request.output.structure_format: use mmcif or none.")
        if "include_sequence" in output and type(output["include_sequence"]) is not bool:
            checked.append("output.include_sequence")
            errors.append("request.output.include_sequence: expected a boolean.")
    if not require_input_files:
        unchecked.append("Structure files, condition specs, partial start times, recycle_schedule, search, "
                         "metrics and output options are not checked.")
    return errors, checked, unchecked


def report(api_key, *, request=None, endpoint_url=None):
    """Describe the documented integration and this profile's setup without contacting NVIDIA."""
    if not api_key:
        credential = {"state": "missing", "hint": "Configure NVIDIA_API_KEY in /capabilities setup or /login for this profile."}
    elif is_nvidia_build_key(api_key):
        credential = {"state": "configured"}
    else:
        credential = {"state": "unrecognized format",
                      "hint": "The saved key is not in NVIDIA Build key format (nvapi-...). Re-enter it in /capabilities or /login."}
    result = {
        "provider": PROVIDER,
        "model": MODEL,
        "deployment": DEPLOYMENT,
        "scope": "Catalog documentation, local validation (validate_rfd4_proteina_config), and hosted API "
                 "design generation (generate_rfd4_proteina_designs) saving mmCIF outputs to the profile workspace.",
        "credential": {"variable": NVIDIA_KEY, **credential},
        "endpoint": {"url": ENDPOINT, "method": "POST", "api_version": API_VERSION},
        "tasks": TASKS,
        "documentation": DOCUMENTATION,
        "license": LICENSE,
        "terms": TERMS,
        "network_requests": 0,
    }
    errors, checked, unchecked = [], [], []
    if request is not None:
        errors, checked, unchecked = check_request(request)
    if endpoint_url is not None:
        checked.append("endpoint")
        result["endpoint_url"] = {"matches_documented": endpoint_url == ENDPOINT}
        if endpoint_url != ENDPOINT:
            errors.append("endpoint_url: not the documented NVIDIA-hosted endpoint. "
                          "SCI does not send this key to any other address.")
    result["checks"] = {"level": "invalid" if errors else "checked", "errors": errors,
                        "checked": checked, "not_checked": unchecked}
    return result


def _safe_filename(name, fallback):
    base = Path(str(name or "")).name
    cleaned = _SAFE_SEGMENT_RE.sub("_", base).strip("._")
    if not cleaned:
        cleaned = fallback
    if not cleaned.lower().endswith((".cif", ".mmcif")):
        cleaned = cleaned + ".cif"
    return cleaned[:200]


def _unique_path(directory, filename):
    candidate = directory / filename
    if not candidate.exists():
        return candidate
    stem, suffix = candidate.stem, candidate.suffix
    index = 1
    while True:
        alt = directory / f"{stem}_{index}{suffix}"
        if not alt.exists():
            return alt
        index += 1


def _resolve_output_dir(requested, task, request_id):
    workspace = _workspace_dir()
    if requested:
        dest = Path(requested).expanduser()
        dest = dest.resolve() if dest.is_absolute() else (workspace / dest).resolve()
    else:
        stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
        tag = _SAFE_SEGMENT_RE.sub("_", str(request_id or task or "run")).strip("._")[:48] or "run"
        dest = (workspace / "outputs" / "nvidia-rfd4-proteina" / f"{stamp}-{tag}").resolve()
    dest.mkdir(parents=True, exist_ok=True)
    return dest


def _format_http_error(response, api_key):
    status = response.status_code
    if status in (401, 403):
        return "NVIDIA rejected the API key or this account's access to RFD4-Proteina."
    if status == 429:
        return "NVIDIA's hosted RFD4-Proteina rate limit or trial allowance was reached."
    code, message, details = "", "", []
    try:
        body = response.json()
    except ValueError:
        body = None
    if isinstance(body, dict):
        err = body.get("error") if isinstance(body.get("error"), dict) else body
        if isinstance(err, dict):
            code = _scrub(err.get("code", ""), api_key)[:80]
            message = _scrub(err.get("message") or err.get("detail") or err.get("title") or "", api_key)[:400]
            raw_details = err.get("details")
            if isinstance(raw_details, list):
                details = [_scrub(item, api_key)[:240] for item in raw_details[:5] if item]
    parts = [f"NVIDIA RFD4-Proteina returned HTTP {status}"]
    if code:
        parts.append(f"({code})")
    headline = " ".join(parts)
    if message:
        headline += f": {message}"
    if details:
        headline += " | Details: " + "; ".join(details)
    if status == 413:
        headline += " Request is too large for the deployment (reduce replicates, search size, or structure size; do not retry blindly)."
    return headline


async def generate(transport, api_key, args):
    """Validate locally, submit one request to NVIDIA's hosted endpoint, poll 202 if needed, and save mmCIF outputs."""
    validate(args, GENERATE_SCHEMA)
    if not is_nvidia_build_key(api_key):
        raise Rfd4ConfigError(
            "Configure an NVIDIA Build API key (nvapi-...) for this profile in /capabilities or /login, then start /new."
        )
    wire, encoded = _build_wire_request(args)
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "Accept": "application/json",
        "NVCF-POLL-SECONDS": str(NVCF_POLL_SECONDS),
    }
    if args.get("include_runtime_metrics"):
        headers["X-Include-Runtime-Metrics"] = "true"

    deadline = time.monotonic() + REQUEST_TIMEOUT_SECONDS
    try:
        response = await transport.post(ENDPOINT, content=encoded, headers=headers)
        while response.status_code == 202:
            reqid = (response.headers.get("nvcf-reqid") or "").strip()
            if not _REQID_RE.fullmatch(reqid):
                raise Rfd4ApiError(
                    "NVIDIA returned HTTP 202 Accepted without a valid nvcf-reqid header to poll."
                )
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise Rfd4ApiError(
                    f"NVIDIA RFD4-Proteina request {reqid} is still running after {REQUEST_TIMEOUT_SECONDS}s. "
                    "Do not resubmit blindly."
                )
            poll_headers = {
                "Authorization": f"Bearer {api_key}",
                "Accept": "application/json",
                "NVCF-POLL-SECONDS": str(min(NVCF_POLL_SECONDS, max(1, int(remaining)))),
            }
            response = await transport.get(f"{STATUS_BASE_URL}/{reqid}", headers=poll_headers)
    except Rfd4ApiError:
        raise
    except httpx.TimeoutException:
        raise Rfd4ApiError(
            f"NVIDIA RFD4-Proteina timed out after {REQUEST_TIMEOUT_SECONDS}s. The request may still be running; "
            "do not resubmit blindly."
        ) from None
    except httpx.RequestError:
        raise Rfd4ApiError("SCI could not reach NVIDIA's hosted RFD4-Proteina endpoint.") from None

    if response.status_code != 200:
        raise Rfd4ApiError(_format_http_error(response, api_key))

    try:
        payload = response.json()
    except ValueError:
        raise Rfd4ApiError("NVIDIA RFD4-Proteina returned a non-JSON 200 response.") from None
    if not isinstance(payload, dict) or not isinstance(payload.get("designs"), list):
        raise Rfd4ApiError("NVIDIA RFD4-Proteina returned an unexpected response shape (missing designs list).")

    out_dir = _resolve_output_dir(args.get("output_folder"), payload.get("task") or wire.get("task"),
                                  payload.get("request_id"))
    output_paths = []
    compact_designs = []
    for idx, design in enumerate(payload["designs"]):
        if not isinstance(design, dict):
            continue
        item = {k: v for k, v in design.items() if k != "structure"}
        structure = design.get("structure")
        if isinstance(structure, dict) and isinstance(structure.get("content"), str) and structure["content"]:
            fallback = f"{design.get('design_id') or f'design_{idx}'}.cif"
            dest = _unique_path(out_dir, _safe_filename(structure.get("filename"), fallback))
            dest.write_text(structure["content"], encoding="utf-8")
            output_paths.append(str(dest))
            item["structure_format"] = structure.get("format", "mmcif")
            item["structure_path"] = str(dest)
            item["structure_bytes"] = len(structure["content"].encode("utf-8"))
        compact_designs.append(item)

    runtime_limits = None
    if isinstance(payload.get("runtime"), dict):
        runtime_limits = payload["runtime"].get("limits")

    summary = {
        "provider": PROVIDER,
        "model": MODEL,
        "endpoint": ENDPOINT,
        "request_id": payload.get("request_id"),
        "task": payload.get("task"),
        "duration_ms": payload.get("duration_ms"),
        "warnings": payload.get("warnings") or [],
        "schedule": payload.get("schedule"),
        "search": payload.get("search"),
        "aggregated_metrics": payload.get("aggregated_metrics") or [],
        "limits": runtime_limits,
        "output_folder": str(out_dir),
        "output_paths": output_paths,
        "design_count": len(compact_designs),
        "designs": compact_designs,
    }
    summary_path = _unique_path(out_dir, "response_summary.json")
    summary_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    summary["summary_path"] = str(summary_path)
    return summary


def handlers(api_key, transport=None):
    validate_tool = types.Tool(
        name=NVIDIA_RFD4_PROTEINA_TOOL,
        description="Return the documented record of NVIDIA's hosted RFD4-Proteina API (seven task identifiers, "
                    "endpoint, API version, links, license and trial terms) and report whether this profile's "
                    "NVIDIA Build key is configured. With `request`, check a proposed request configuration "
                    "locally without contacting NVIDIA.",
        input_schema=VALIDATE_SCHEMA,
        annotations=types.ToolAnnotations(read_only_hint=True, destructive_hint=False, open_world_hint=False),
    )
    generate_tool = types.Tool(
        name=NVIDIA_RFD4_PROTEINA_GENERATE_TOOL,
        description="Submit one validated protein, enzyme, binder, or antibody design request to NVIDIA's hosted "
                    "RFD4-Proteina trial API (POST https://health.api.nvidia.com/v1/biology/ipd/rfd4-proteina/generative). "
                    "Accepts NVIDIA's task + input (annotated_cif or condition_spec, with inline mmCIF content or local "
                    "file_path) or a local request_file JSON, plus optional sampling, partial (partial_diffusion only), "
                    "search, metrics, and output blocks. Saves returned mmCIF structures and response_summary.json into "
                    "the profile workspace outputs folder and returns the exact saved output_paths, sequences, metrics, "
                    "diagnostics, and warnings. Sends input structures to NVIDIA's hosted trial service.",
        input_schema=GENERATE_SCHEMA,
        annotations=types.ToolAnnotations(read_only_hint=False, destructive_hint=False, open_world_hint=True),
    )

    async def list_tools(ctx, params):
        return types.ListToolsResult(tools=[validate_tool, generate_tool])

    async def call_tool(ctx, params):
        try:
            arguments = params.arguments or {}
            if params.name == NVIDIA_RFD4_PROTEINA_TOOL:
                validate(arguments, VALIDATE_SCHEMA)
                result = report(api_key, request=arguments.get("request"), endpoint_url=arguments.get("endpoint_url"))
            elif params.name == NVIDIA_RFD4_PROTEINA_GENERATE_TOOL:
                if transport is None:
                    raise Rfd4ConfigError("HTTP transport is unavailable in this adapter instance.")
                result = await generate(transport, api_key, arguments)
            else:
                raise Rfd4ConfigError("This operation is unavailable.")
        except ValidationError as error:
            return types.CallToolResult(is_error=True, content=[
                types.TextContent(type="text", text="Invalid arguments: " + _scrub(error.message, api_key)[:300])
            ])
        except (Rfd4ConfigError, Rfd4ApiError) as error:
            return types.CallToolResult(is_error=True, content=[
                types.TextContent(type="text", text=_scrub(str(error), api_key))
            ])
        return types.CallToolResult(content=[types.TextContent(type="text", text=json.dumps(result))])

    return list_tools, call_tool


def server_for(api_key, transport=None):
    list_tools, call_tool = handlers(api_key, transport=transport)
    return Server("sci-nvidia-rfd4-proteina", on_list_tools=list_tools, on_call_tool=call_tool)


async def main():
    timeout = httpx.Timeout(connect=30.0, read=float(REQUEST_TIMEOUT_SECONDS), write=60.0, pool=30.0)
    async with httpx.AsyncClient(timeout=timeout, follow_redirects=False) as transport:
        server = server_for(os.environ.get(NVIDIA_KEY), transport=transport)
        async with stdio_server() as (reader, writer):
            await server.run(reader, writer, server.create_initialization_options())


if __name__ == "__main__":
    asyncio.run(main())
