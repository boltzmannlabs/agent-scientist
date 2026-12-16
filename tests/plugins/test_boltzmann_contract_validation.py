"""Contract coverage and preflight behavior; no scientific service is contacted."""


def test_netsolp_upload_accepts_sequences_csv_but_never_uploads_fasta(tmp_path, monkeypatch):
    from pathlib import Path

    from plugins.boltzmann import preflight

    monkeypatch.setattr(preflight, "current_key", lambda: "fixture-key")
    uploaded = []

    def upload(snapshot):
        uploaded.append(Path(snapshot).read_bytes())
        return "fixture/netsolp.csv"

    cases = [
        ("valid.csv", b"Sequences\nACDE\n", True),
        ("named.csv", b"Seq_id,Sequences\nreference,ACDE\n", True),
        ("input.fasta", b">reference\nACDE\n", False),
        ("input.fa", b">reference\nACDE\n", False),
        ("renamed.csv", b">reference\nACDE\n", False),
        ("singular.csv", b"Sequence\nACDE\n", False),
    ]
    for filename, content, valid in cases:
        source = tmp_path / filename
        source.write_bytes(content)
        before = len(uploaded)
        result = preflight.validated_upload(
            str(source), "Netsolp", "input_path", {"prediction_type": "S"}, True, upload,
        )
        assert source.read_bytes() == content
        if valid:
            assert result["status"] == "uploaded", result
            assert uploaded[before:] == [content]
            report = preflight.preflight_submission(
                "Netsolp", {"input_path": result["s3_path"], "prediction_type": "S"},
            )
            assert not report.errors and not report.warnings, report.as_dict()
        else:
            assert result["status"] == "not_started", result
            assert result["stage"] == "validation"
            assert len(uploaded) == before


def test_netsolp_submission_blocks_fasta_references_even_with_partial_approval(monkeypatch):
    import json
    from types import SimpleNamespace

    from plugins.boltzmann import nodeapi_helpers, preflight, tools

    sent = []

    def post(url, **kwargs):
        assert url == nodeapi_helpers._SUBMIT_URL
        sent.append(kwargs["json"])
        return SimpleNamespace(status_code=200, json=lambda: {"success": True, "docId": "fixture-job"})

    monkeypatch.setattr(tools, "require_authorized", lambda: None)
    monkeypatch.setattr(tools, "current_key", lambda: "fixture-key")
    monkeypatch.setattr(preflight, "current_key", lambda: "fixture-key")
    monkeypatch.setattr(nodeapi_helpers.requests, "post", post)
    for suffix, valid in (("csv", True), ("fasta", False), ("fa", False)):
        payload = {"input_path": "fixture/netsolp." + suffix, "prediction_type": "S"}
        before = len(sent)
        result = json.loads(tools.handle_boltzmann_submit(
            job_name="Netsolp", experiment_name="fixture-netsolp", experiment_data=payload,
            allow_partial_validation=True,
        ))
        if valid:
            assert result["status"] == "accepted", result
            assert sent[before:] == [{"job_name": "Netsolp", "experimentName": "fixture-netsolp",
                                      "experimentData": payload}]
        else:
            assert result["status"] == "not_started", result
            assert result["stage"] == "validation"
            assert len(sent) == before


def test_retired_product_jobs_are_absent_and_cannot_upload_or_submit(tmp_path, monkeypatch):
    import json
    from unittest.mock import Mock

    from plugins.boltzmann import preflight, tools
    from plugins.boltzmann.contracts import ContractStore

    retired = {
        "AntiBMPNN", "Antibody_Backbone_to_Sequence_Generation", "Antibody_Numbering",
        "Backbone_Generation", "CDR_Generator", "Cat_Pred", "Clean", "Enzyme_RFD3",
        "Enzymes", "Evobind", "Fragment_based_generation_Inference",
        "Function_Based_Enzyme_Generation", "Insilico_Directed_Evolution",
        "Ligand_MPNN", "MegaDock", "Mol_Probity", "Motiff_Scaffolding",
        "Multimer_Structure_Prediction", "Pep_Patch", "Placer", "Prodigy",
        "Protein_Structure_Prediction", "RC_Plot", "Random_Controlled_Mutagenesis",
        "Sequence_based_peptide_generation", "Solublempnn", "Thermal_MPNN",
        "Uncondtional_Sampling", "Vaccines", "act_seek", "boltzgen",
        "cyclic_binder", "deepallo", "enzycontrol", "igdesign", "ipsae-protein",
        "kcat_km", "kcatnet", "peptiverse", "ppiflowantibody", "ppiflowmonomer",
        "ppiflownanobody", "ppiflowprotein", "pxdesigninfer", "pxdesignpipeline",
        "rfdiffusion_proteinmpnn", "stability-binding-ddg", "tm_align",
    }
    store = ContractStore()
    assert retired.isdisjoint(store.tools)
    assert retired.isdisjoint(store.files)
    assert retired.isdisjoint(store.limits)
    assert all(entry.get("job_name") not in retired for entry in store.catalog["unavailable_entries"])
    for retained in (
        "Boltz2", "Evobind_agent", "Structure_based_peptide_generation", "CDR_Generator_agent",
        "Netsolp", "Catalytic_Geometry", "Genzyme_Generation",
    ):
        assert store.tool(retained)["job_name"] == retained
    assert store.tool("Random_Antibody_Generation")["job_name"] == "Random_Antibody_Generation"

    upload, submit = Mock(), Mock()
    monkeypatch.setattr(tools, "require_authorized", lambda: None)
    monkeypatch.setattr(tools, "submit_request", submit)
    for job in sorted(retired):
        rejected_upload = preflight.validated_upload(
            str(tmp_path / "input.csv"), job, "input_path", {}, True, upload,
        )
        assert rejected_upload["status"] == "not_started"
        result = json.loads(tools.handle_boltzmann_submit(
            job_name=job, experiment_data={"fixture": True}, allow_partial_validation=True,
        ))
        assert result["removed_tool"] and result["submitted"] is False
    upload.assert_not_called()
    submit.assert_not_called()


def test_imported_numbering_and_structure_jobs_are_present_in_the_catalog():
    from plugins.boltzmann.catalog import catalog_rows
    from plugins.boltzmann.contracts import ContractStore

    store = ContractStore()
    jobs = {
        "mol1_agent": "Mol-1",
        "opendde_agent": "OpenDDE",
        "pathfold_agent": "PathFold",
        "protenix_v1_agent": "Protenix v1",
        "anarci_agent": "ANARCI",
    }
    cards = catalog_rows(store.root / "tool-contracts.v1.json")
    active = {row["name"] for row in cards if row["status"] == "active"}
    for job, name in jobs.items():
        contract = store.tool(job)
        assert contract["submission"]["wire_job_name"] == job
        assert contract["display_name"] == name and name in active
        assert store.file_fields(job) and job in store.limits


def test_submission_checks_every_uploaded_reference_in_a_file_array(monkeypatch):
    from plugins.boltzmann import preflight
    from plugins.boltzmann.contracts import ContractStore

    store = ContractStore()
    job = "pathfold_agent"
    payload = {
        "af2_embedding": "fixtures/embedding.npz",
        "folded_pdb": "fixtures/reference.pdb",
        "initial_structures": ["fixtures/frame-a.pdb", "fixtures/frame-b.pdb", "fixtures/frame-c.pdb"],
    }
    receipts = {}
    for field, value in payload.items():
        for reference in value if isinstance(value, list) else [value]:
            receipts[preflight._receipt_key(job, field, reference)] = (
                {"authorization": "fixture-auth", "contract": preflight._contract_digest(store, job, field),
                 "context": {}, "validation": {"warnings": []}},
                reference,
            )
    monkeypatch.setattr(preflight, "current_key", lambda: "fixture-key")
    monkeypatch.setattr(preflight, "fingerprint", lambda key: "fixture-auth")
    monkeypatch.setattr(preflight.ReceiptStore, "find", lambda self, key: receipts.get(key, (None, None)))

    report = preflight.preflight_submission(job, payload)
    assert not report.errors and not report.warnings
    assert report.upload_receipt_ids == [
        payload["af2_embedding"], payload["folded_pdb"], *payload["initial_structures"],
    ]
    missing_frame = {**payload, "initial_structures": payload["initial_structures"][:2]}
    assert preflight.preflight_submission(job, missing_frame).errors

    result = preflight.preflight_submission(job, {
        **payload, "initial_structures": ["fixtures/frame-a.pdb", "/local/frame-b.pdb", "unknown/frame.pdb"],
    })
    assert any("initial_structures[1]" in error for error in result.errors)
    assert any("initial_structures[2]" in warning for warning in result.warnings)
    assert preflight.decision(result, True)["status"] == "not_started"


def test_mongodb_fetcher_and_tool_log_removed():
    from plugins.boltzmann import nodeapi_helpers, schemas, tools
    from plugins.boltzmann.contracts import ContractStore
    from science_layer.selection import BOLTZMANN_WORKFLOW_TOOLS

    assert "boltzmann_fetch_tool_log" not in [s["name"] for s in schemas.SCHEMAS]
    assert "boltzmann_fetch_tool_log" not in BOLTZMANN_WORKFLOW_TOOLS
    for missing in (
        "fetch_tool_log",
        "_TOOL_LOG_URL",
        "_TOOL_LOG_COMPAT_URL",
        "_DOC_FETCH_URL",
        "_BACKEND_UPDATE_URL",
        "CONVERSATION_COLLECTION",
        "fetch_document",
        "update_document",
        "upload_db",
        "log_workflow_update",
        "_log_platform_terminal",
    ):
        assert not hasattr(nodeapi_helpers, missing), missing
    assert not hasattr(tools, "handle_boltzmann_fetch_tool_log")
    assert not hasattr(ContractStore, "diagnostic_collection")
    manifest_text = (ContractStore().root.parents[2] / "plugin.yaml").read_text()
    assert "boltzmann_fetch_tool_log" not in manifest_text


def test_every_catalog_tool_has_explicit_contract_coverage():
    from plugins.boltzmann.contracts import ContractStore
    from plugins.boltzmann.contract_docs import generated_modules

    store = ContractStore()
    assert store.tools
    assert set(store.files) <= set(store.tools)
    assert set(store.limits) <= set(store.tools)
    for path, content in generated_modules(store.root).items():
        assert path.read_text() == content
    for name, contract in store.tools.items():
        assert contract["job_name"] == name
        assert contract["request_schema"]["type"] == "object"
        assert "file_fields" not in contract
        for field in store.files.get(name, {}).get("files", {}):
            assert field in store.file_fields(name)
        for prop in contract["request_schema"]["properties"].values():
            assert prop["x-input-kind"] in {"file", "value", "file_or_value", "artifact"}
        assert (store.root / contract["source"]).is_file() or contract["status"] != "active"
        if contract.get("product_documentation"):
            document, _, anchor = contract["product_documentation"].partition("#")
            guide = store.root / document
            assert guide.is_file()
            headings = {line[3:].strip().lower().replace(" ", "-") for line in guide.read_text().splitlines()
                        if line.startswith("## ")}
            if anchor:
                assert anchor in headings


def test_product_documentation_is_rendered_without_modifying_execution_schema():
    import copy

    from plugins.boltzmann.contract_docs import render_module

    module = {"id": "example", "title": "Example"}
    tool = {"job_name": "fixture", "display_name": "Fixture", "module_id": "example",
            "description": "Fixture product copy.",
            "request_schema": {"type": "object", "properties": {}, "required": []}}
    catalog = {"tools": {"fixture": tool}}
    files = limits = {"tools": {}}
    without_guide = render_module(module, catalog, files, limits)
    tool["product_documentation"] = "guide.md#example"
    before = copy.deepcopy(catalog)
    with_guide = render_module(module, catalog, files, limits)
    assert catalog == before
    link = "[Product description and result interpretation](../guide.md#example)\n\n"
    assert link in with_guide
    assert with_guide.replace(link, "") == without_guide


def test_known_invalid_is_blocked_but_missing_detailed_file_rules_are_partial(tmp_path):
    import zipfile

    from plugins.boltzmann.contracts import ContractStore
    from plugins.boltzmann.file_validation import validate_file
    from plugins.boltzmann.preflight import decision

    store = ContractStore()
    # A harmless molecular geometry fixture. No backend or chemistry software runs.
    water = tmp_path / "water.xyz"
    water.write_text("3\nwater\nO 0 0 0\nH 0 0 1\nH 0 1 0\n")
    report = validate_file(water, {"formats": ["xyz"], "coverage": "partial"}, {})
    assert not report.errors
    assert report.warnings  # Not a claim of scientific correctness.
    payload = {"task_name": "water", "molecule_path": "fixture/upload.xyz",
               "method": "B3LYP", "basis": "def2-TZVP", "charge": 0,
               "spin_multiplicity": "1", "dispersion": "D3BJ"}
    assert not store.validate_payload("Single_Point_Energy", payload).errors
    del payload["task_name"]
    assert any("task_name" in error for error in store.validate_payload("Single_Point_Energy", payload).errors)
    csv = tmp_path / "input.csv"
    rule = {"formats": ["csv"], "columns": ["id", "value"], "extra_columns": False,
            "values": {"value": "number"}, "header_case_sensitive": True}
    csv.write_text("id,wrong\nx,1\n")
    assert validate_file(csv, rule, {}).errors
    csv.write_text("id,value\nx,NaN\n")
    assert validate_file(csv, rule, {}).errors
    csv.write_text("id,value\nx,1\n")
    assert not validate_file(csv, rule, {}).errors
    csv.write_text("ID,value\nx,1\n")
    assert validate_file(csv, rule, {}).errors
    assert not validate_file(csv, dict(rule, header_case_sensitive=False), {}).errors
    archive = tmp_path / "unsafe.zip"
    with zipfile.ZipFile(archive, "w") as handle:
        handle.writestr("../escape.txt", "fixture")
    unsafe = validate_file(archive, {"formats": ["zip"], "coverage": "partial"}, {})
    assert unsafe.errors and decision(unsafe, True)["status"] == "not_started"
    with zipfile.ZipFile(archive, "w") as handle:
        handle.writestr("fixture.txt", "harmless")
    partial = validate_file(archive, {"formats": ["zip"], "coverage": "partial"}, {})
    assert not partial.errors and partial.warnings
    assert decision(partial, False)["approval_required"]
    assert decision(partial, True) is None
    blocked = validate_file(water, {"formats": ["xyz"], "execution_blocked": True}, {})
    assert decision(blocked, True)["status"] == "not_started"


def test_enzyme_csv_requires_frontend_headers_without_rewriting_inputs(tmp_path):
    from plugins.boltzmann.file_validation import validate_file
    from plugins.boltzmann.preflight import decision

    rule = {
        "formats": ["csv"],
        "columns": ["Seq_id", "Sequences"],
        "header_case_sensitive": True,
        "notes": (
            "Use exact Seq_id and Sequences headers, matching the ENZ_PROP frontend credit checker. "
            "Sequence_ID is not an accepted alias. For an existing differently named column, offer a "
            "reviewed copy; never silently rewrite the original. Structural validation does not "
            "establish scientific correctness or guarantee credit calculation."
        ),
        "evidence": "https://app.boltzmann.co/static/js/main.5b329b08.js (ENZ_PROP requiredfields; inspected 2026-10-19)",
        "semantic_values": {
            "Sequences": {
                "alphabet": "ACDEFGHIKLMNPQRSTVWYBXZUO",
                "whitespace": "preserve",
                "case_sensitive": True,
            }
        },
        "semantic_values_by_field": {
            "property_name": {
                "substrate_pred": {"SMILES": {"smiles": True}}
            }
        },
        "validation_context": ["property_name"],
        "aliases": {"SMILES": ["smiles", "Smiles"]},
        "forbidden_columns": ["sequence", "smile"],
    }
    source = tmp_path / "enzymes.csv"
    payload = {"property_name": ["enzyme_solubility"]}
    fixtures = [
        (b"Seq_id,Sequences\nenzyme-1,MKT\n", True),
        (b"\xef\xbb\xbfSeq_id,Sequences\r\nenzyme-1,MKT\r\n", True),
        (b"Seq_id,Sequences,smiles\nenzyme-1,MKT,CC\n", True),
        (b"Sequence_ID,Sequences\nenzyme-1,MKT\n", False),
        (b"seq_id,Sequences\nenzyme-1,MKT\n", False),
        (b"Seq_id,Sequence\nenzyme-1,MKT\n", False),
        (b"Seq_id,Sequences\nenzyme-1,\n", False),
        (b"Seq_id,Sequences\n,MKT\n", False),
        (b"Seq_id,Sequences\n", False),
        (b"Seq_id,Sequences,Sequences\nenzyme-1,MKT,MKT\n", False),
    ]
    for content, valid in fixtures:
        source.write_bytes(content)
        report = validate_file(source, rule, payload)
        assert bool(report.errors) is not valid, (content, report.as_dict())
        assert source.read_bytes() == content
        if valid:
            assert not report.warnings
        else:
            assert decision(report, True)["status"] == "not_started"


def test_historical_worker_failure_warns_without_prohibiting_reviewed_submission():
    from plugins.boltzmann.contracts import ContractStore
    from plugins.boltzmann.preflight import decision

    store = ContractStore()
    payload = {"target_name": "fixture", "processed_pdb": "fixture/receptor.pdb",
               "center_x": "0", "center_y": "0", "center_z": "0",
               "max_radius_size": "1", "exhaustivness": "8", "upload_sdf": "False",
               "smiles": "fixture/ligands.csv"}
    # Pure preflight only: no upload, network access or scientific execution.
    report = store.validate_payload("Vina_basic_docking", payload)
    assert not report.errors
    assert report.warnings
    assert decision(report, False)["approval_required"]
    assert decision(report, True) is None
    del payload["processed_pdb"]
    assert decision(store.validate_payload("Vina_basic_docking", payload), True)["status"] == "not_started"


def test_current_small_molecule_ui_wire_contracts_reject_stale_payloads():
    from plugins.boltzmann.contracts import ContractStore
    from plugins.boltzmann.nodeapi_helpers import _tool_timeout

    store = ContractStore()
    current = {
        "Custom_Property_Model_DL": {
            "property_name": "fixture", "filepath": "fixture/train.csv", "modeltype": "regression",
            "modelName": "DL", "model_category": "DL",
        },
        "Custom_Property_Model_Automl": {
            "property_name": "fixture", "filepath": "fixture/train.csv", "modeltype": "regression",
            "features": "fingerprints", "splittype": "scaffoldsplit",
            "modelName": ["automl"], "model_category": "ML",
        },
        "Butina_Clustering": {
            "Path": "fixture/library.csv", "model": "Butina", "DimReduce": "tSNE",
            "sampling_type": "Min-Max", "cutoff": 0.4, "sampling": "yes",
        },
        "K_Means_Clustering": {
            "Path": "fixture/library.csv", "Features": "descriptors", "DimReduce": "tSNE",
            "no_of_cluster": "4",
        },
        "Binding_Site_Prediction": {"pdb_path": "8AZY"},
        "dataset_creation": {"scrap_id": "EGFR", "data_type": "IC50", "assay_type": "Cell free"},
        "Lead_Generation_Reinvent": {
            "n_mols": 10, "n_steps": 1, "finetune": "False", "dataType": "Global",
            "global_models": [{"name": "CaCo2 permeability", "min_threshold": "11", "max_threshold": ""}],
            "custom_models": [{"id": "fixture-model", "min_threshold": "", "max_threshold": "22"}],
        },
        "Vina_Score_only_docking": {
            "target_name": "fixture", "processed_pdb": "fixture/receptor.pdb",
            "center_x": "-1.5", "center_y": "2", "center_z": "3.25",
            "max_radius_size": "20", "exhaustivness": "16", "upload_sdf": "True",
            "sdf_file": "fixture/ligand.sdf",
        },
    }
    for job, payload in current.items():
        assert not store.validate_payload(job, payload).errors, job

    stale = [
        ("Custom_Property_Model_DL", dict(current["Custom_Property_Model_DL"], transformation="no")),
        ("Custom_Property_Model_Automl", dict(current["Custom_Property_Model_Automl"], modelName=["AutoML"])),
        ("Custom_Property_Model_Automl", dict(current["Custom_Property_Model_Automl"], transformation="no")),
        ("Butina_Clustering", dict(current["Butina_Clustering"], DimReduce="TSNE", sampling_type="Min_max")),
        ("Butina_Clustering", dict(current["Butina_Clustering"], sampling_type="Min_Max")),
        ("K_Means_Clustering", {
            "Path": "fixture/library.csv", "Features": "descriptors", "DimReduce": "tSNE",
            "no_of_clusters": "4",
        }),
        ("K_Means_Clustering", dict(current["K_Means_Clustering"], no_of_cluster=4)),
        *[("Lead_Generation_Reinvent", dict(current["Lead_Generation_Reinvent"], **{field: "fixture"}))
          for field in ("name", "reward", "tar_seq", "off_tar_seqs")],
        *[("Vina_Score_only_docking", dict(current["Vina_Score_only_docking"], **{field: "fixture"}))
          for field in ("pdb_file", "smiles")],
    ]
    for job, payload in stale:
        assert store.validate_payload(job, payload).errors, job

    assert store.file_fields("Binding_Site_Prediction")["pdb_path"]["x-input-kind"] == "file_or_value"
    assert set(store.file_fields("Vina_Score_only_docking")) == {"processed_pdb", "sdf_file"}
    assert _tool_timeout("K_Means_Clustering", {"num_smiles": 1_000, "no_of_cluster": "auto"}) \
        > _tool_timeout("K_Means_Clustering", {"num_smiles": 1_000, "no_of_cluster": "4"})


def test_unreconciled_entries_are_visible_without_granting_execution():
    import pytest

    from plugins.boltzmann.contracts import ContractStore
    from plugins.boltzmann.catalog import catalog_rows

    store = ContractStore()
    pending = store.catalog["unavailable_entries"]
    rows = catalog_rows(store.root / "tool-contracts.v1.json")
    for entry in pending:
        assert entry["status"] != "active"
        assert [row["status"] for row in rows if row["name"] == entry["display_name"]] == [entry["status"]]
        assert entry["availability_reason"]
        if entry.get("job_name"):
            with pytest.raises(ValueError, match="Unknown Boltzmann job name|explicitly unavailable"):
                store.tool(entry["job_name"])


def test_new_23_boltzyme_v6_jobs_are_present_active_and_resolvable():
    from plugins.boltzmann.catalog import catalog_rows
    from plugins.boltzmann.contracts import ContractStore

    new_v6_jobs = (
        "posebusters_agent",
        "plip_agent",
        "easifa2_agent",
        "bioemu2_agent",
        "rfd4_enzymes_agent",
        "hyinv_agent",
        "artios_agent",
        "tmol_agent",
        "ligand_mpnn_agent",
        "placer_agent",
        "cfpgen_agent",
        "rfd3_agent",
        "usalign_agent",
        "p2rank_agent",
        "actseek_agent",
        "pep_prop_agent",
        "pep_patch_agent",
        "mol_probity_agent",
        "plm_sol_agent",
        "clean_agent",
        "catpred_agent",
        "enz_prop_agent",
        "kcat_agent",
    )
    store = ContractStore()
    active_names = {
        row["name"]
        for row in catalog_rows(store.root / "tool-contracts.v1.json")
        if row["status"] == "active"
    }
    for job_name in new_v6_jobs:
        contract = store.tool(job_name)
        assert contract["status"] == "active", job_name
        assert contract["execution_blocked"] is False, job_name
        assert contract["submission"]["wire_job_name"] == job_name, job_name
        assert contract["display_name"] in active_names, job_name
        assert (store.root / f"schemas/{job_name}.user-input.schema.json").is_file(), job_name
        assert job_name in store.limits, job_name


def test_new_22_boltpro_v6_jobs_are_present_active_and_valid():
    from plugins.boltzmann.catalog import catalog_rows
    from plugins.boltzmann.contracts import ContractStore

    new_boltpro_v6 = {
        "Multimer_Structure_Prediction_agent": "colabfold_multimer",
        "Protein_Structure_Prediction_agent": "monomer_structure_prediction",
        "AntiBMPNN_agent": "antibmpnn",
        "boltzgen_agent": "boltzgen",
        "cyclic_binder_agent": "colabdesign",
        "Evobind_agent": None,
        "CDR_Generator_agent": "Antibody_CDR",
        "igdesign_agent": "igdesign",
        "ipsae-protein_agent": "ipsae",
        "MegaDock_agent": "megadock_gpu",
        "peptiverse_agent": "peptiverse",
        "ppiflowprotein_agent": "ppiflow",
        "ppiflownanobody_agent": "ppiflow",
        "ppiflowantibody_agent": "ppiflow",
        "ppiflowmonomer_agent": "ppiflow",
        "Prodigy_agent": "prodigy",
        "pxdesigninfer_agent": "pxdesign",
        "pxdesignpipeline_agent": "pxdesign",
        "rfdiffusion_proteinmpnn_agent": "rf_antibody",
        "rf2_agent": "rf_antibody",
        "stability-binding-ddg_agent": "stabddg",
        "Thermal_MPNN_agent": "ThermoMPNN",
    }
    store = ContractStore()
    active_names = {
        row["name"]
        for row in catalog_rows(store.root / "tool-contracts.v1.json")
        if row["status"] == "active"
    }
    for job_name in new_boltpro_v6:
        contract = store.tool(job_name)
        assert contract["status"] == "active", job_name
        assert contract["execution_blocked"] is False, job_name
        assert contract["submission"]["wire_job_name"] == job_name, job_name
        assert contract["display_name"] in active_names, job_name
        assert job_name in store.limits, job_name

    assert store.validate_payload(
        "cyclic_binder_agent",
        {"pdb_path": "fixture/target.pdb", "target_chain": "A", "binder_len": 13},
    ).errors == []
    assert store.validate_payload(
        "cyclic_binder_agent",
        {"pdb_path": "fixture/target.pdb", "target_chain": "A", "binder_len": "13"},
    ).errors
    assert store.validate_payload(
        "Structure_based_peptide_generation",
        {"sequence": "ACDEFGHIK", "num_structures": 5},
    ).errors == []
    assert store.validate_payload(
        "Structure_based_peptide_generation",
        {"sequence": "ACDEFGHIK", "num_structures": "5"},
    ).errors


def test_every_boltchem_global_models_enum_matches_canonical_51_models():
    from plugins.boltzmann.contracts import ContractStore

    expected = {
        "Solubility", "Hydration Free Energy", "CaCo2 permeability", "GIA",
        "Bioavailability", "HIA", "PAMPA", "PGP sub", "PGP_inh",
        "BBB", "VDss", "PPBR", "rPPB", "hPPB", "Lipophilicity",
        "Cyp1a2 inh", "Cyp2c9 inh", "Cyp2c19 inh", "Cyp2d6 inh", "Cyp3a4 inh",
        "Cyp2d9 inh", "Cyp2c9 sub", "Cyp2d6 sub", "Cyp3a4 sub", "Cyp2d9 sub",
        "Clearance", "Half Life",
        "AMES", "Carcinogenicity", "DILI", "hERG", "ClinTox", "LD50",
        "Nephrotox_v3", "Genotoxicity", "Eye corrosive", "Skin reaction",
        "Biodegradability", "Endocrine disrupting",
        "NR-AR", "NR-AR-LBD", "NR-AhR", "NR-Aromatase", "NR-ER", "NR-ER-LBD",
        "NR-PPAR-gamma", "SR-ARE", "SR-ATAD5", "SR-HSE", "SR-MMP", "SR-p53",
    }
    assert len(expected) == 51
    store = ContractStore()
    matched = 0
    for name, contract in store.tools.items():
        gm = contract["request_schema"]["properties"].get("global_models")
        if not gm:
            continue
        items = gm.get("items") or {}
        enum = items.get("enum") or (items.get("properties", {}).get("name", {}) or {}).get("enum")
        if enum is None:
            continue
        matched += 1
        assert "PGP" not in enum, name
        assert len(enum) == 51 and set(enum) == expected, name
    assert matched == 13


def test_ligand_pharmacophore_validation_accepts_moderate_and_title_case_labels(tmp_path):
    from plugins.boltzmann.contracts import ContractStore
    from plugins.boltzmann.file_validation import validate_file

    store = ContractStore()
    rule = store.files["ligand_pharmacophore"]["files"]["validation_file"]

    title_csv = tmp_path / "validation_title.csv"
    title_csv.write_text(
        "SMILES,Activity,LABELS\n"
        "CCO,0.1,Active\n"
        "CCN,100,Inactive\n"
        "CCC,20,Moderate\n",
        encoding="utf-8",
    )
    title_report = validate_file(title_csv, rule, {})
    assert not title_report.errors

    lower_csv = tmp_path / "validation_lower.csv"
    lower_csv.write_text(
        "SMILES,LABELS\n"
        "CCO,active\n"
        "CCN,inactive\n"
        "CCC,moderate\n",
        encoding="utf-8",
    )
    lower_report = validate_file(lower_csv, rule, {})
    assert not lower_report.errors

    bad_csv = tmp_path / "validation_bad.csv"
    bad_csv.write_text("SMILES,LABELS\nCCO,Unknown\n", encoding="utf-8")
    assert validate_file(bad_csv, rule, {}).errors

    empty_csv = tmp_path / "validation_empty.csv"
    empty_csv.write_text("SMILES,LABELS\nCCO,\n", encoding="utf-8")
    assert validate_file(empty_csv, rule, {}).errors

    missing_col_csv = tmp_path / "validation_missing_col.csv"
    missing_col_csv.write_text("SMILES\nCCO\n", encoding="utf-8")
    assert validate_file(missing_col_csv, rule, {}).errors


def test_qspr_screening_filters_schema_accepts_all_51_models_and_rejects_bad_types():
    from plugins.boltzmann.contracts import ContractStore

    store = ContractStore()
    filters_schema = store.tool("QSPR_Screening")["request_schema"]["properties"]["filters"]
    value_enum = filters_schema["items"]["properties"]["value"]["enum"]
    type_enum = filters_schema["items"]["properties"]["type"]["enum"]
    assert len(value_enum) == 51 and "PGP" not in value_enum
    assert "Soluble" in type_enum and "Permeable" in type_enum

    ok = store.validate_payload("QSPR_Screening", {
        "path": "users/fixture/Test.Upload.file.csv",
        "filters": [
            {"value": "Solubility", "type": "Soluble"},
            {"value": "BBB", "type": "Permeable"},
        ],
    })
    assert not ok.errors

    bad = store.validate_payload("QSPR_Screening", {
        "path": "users/fixture/Test.Upload.file.csv",
        "filters": [{"value": "PGP", "type": "Soluble"}],
    })
    assert bad.errors


def test_substructure_screening_rejects_toxic_task_and_empty_substructures_path():
    from plugins.boltzmann.contracts import ContractStore

    store = ContractStore()
    contract = store.tool("Substructure_Screening")
    assert contract["request_schema"]["properties"]["task"]["enum"] == ["substructure"]
    assert contract["request_schema"]["properties"]["substructures_path"]["x-input-kind"] == "file_or_value"

    ok = store.validate_payload("Substructure_Screening", {
        "library_path": "users/fixture/library.csv",
        "substructures_path": "users/fixture/substructures.csv",
        "method": "rdkit",
        "task": "substructure",
        "screening_type": "in",
    })
    assert not ok.errors

    ok_inline = store.validate_payload("Substructure_Screening", {
        "library_path": "users/fixture/library.csv",
        "substructures_path": "c1ccccc1,NC(=O)",
        "method": "rdkit",
        "task": "substructure",
        "screening_type": "in",
    })
    assert not ok_inline.errors

    bad_toxic = store.validate_payload("Substructure_Screening", {
        "library_path": "users/fixture/library.csv",
        "substructures_path": "",
        "method": "rdkit",
        "task": "toxic",
        "screening_type": "in",
    })
    assert bad_toxic.errors
