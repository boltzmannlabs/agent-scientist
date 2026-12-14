# tools.py — unified plugin tool handlers
# 5 handlers: 4 from sci-service (with server-side logging) + boltzmann_log_workflow from hermomics

import json
import os
import re
import time
import uuid
from copy import deepcopy
from datetime import datetime, timezone
from agent.memory_provider import spawn_context_thread

from .nodeapi_helpers import (
    submit_request,
    fetch_status,
    download_from_signed_url,
    file_upload,
    fetch_tool_log,
)
from .auth import current_key, require_authorized
from .authentication import VerificationUnavailable
from .contracts import ContractStore
from .preflight import decision, preflight_submission, validated_upload
from .receipt_store import ReceiptStore, ReceiptStorageError, GUIDANCE
from .output_paths import output_directory

# Permanently retired platform jobs. Keep this enforcement at the submission
# boundary so stale conversations or manually supplied job names cannot invoke
# tools that are no longer part of Agent Scientist.
_RETIRED_JOB_NAMES = frozenset({
    "AntiBMPNN",
    "Antibody_Backbone_to_Sequence_Generation",
    "Antibody_Numbering",
    "Backbone_Generation",
    "CDR_Generator",
    "Cat_Pred",
    "Clean",
    "Enzyme_RFD3",
    "Enzymes",
    "Evobind",
    "Fragment_based_generation_Inference",
    "Function_Based_Enzyme_Generation",
    "Insilico_Directed_Evolution",
    "Ligand_MPNN",
    "MegaDock",
    "Merge_Substructure",
    "Mol_Probity",
    "Motiff_Scaffolding",
    "Multimer_Structure_Prediction",
    "Pep_Patch",
    "Placer",
    "Prodigy",
    "Protein_Structure_Prediction",
    "RC_Plot",
    "Random_Controlled_Mutagenesis",
    "Sequence_based_peptide_generation",
    "Solublempnn",
    "Substructures",
    "Synergy_Prediction",
    "Thermal_MPNN",
    "Uncondtional_Sampling",
    "Vaccines",
    "act_seek",
    "boltzgen",
    "cyclic_binder",
    "deepallo",
    "enzycontrol",
    "igdesign",
    "ipsae-protein",
    "kcat_km",
    "kcatnet",
    "peptiverse",
    "ppiflowantibody",
    "ppiflowmonomer",
    "ppiflownanobody",
    "ppiflowprotein",
    "pxdesigninfer",
    "pxdesignpipeline",
    "rfdiffusion_proteinmpnn",
    "stability-binding-ddg",
    "tm_align",
})

# ───────────────────────────────────────────────
# Tool-level timeouts (env var override, sensible defaults)
# ───────────────────────────────────────────────

_TOOL_TIMEOUTS = {
    "boltzmann_submit":        int(os.getenv("TOOL_TIMEOUT_SUBMIT", "120")),       # 2 min
    "boltzmann_status":        None,  # Poll until terminal/interrupt; each HTTP request remains bounded.
    "boltzmann_download":      int(os.getenv("TOOL_TIMEOUT_DOWNLOAD", "300")),     # 5 min (large files)
    "boltzmann_upload":        int(os.getenv("TOOL_TIMEOUT_UPLOAD", "180")),       # 3 min
    "boltzmann_fetch_tool_log": int(os.getenv("TOOL_TIMEOUT_FETCH_LOG", "120")),
}


def _run_with_timeout(fn, tool_name: str, kwargs: dict):
    """Run fn(**kwargs) with a tool-level timeout.

    Status owns its interruptible polling wait. Other operations retain bounded
    deadlines and report an unresolved outcome on timeout, never permission to retry.
    """
    try:
        require_authorized()
    except VerificationUnavailable as exc:
        # Nothing was submitted, so a transient verification failure leaves the tool safe to run again.
        return json.dumps({"error": str(exc), "authorization_required": False,
                           "verification_failure": exc.failure_kind, "http_status": exc.http_status,
                           "status": "not_started", "safe_to_retry": exc.retryable})
    except PermissionError as exc:
        return json.dumps({"error": str(exc), "authorization_required": True})
    timeout = _TOOL_TIMEOUTS.get(tool_name, 300)
    result_holder = [None]
    error_holder = [None]

    def _worker():
        try:
            result_holder[0] = fn(**kwargs)
        except Exception as exc:
            error_holder[0] = exc

    thread = None
    if timeout is None:
        _worker()  # Stay on the interrupt-tracked foreground tool thread.
    else:
        thread = spawn_context_thread(_worker, name=f"boltzmann-{tool_name}")
        thread.start()
        thread.join(timeout=timeout)

    if thread is not None and thread.is_alive():
        # Thread is still running — it timed out
        print(f"[{tool_name}] Timed out after {timeout}s")
        return json.dumps({
            "error": f"{tool_name} timed out after {timeout}s. Its request may still be running. Do not repeat a submission or upload; check the existing job or ask the user to reconcile its outcome.",
            "stage": tool_name.removeprefix("boltzmann_"),
            "status": "unknown",
            "job_name": kwargs.get("job_name"),
            "doc_id": kwargs.get("doc_id"),
            "safe_to_retry": False,
            "timeout": True,
            "timeout_seconds": timeout,
        })

    if error_holder[0] is not None:
        from .results import safe_detail
        exc = error_holder[0]
        return json.dumps({"error": safe_detail(str(exc), current_key()) or "Boltzmann operation failed.",
                           "stage": tool_name.removeprefix("boltzmann_"), "status": "unknown",
                           "safe_to_retry": False})

    return result_holder[0]


def _get_api_key():
    """Resolve the API key at call time from the active profile scope."""
    return current_key()


def _get_conv_id(kwargs):
    return kwargs.get("conv_id") or ""


def _generated_experiment_name(job_name, experiment_data):
    """Build a readable, unique platform label without asking the user for one."""
    display_name = str(job_name).replace("_", " ").strip()
    try:
        display_name = ContractStore().tool(job_name).get("display_name") or display_name
    except (ValueError, OSError):
        pass
    context = ""
    if isinstance(experiment_data, dict):
        for key in ("ec_number", "gene_id", "target_name", "protein_id", "project"):
            value = experiment_data.get(key)
            if isinstance(value, str) and value.strip():
                context = re.sub(r"[\x00-\x1f\x7f]+", " ", value).strip()[:40]
                if context:
                    break
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%SZ")
    suffix = f"{timestamp} - {uuid.uuid4().hex[:6]}"
    label = re.sub(r"\s+", " ", " - ".join(part for part in (display_name, context) if part))
    return f"{label[:120 - len(suffix) - 3].rstrip()} - {suffix}"


# ───────────────────────────────────────────────
# Boltzmann platform tools (from sci-service, with server-side logging)
# ───────────────────────────────────────────────

def _handle_boltzmann_submit_inner(**kwargs):
    """Inner logic — extracted so _run_with_timeout can wrap it."""
    job_name = kwargs.get("job_name")
    experiment_data = kwargs.get("experiment_data")
    experiment_name = kwargs.get("experiment_name")

    if isinstance(experiment_data, str):
        try:
            experiment_data = json.loads(experiment_data)
        except json.JSONDecodeError:
            return json.dumps({"error": "experiment_data must be an object, not a JSON string"})

    if isinstance(experiment_data, dict) and "experiment_name" in experiment_data:
        experiment_data = dict(experiment_data)
        embedded_name = experiment_data.pop("experiment_name", None)
        if not experiment_name:
            experiment_name = embedded_name

    if isinstance(experiment_name, str):
        experiment_name = experiment_name.strip() or None

    missing = []
    if not job_name:
        missing.append("job_name")
    if isinstance(job_name, str) and job_name in _RETIRED_JOB_NAMES:
        return json.dumps({
            "error": f"The Boltzmann tool `{job_name}` has been permanently removed and cannot be submitted.",
            "removed_tool": True,
            "job_name": job_name,
            "status": "not_started",
            "submitted": False,
        })
    if not experiment_data:
        missing.append("experiment_data")
    if missing:
        return json.dumps({"error": f"Missing required arguments: {', '.join(missing)}"})
    prepared = experiment_data  # the payload as given, before any job-specific preparation

    from .assignment_evidence import check, save
    mismatch = check('boltzmann_submit', {**kwargs, 'job_name': job_name, 'experiment_data': experiment_data,
                                         'experiment_name': experiment_name})
    if mismatch:
        return json.dumps(mismatch)

    from .job_continuation import replay_error
    duplicate = replay_error(job_name, experiment_data)
    if duplicate:
        return json.dumps(duplicate)

    if not experiment_name:
        experiment_name = _generated_experiment_name(job_name, experiment_data)

    if job_name == "Enzyme_RFD3" and isinstance(experiment_data, dict):
        from .enzyme_validation import prepare_rfd3_payload
        experiment_data = prepare_rfd3_payload(experiment_data, experiment_name)
    if job_name == "kcat_km" and isinstance(experiment_data, dict):
        # The worker requires a run label distinct from the outer routing name.
        experiment_data = deepcopy(experiment_data)
        experiment_data.setdefault("job_name", experiment_name)
    if job_name == "Mol_Probity" and isinstance(experiment_data, dict):
        from .enzyme_validation import prepare_molprobity_payload
        experiment_data = prepare_molprobity_payload(experiment_data)

    report = preflight_submission(job_name, experiment_data)
    blocked = decision(report, kwargs.get("allow_partial_validation"))
    if blocked:
        if isinstance(blocked, dict):
            blocked["experiment_name"] = experiment_name
        return json.dumps(blocked)

    # Validation accepted this payload: only now may it become the job's frozen rule.
    from .assignment_evidence import admit_payload
    refused = admit_payload(job_name, prepared)
    if refused:
        if isinstance(refused, dict):
            refused["experiment_name"] = experiment_name
        return json.dumps(refused)

    conv_id = _get_conv_id(kwargs)
    token = _get_api_key()

    receipts = ReceiptStore()
    try:
        attempt = receipts.begin_submission(job_name, getattr(report, "upload_receipt_ids", []), experiment_name,
                                            payload=experiment_data)
        save(attempt, required=True, job_name=job_name, experiment_name=experiment_name,
             state='unknown', doc_id=None)
    except ReceiptStorageError as exc:
        return json.dumps({"error": str(exc), "stage": "receipt_reservation", "status": "not_started",
                           "submitted": False, "safe_to_retry": False,
                           "experiment_name": experiment_name})
    # Pending references are durable BEFORE the request. A timeout/crash cannot
    # leave these uploads looking unused and therefore eligible for expiration.
    from .assignment_evidence import stopped
    if stopped():
        return json.dumps({'error': 'Execution stopped before submission. Reconcile the reserved attempt; no request sent.',
                           'status': 'not_started', 'submitted': False, 'receipt_attempt_id': attempt})
    doc_id = submit_request(experiment_data, job_name, experiment_name, token=token, conv_id=conv_id)

    # Allow the auto-logged pending write to propagate before the next tool
    # call triggers another read-modify-write (critical for multi-step workflows).
    time.sleep(1)

    # submit_request now returns an error dict on auth failures instead of raising
    if isinstance(doc_id, dict) and "error" in doc_id:
        return json.dumps({**doc_id, "receipt_attempt_id": attempt,
                           "experiment_name": experiment_name})

    if not isinstance(doc_id, str) or not doc_id:
        return json.dumps({"error": "Submission did not return a valid job ID. Do not resubmit; reconcile its outcome.",
                           "status": "unknown", "receipt_attempt_id": attempt, "safe_to_retry": False,
                           "experiment_name": experiment_name})
    receipt_warning = None
    effect_warning = save(attempt, job_name=job_name, doc_id=doc_id, state='accepted')
    try:
        receipts.accept_submission(attempt, doc_id)
    except ReceiptStorageError as exc:
        receipt_warning = "Job accepted, but saving its receipt/job link failed. Do not resubmit; unresolved entries cannot be cleaned. " + str(exc)

    return json.dumps({"doc_id": doc_id, "job_name": job_name, "experiment_name": experiment_name,
                       "stage": "submit", "status": "accepted", "validation": report.as_dict(),
                       "receipt_attempt_id": attempt,
                       **({"receipt_storage_warning": receipt_warning} if receipt_warning else {}),
                       **({'assignment_evidence_warning': effect_warning} if effect_warning else {}),
                       "message": "Job accepted, not completed. Poll this job; do not submit again."})


def handle_boltzmann_submit(**kwargs):
    return _run_with_timeout(_handle_boltzmann_submit_inner, "boltzmann_submit", kwargs)


def _handle_boltzmann_status_inner(**kwargs):
    """Inner logic — extracted so _run_with_timeout can wrap it."""
    job_name = kwargs.get("job_name")
    doc_id = kwargs.get("doc_id")
    if not job_name or not doc_id:
        missing = [k for k in ("job_name", "doc_id") if not kwargs.get(k)]
        return json.dumps({"error": f"Missing required arguments: {', '.join(missing)}. You must provide the job_name and doc_id returned by boltzmann_submit."})
    from .assignment_evidence import tracked_job, observe_outputs
    if not tracked_job(job_name, doc_id):
        return json.dumps({'error': 'This job is not recorded for the execution assignment. Reconcile its provenance '
                          'instead of substituting historical results.', 'status': 'not_started'})

    conv_id = _get_conv_id(kwargs)
    token = _get_api_key()
    output_folder = str(output_directory(kwargs.get("output_folder")))

    # Always refresh from the service: completed responses may contain expiring
    # signed artifact URLs. A terminal-state cache is not an artifact URL cache.
    result = fetch_status(job_name, doc_id, token=token, conv_id=conv_id, output_folder=output_folder,
                          wait_until_terminal=True)
    try:
        ReceiptStore().observe(job_name, doc_id, result)
        warning = observe_outputs(job_name, doc_id, result)
        if warning:
            raise ReceiptStorageError(warning)
    except ReceiptStorageError:
        # Keep the remote result and ID, even when local bookkeeping fails.
        if isinstance(result, dict):
            result = {**result, "receipt_storage_warning":
                      "Job status was retrieved, but receipt tracking or cleanup failed. " + GUIDANCE}

    # Allow the auto-logged terminal write to propagate before the next tool
    # call triggers another read-modify-write (critical for multi-step workflows).
    time.sleep(1)

    # fetch_status now returns an error dict on auth failures instead of raising
    if isinstance(result, dict) and "error" in result:
        return json.dumps(result)

    if isinstance(result, dict):
        return json.dumps({**result, "output_folder": output_folder})
    return result


def handle_boltzmann_status(**kwargs):
    return _run_with_timeout(_handle_boltzmann_status_inner, "boltzmann_status", kwargs)


def _handle_boltzmann_download_inner(**kwargs):
    """Inner logic — extracted so _run_with_timeout can wrap it."""
    download_url = kwargs.get("download_url")
    if not download_url:
        return json.dumps({"error": "Missing required argument: download_url"})
    from .assignment_evidence import download_origin
    try:
        provenance = download_origin(download_url)
    except ReceiptStorageError as exc:
        return json.dumps({'error': str(exc), 'status': 'not_started'})
    try:
        output_folder = str(output_directory(kwargs.get("output_folder")))
        os.makedirs(output_folder, exist_ok=True)
    except (OSError, ValueError) as exc:
        from .results import safe_detail
        return json.dumps({"error": "Download was not started: cannot prepare the output directory. "
                           + safe_detail(str(exc), current_key()),
                           "stage": "download", "status": "not_started"})
    token = _get_api_key()
    result = download_from_signed_url([download_url], output_folder, token=token)
    if isinstance(result, dict):
        from plugins.boltzmann.specialists.assignment import current_assignment, record_artifacts
        if current_assignment() is not None:
            try:
                record_artifacts(result.get('output_paths', []), **provenance)
            except (OSError, ValueError, RuntimeError) as exc:
                result['assignment_evidence_warning'] = ('Downloaded artifacts could not be recorded (' +
                    type(exc).__name__ + '). Preserve these files and reconcile their provenance before auditing.')
        return json.dumps({**result, "output_folder": output_folder})
    return result


def handle_boltzmann_download(**kwargs):
    return _run_with_timeout(_handle_boltzmann_download_inner, "boltzmann_download", kwargs)


def _handle_boltzmann_upload_inner(**kwargs):
    """Inner logic — extracted so _run_with_timeout can wrap it."""
    local_path = kwargs.get("local_path")
    if not local_path:
        return json.dumps({"error": "Missing required argument: local_path"})
    job, field = kwargs.get("job_name"), kwargs.get("input_field")
    if not job or not field:
        return json.dumps({"error": "Provide job_name and input_field so the actual upload can be checked against its intended use.",
                           "stage": "validation", "status": "not_started"})
    from .assignment_evidence import check
    mismatch = check('boltzmann_upload', kwargs)
    if mismatch:
        return json.dumps(mismatch)
    token = _get_api_key()
    result = validated_upload(local_path, job, field, kwargs.get("experiment_data") or {},
                              kwargs.get("allow_partial_validation"),
                              lambda snapshot: file_upload(snapshot, token=token))
    return json.dumps(result)


def handle_boltzmann_upload(**kwargs):
    return _run_with_timeout(_handle_boltzmann_upload_inner, "boltzmann_upload", kwargs)


# ───────────────────────────────────────────────
# Read-only durable tool log lookup
# ───────────────────────────────────────────────

def _handle_boltzmann_fetch_tool_log_inner(**kwargs):
    collection = kwargs.get("collection")
    job_name = kwargs.get("job_name")
    experiment_id = kwargs.get("experiment_id")
    try:
        if not experiment_id:
            raise ValueError("Missing required argument: experiment_id.")
        if job_name:
            resolved = ContractStore().diagnostic_collection(job_name)
            if collection and collection != resolved:
                raise ValueError(f"Collection conflicts with the documented mapping for {job_name}: {resolved}.")
            collection = resolved
        elif not collection:
            raise ValueError("Provide job_name for documented collection resolution, or a verified collection.")
    except ValueError as exc:
        return json.dumps({"error": str(exc), "stage": "diagnostic_lookup", "status": "not_started",
                           "job_name": job_name, "experiment_id": experiment_id,
                           "note": "Only diagnostic lookup stopped; the submitted job's outcome is unchanged."})
    result = fetch_tool_log(collection, experiment_id, token=_get_api_key())
    return json.dumps(result) if isinstance(result, dict) else result


def handle_boltzmann_fetch_tool_log(**kwargs):
    return _run_with_timeout(
        _handle_boltzmann_fetch_tool_log_inner,
        "boltzmann_fetch_tool_log",
        kwargs,
    )
