// Persisted data versions are independent of the software release.
export const REPORT_FORMAT = 'specdeck-report';
export const REPORT_SCHEMA_VERSION = '2.0.0';
export const ORGANIZATION_FORMAT_VERSION = 1;
export function contractError(code, message) {
  return Object.assign(new Error(message), {code, diagnostic: message});
}
export function checkReportHeader(doc) {
  if (doc.format === 'specdeck-viewer-v1' && doc.schema_version === undefined)
    throw contractError('report_upgrade_required', 'This report needs upgrading to the current saved-report format.');
  if (doc.format !== REPORT_FORMAT)
    throw contractError('unsupported_report_format', 'Unknown report format. Update SpecDeck or restore a supported report; do not overwrite it.');
  if (doc.schema_version === '1.0.0')
    throw contractError('report_upgrade_required', 'This report needs converting to the current saved-report format.');
  if (doc.schema_version !== REPORT_SCHEMA_VERSION)
    throw contractError('unsupported_report_schema', 'Unsupported report schema ' + String(doc.schema_version) + '. This installation supports ' + REPORT_SCHEMA_VERSION + '; update SpecDeck or use an explicit migration.');
}
