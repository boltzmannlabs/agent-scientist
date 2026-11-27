"""Retain exact completed reports and native transcripts as assignment-scoped artifacts."""
from pathlib import Path

from plugins.boltzmann.host import atomic_write_bytes, mkdir_private, profile_scope
from .assignment import record_artifacts
from .policy import specialist_scope


def record(policy, result, identity):
    if policy.assignment is None:
        return
    from tools.delegation_live_log import live_transcript_root
    homes = {Path(policy.home), Path(policy.execution_home or policy.home)}
    roots = tuple(live_transcript_root(home=home).resolve() for home in homes)
    paths, warnings = [], []
    with profile_scope(policy.home), specialist_scope(policy):
        folder = Path(policy.home)/'subagent-runs/reports'
        if folder.is_symlink():
            result['handoff_warning'] = 'Report storage is a symbolic link. No report artifact was authorized; use run history.'
            return
        for index, entry in enumerate(result.get('results', [])):
            retained = []
            text = entry.get('summary')
            if isinstance(text, str) and text:
                path = folder/(identity + '-' + str(index) + '.md')
                try:
                    mkdir_private(folder)
                    atomic_write_bytes(path, text.encode('utf-8'), mode=0o600, fsync_dir=True)
                    record_artifacts([str(path)], specialist=policy.name, report=True)
                    retained.append(str(path))
                except (OSError, ValueError) as exc:
                    warnings.append('Exact report artifact was not recorded (' + type(exc).__name__ + ').')
            transcript = entry.get('live_transcript')
            if isinstance(transcript, str) and transcript:
                try:
                    path = Path(transcript).resolve(strict=True)
                    if Path(transcript).is_symlink() or not any(path.is_relative_to(root) for root in roots):
                        raise ValueError('Native transcript is outside the owning execution scope.')
                    record_artifacts([str(path)], specialist=policy.name, transcript=True)
                    retained.append(str(path))
                except (OSError, ValueError) as exc:
                    warnings.append('Native transcript artifact was not recorded (' + type(exc).__name__ + ').')
            entry['report_artifacts'] = retained
            paths.extend(retained)
    result['report_artifacts'] = paths
    if warnings:
        result['handoff_warning'] = (' '.join(warnings) + ' The child already finished; its original result remains '
            'in run history. Do not repeat scientific work to repair a report handoff.')
