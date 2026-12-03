"""Bind validation to the uploaded bytes and owning profile, never to a filename claim."""

import hashlib
import json
from pathlib import Path
import tempfile

from .auth import current_key, fingerprint
from .contracts import ContractStore, ValidationReport
from .file_validation import MAX_FILE_BYTES, validate_file
from .receipt_store import ReceiptStore, ReceiptStorageError, GUIDANCE

VALIDATOR_VERSION = "enzyme-inputs-v2"

def _receipt_key(job, field, storage_path):
    digest = hashlib.sha256(json.dumps([job, field, storage_path]).encode()).hexdigest()
    return "upload:" + digest


def _contract_digest(store, job, field=None):
    def runtime_fields(value):
        if isinstance(value, dict):
            return {key: runtime_fields(item) for key, item in value.items()
                    if key not in {"description", "notes", "source", "coverage", "evidence"}}
        if isinstance(value, list):
            return [runtime_fields(item) for item in value]
        return value
    rules = store.files.get(job, {}).get("files", {})
    selected = {field: rules[field]} if field in rules else rules
    if any(rule.get("structure_profile") or rule.get("inventory_kind") or rule.get("semantic_values")
           or rule.get("sequence_validation") for rule in selected.values()):
        # File receipts depend on their actual checks, not unrelated sampling
        # defaults, documentation, or a different uploaded file's schema.
        properties = {}
        for rule in selected.values():
            for name in rule.get("validation_context", []):
                prop = store.tools[job]["request_schema"]
                for part in name.split("."):
                    prop = prop.get("properties", {}).get(part, {})
                properties[name] = prop
        inputs = [VALIDATOR_VERSION, selected, properties]
        if job == "Mol_Probity" and "input_path" in selected:
            inputs.append(store.limits.get(job, {}).get("ligand_bundle"))
    else:
        inputs = [store.tools[job]["request_schema"], store.files.get(job), store.limits.get(job)]
    return hashlib.sha256(json.dumps(runtime_fields(inputs), sort_keys=True).encode()).hexdigest()


def _context(rule, payload):
    if rule.get("structure_profile") == "Enzyme_RFD3":
        from .enzyme_validation import prepare_rfd3_payload
        # Bind receipts to effective file-dependent selections, not the caller's
        # optional-field spelling before the same submit preparation runs.
        payload = prepare_rfd3_payload(payload, "receipt-context")
    result = {}
    for name in {*rule.get("values_by_field", {}), *rule.get("validation_context", [])}:
        value = payload
        for part in name.split("."):
            value = value.get(part) if isinstance(value, dict) else None
        result[name] = value
    return result


def decision(report, approved):
    if report.errors:
        return {"error": "Input validation failed; no upload or job submission was performed.",
                "stage": "validation", "status": "not_started", "validation": report.as_dict(),
                "safe_to_retry": False}
    if report.warnings and approved is None:
        from tools.approval import _yolo_active
        if _yolo_active():
            approved = True
            report.info.append("YOLO mode permits these partial checks without another approval; warnings remain unverified.")
    if report.warnings and approved is not True:
        return {"error": "Validation is partial, not failed. Review the unchecked aspects and ask for explicit best-effort approval.",
                "stage": "validation", "status": "approval_required", "approval_required": True,
                "validation": report.as_dict(), "safe_to_retry": False}
    return None


def validated_upload(local_path, job, field, payload, approved, upload):
    store = ContractStore()
    try:
        rule = store.file_rule(job, field)
    except ValueError as exc:
        return {"error": str(exc), "stage": "validation", "status": "not_started",
                "uploaded": False, "submitted": False, "safe_to_retry": False}
    source = Path(local_path).expanduser()
    report = ValidationReport()
    if source.is_symlink() or not source.is_file() or not 0 < source.stat().st_size <= MAX_FILE_BYTES:
        report.errors.append("Input must be a nonempty regular file within the connector's 256 MiB inspection budget.")
        return decision(report, approved)
    # Validate and upload one private snapshot; a changed original cannot invalidate the check.
    with tempfile.TemporaryDirectory(prefix="sci-boltzmann-input-") as temporary:
        snapshot = Path(temporary) / source.name
        with source.open("rb") as incoming, snapshot.open("wb") as outgoing:
            copied = 0
            while chunk := incoming.read(1024 * 1024):
                copied += len(chunk)
                if copied > MAX_FILE_BYTES:
                    report.errors.append("Input grew beyond the inspection budget while being read.")
                    return decision(report, approved)
                outgoing.write(chunk)
        report = validate_file(snapshot, rule, payload)
        blocked = decision(report, approved)
        if blocked:
            return blocked
        digest = hashlib.sha256(snapshot.read_bytes()).hexdigest()
        from agent.specialist_assignment import check_input
        mismatch = check_input(source, digest)
        if mismatch:
            report.errors.append(mismatch)
            return decision(report, approved)
        receipt = {"authorization": fingerprint(current_key()), "sha256": digest,
                   "contract": _contract_digest(store, job, field), "context": _context(rule, payload),
                   "validation": report.as_dict(), "inventory": report.inventory}
        receipts = ReceiptStore()
        try:
            from agent.specialist_assignment_bindings import needs_input_binding, record_input_binding
            if needs_input_binding('boltzmann_submit', ('experiment_data', field), sha256=digest, selectors={'job_name': job}):
                reusable = receipts.reusable_upload(receipt, lambda value: _receipt_key(job, field, value))
                if reusable:
                    storage, identity = reusable
                    record_input_binding('boltzmann_submit', ('experiment_data', field), storage,
                                         sha256=digest, selectors={'job_name': job})
                    return {'s3_path': storage, 'stage': 'upload', 'status': 'uploaded', 'sha256': digest,
                            'receipt_id': identity, 'reused': True, 'validation': report.as_dict()}
            reservation = receipts.reserve_upload(receipt)
        except ReceiptStorageError as exc:
            return {"error": str(exc), "stage": "receipt_reservation", "status": "not_started",
                    "uploaded": False, "submitted": False, "safe_to_retry": False}
        from .assignment_evidence import stopped
        if stopped():
            return {'error': 'Execution stopped before upload. Its unused reservation is retained for reconciliation.',
                    'status': 'not_started', 'uploaded': False, 'receipt_id': reservation}
        try:
            storage = upload(str(snapshot))
        except Exception:
            return {"error": "Upload outcome is unknown; its receipt reservation is retained. " + GUIDANCE,
                    "stage": "upload", "status": "unknown", "receipt_id": reservation, "safe_to_retry": False}
    if isinstance(storage, dict):
        return {**storage, "receipt_id": reservation,
                "receipt_storage_note": "Upload reservation retained because its outcome is unresolved. " + GUIDANCE}
    if not isinstance(storage, str) or not storage:
        return {"error": "Upload response omitted its storage reference. " + GUIDANCE,
                "stage": "upload", "status": "unknown", "receipt_id": reservation, "safe_to_retry": False}
    try:
        if report.inventory.get("kind") == "structure" and not storage.lower().endswith(".zip"):
            # Workers derive single-candidate IDs from the downloaded object name,
            # which the upload service may have renamed. ZIP member IDs are stable.
            from .boltzyme_tools_input_structure_validation import _candidate_id
            summary = report.inventory["data"]
            if len(summary.get("candidates", [])) == 1:
                summary["candidates"][0]["candidate_id"] = _candidate_id(storage, rule["structure_profile"])
        receipts.complete_upload(reservation, _receipt_key(job, field, storage), storage, receipt)
        record_input_binding('boltzmann_submit', ('experiment_data', field), storage,
                             sha256=digest, selectors={'job_name': job})
    except (OSError, ValueError, RuntimeError):
        return {"error": "File uploaded, but finalizing its reserved receipt failed. No job was submitted. " + GUIDANCE,
                "stage": "upload", "status": "partial", "s3_path": storage,
                "uploaded": True, "receipt_id": reservation, "safe_to_retry": False}
    return {"s3_path": storage, "stage": "upload", "status": "uploaded", "sha256": digest,
            "receipt_id": reservation, "validation": report.as_dict()}


def preflight_submission(job, payload):
    if job == "Mol_Probity" and isinstance(payload, dict):
        from .enzyme_validation import prepare_molprobity_payload
        payload = prepare_molprobity_payload(payload)
    store = ContractStore()
    report = store.validate_payload(job, payload)
    # Internal only: not included in ValidationReport.as_dict() or model prompts.
    report.upload_receipt_ids = []
    if report.errors:
        return report
    inventories = {}
    for field, prop in store.file_fields(job).items():
        storage = payload.get(field)
        if not storage:
            continue
        is_file_list = prop.get("type") == "array" and prop["x-input-kind"] in {"file", "artifact"}
        if is_file_list and isinstance(storage, list):
            references = storage
        elif prop["x-input-kind"] == "file_or_value" and not isinstance(storage, str):
            # Inline object/array modes were already validated by the request schema.
            continue
        elif isinstance(storage, list):
            report.errors.append(f"{field}: expected one file reference, not a list.")
            continue
        else:
            references = [storage]
        rule = store.files.get(job, {}).get("files", {}).get(field, {})
        if rule.get("execution_blocked"):
            report.errors.append(f"{field}: this input is explicitly blocked pending an approved validator.")
            continue
        list_inventories = []
        for index, reference in enumerate(references):
            label = f"{field}[{index}]" if is_file_list else field
            if not isinstance(reference, str):
                report.errors.append(f"{label}: expected a file reference string.")
                continue
            if reference.startswith(("/", "~/", "file:")):
                report.errors.append(f"{label}: upload the local file before submitting; local paths are not platform references.")
                continue
            try:
                receipt, identity = ReceiptStore().find(_receipt_key(job, field, reference))
            except ReceiptStorageError as exc:
                report.errors.append(str(exc))
                continue
            if receipt and identity:
                # Retention is not an authorization grant. If the user approves
                # best-effort reuse after a key change, still track the referenced evidence.
                report.upload_receipt_ids.append(identity)
            if prop["x-input-kind"] == "file_or_value" and not receipt:
                # Inline values are an explicitly documented mode, not inferred from
                # the field's name or filename extension. Uploaded references retain receipts.
                report.warnings.append(f"{label}: no upload receipt; confirm this is the documented inline value or an authorized platform reference.")
                continue
            if prop["x-input-kind"] == "artifact" and not receipt:
                report.warnings.append(f"{label}: confirm this reference came from the authorized upstream job; no new local upload is required.")
                continue
            if not receipt or receipt.get("authorization") != fingerprint(current_key()):
                report.warnings.append(f"{label}: no current-profile validation receipt for this reference. Contents were not checked; confirm its authorized provenance and best-effort use.")
                continue
            if receipt.get("contract") != _contract_digest(store, job, field) or receipt.get("context") != _context(rule, payload):
                report.errors.append(f"{label}: validation rules or dependent inputs changed; validate and upload again.")
            else:
                # Inventories and warnings are trusted only with the same profile,
                # validator semantics and relevant parameter context as the upload.
                list_inventories.append(receipt.get("inventory", {}))
                report.warnings.extend(receipt["validation"]["warnings"])
                report.info.extend(receipt["validation"].get("info", []))
        if is_file_list:
            inventories[field] = list_inventories
        elif list_inventories:
            inventories[field] = list_inventories[0]
    if not report.errors and job == "Catalytic_Geometry":
        from .enzyme_validation import validate_joint_files
        validate_joint_files(payload, inventories, report)
    return report
