import {readJSON} from './report-state.mjs';

// Only derived files are disposable. Authoritative report reads remain strict.
export async function readDerivedCache(filename, valid) {
  try {
    const value = await readJSON(filename, null);
    return valid(value) ? value : null;
  } catch (error) {
    if (error instanceof SyntaxError) return null;
    throw error;
  }
}

export function unavailableReport(report_id, error, title) {
  const reasons = {
    viewer_state_locked: 'Report busy', invalid_viewer_lock: 'Report lock unavailable',
    ENOENT: 'Report file missing', EACCES: 'Report unreadable', EPERM: 'Report unreadable',
    molecule_index_failed: 'Molecule index unavailable',
    invalid_report: 'Invalid report data', report_upgrade_required: 'Report upgrade required', unsupported_report_format: 'Unknown report format', unsupported_report_schema: 'Unsupported report schema',
  };
  const code=error instanceof SyntaxError ? 'invalid_report_json' : error.code ?? 'operation_failed';
  // Do not expose arbitrary exceptions, source paths or report content in discovery.
  const diagnostic=code==='invalid_report_json' ? 'Saved report JSON could not be read.'
    : ['report_upgrade_required','invalid_report','unsupported_report_format','unsupported_report_schema'].includes(code) ? error.diagnostic : undefined;
  return {report_id, reason: reasons[code] ?? (code==='invalid_report_json' ? 'Invalid report data' : 'Could not read report'),
    code, ...(typeof title==='string' ? {title} : {}), ...(diagnostic ? {diagnostic:diagnostic.slice(0,500)} : {})};
}

export const withUnavailable = unavailable_reports => unavailable_reports.length ? {unavailable_reports} : {};
export function inFolder(organization, id, folder) {
  const record = organization.reports[id];
  return folder === 'trash' ? Boolean(record?.deleted_at) : !record?.deleted_at &&
    (folder === 'all' || (folder === 'unfiled' ? !record?.folder_id : record?.folder_id === folder));
}
