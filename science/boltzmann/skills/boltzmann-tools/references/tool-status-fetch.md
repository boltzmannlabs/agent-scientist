# Boltzmann job status and error diagnostics

This protocol is for `platform_tools` only. It does not alter Omics routing,
Omics checkpoints, or conversation memory.

`boltzmann_status` (the `fetch_status` helper) polls the live Boltzmann result
endpoint. Its `(job_name, doc_id)` pair and returned terminal status are
authoritative for the current state of the submitted job.

## Live status diagnostics

When `boltzmann_status` receives a terminal `failed` or `error` response,
summarize its sanitized diagnostic.

The status result preserves the service's `status`, `info` (including nested
`info.info` and the traceback in `info.message`), and top-level `message` when
present. Credentials and diagnostic URLs are redacted, not stack frames or
exception descriptions. Use these diagnostics to explain the failure; do not
claim that reporting a traceback repairs the worker.

The result endpoint can return documented `pending`, `running` or `failed` job
dictionaries with HTTP 404. Those recognized bodies retain their job state. HTTP
codes are not included in the agent-facing status result. Authentication failures
and unrecognized, malformed or missing responses still mean the job outcome
could not be checked, not a fabricated failure or success.

Polling retains the original service message. If its window expires, `timeout`
and `polling_message` explain the polling limit separately; keep tracking the
same `job_name` and `doc_id`, never automatically resubmit the scientific job.

## Submission and upload errors

Service errors also preserve returned `info`, including `info.info` and the full
traceback in `info.message`, plus top-level `message` and validation `detail`.
Credentials and diagnostic URLs are redacted; HTTP status codes are not part of
the agent-facing error dictionary. Missing diagnostics stay absent: never claim
a traceback was returned when the backend supplied only a short message.

For submission errors, `status: unknown` describes the unconfirmed job outcome.
`service_status`, when present, preserves the service response's own status;
it is not evidence that a scientific worker ran or that no job was created.
For example, `Failed to calculate credits` identifies the reported service stage,
not the exact cause, insufficient balance, or a completed CatPred negative test.
Without a job ID, reconcile the attempt rather than fetching an invented ID or
automatically submitting again.
