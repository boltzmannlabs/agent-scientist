// Optional Codex enhancements. Standard MCP Apps transport remains shared.
export function contextMetadata(title, icon) {
  return {'openai/title': title, ...(icon ? {'openai/thumbnail': icon} : {})};
}
export const contextUpdateId = result => result?._meta?.['openai/modelContext']?.updateId;
export const hasAttachedContext = context => Boolean(context && Object.hasOwn(context, 'openai/modelContext'));
export const attachedContext = context => context['openai/modelContext'];
export function canAddReportToChat(app) {
  const capabilities = app.getHostCapabilities();
  return Boolean(capabilities?.message?.text && capabilities?.experimental?.['openai/message']);
}
export function reportDraftMessage(report, icon) {
  return {
    role: 'user',
    content: [{type: 'text', text: 'Saved SpecDeck report\n' + JSON.stringify({report_id: report.report_id, title: report.title}),
      _meta: contextMetadata(report.title, icon)}],
    _meta: {'openai/message': {target: 'active', send: false}},
  };
}
export function deepLink(context) {
  return Object.hasOwn(context || {}, 'openai/deepLink') ? context['openai/deepLink']?.url : undefined;
}
