"""Schemas for the tools-only Boltzmann integration."""

SCHEMAS = [
    {
        "name": "boltzmann_find_tool",
        "description": (
            "Search the Boltzmann scientific tool catalog and return exact contracts "
            "(job_name, request_schema, file_rules, input_limits). Call this BEFORE "
            "boltzmann_upload or boltzmann_submit whenever selecting a Boltzmann tool, "
            "especially when the user names a specific tool or algorithm. Pure local "
            "read-only lookup; never submits jobs or incurs charges."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "Tool name, alias, keyword, or task description to match across all Boltzmann tools (case- and separator-insensitive).",
                },
                "job_name": {
                    "type": "string",
                    "description": "Exact job_name to retrieve its full request_schema, file_rules, and input_limits.",
                },
            },
            "required": [],
            "additionalProperties": False,
        },
    },
    {
        "name": "boltzmann_submit",
        "description": (
            "Submit one validated platform-tools job. First resolve the exact job_name and "
            "contract with boltzmann_find_tool and load skill_view(name='boltzmann:tools'). "
            "Always use the exact tool the user named; never silently substitute a sibling tool. "
            "Never resubmit after an ambiguous timeout."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "job_name": {
                    "type": "string",
                    "description": "Exact job_name from the selected Boltzmann contract.",
                },
                "experiment_data": {
                    "type": "object",
                    "description": "Complete payload matching that job's documented schema.",
                },
                "experiment_name": {
                    "type": "string",
                    "description": "Optional platform label. Omit it for an automatically generated readable name, or pass the exact name requested by the user.",
                },
                "allow_partial_validation": {
                    "type": "boolean",
                    "description": "Omit to follow session policy: YOLO permits partial checks; normal mode asks. Explicit false requires approval even in YOLO (use when the user requires a validation approval gate). True records an explicit approval. Never overrides invalid inputs or authorization.",
                },
            },
            "required": ["job_name", "experiment_data"],
            "additionalProperties": False,
        },
    },
    {
        "name": "boltzmann_status",
        "description": (
            "Poll an existing Boltzmann platform-tools job. Use the exact job_name and doc_id "
            "returned by boltzmann_submit. This foreground call keeps checking that same job until completion, "
            "terminal failure, a status-check error, or user cancellation, without an overall waiting deadline. "
            "Progress is shown while waiting. Polling never creates another job or background agent. "
            "On stop_polling=true or a status-check error, report the blocker and job ID and end the "
            "attempt; do not run recovery scripts, inspect credentials or guess endpoints."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "job_name": {"type": "string"},
                "doc_id": {"type": "string"},
                "output_folder": {
                    "type": "string",
                    "description": "Optional user-requested local results directory. Defaults to the owning profile's persistent workspace/outputs folder.",
                },
            },
            "required": ["job_name", "doc_id"],
            "additionalProperties": False,
        },
    },
    {
        "name": "boltzmann_download",
        "description": "Download one output artifact from a completed Boltzmann job.",
        "input_schema": {
            "type": "object",
            "properties": {
                "download_url": {
                    "type": "string",
                    "description": "Signed HTTPS URL returned by boltzmann_status.",
                },
                "output_folder": {
                    "type": "string",
                    "description": "Omit to save in the owning profile's persistent workspace/outputs folder. Set only for a destination explicitly requested by the user. Relative paths are resolved within that profile's workspace. Never choose a temporary directory for final results.",
                },
            },
            "required": ["download_url"],
            "additionalProperties": False,
        },
    },
    {
        "name": "boltzmann_upload",
        "description": (
            "Upload one validated local input file to Boltzmann platform storage. "
            "First confirm the exact job_name and input_field (file or file_or_value) with boltzmann_find_tool."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "local_path": {
                    "type": "string",
                    "description": "Absolute path to the already validated input file.",
                },
                "job_name": {"type": "string", "description": "Exact scientific job name from tool-contracts.v1.json."},
                "input_field": {"type": "string", "description": "Exact payload field this file will populate."},
                "experiment_data": {"type": "object", "description": "Reviewed values needed for mode-dependent file validation; never include credentials."},
                "allow_partial_validation": {"type": "boolean",
                    "description": "Omit to follow session policy: YOLO permits partial checks; normal mode asks. Explicit false preserves a user-requested approval gate even in YOLO. True records explicit approval."}
            },
            "required": ["local_path", "job_name", "input_field"],
            "additionalProperties": False,
        },
    },
]

# Native SCI registration consumes `parameters`, not the MCP `input_schema` key.
for _schema in SCHEMAS:
    _schema["parameters"] = _schema.pop("input_schema")
