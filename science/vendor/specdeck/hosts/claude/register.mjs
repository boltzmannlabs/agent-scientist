import {isSpecDeckTool, isSpecDeckWidget, readFreshContext, appendContext} from './selection-context.mjs';
const diamondSVG = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 20 20"><path d="M10 1 19 10 10 19 1 10Z" fill="#0F766E"/></svg>';
// Session IDs prevent cross-chat state if the host reuses the mod instance.
const sessions = new Map();
async function state($) {
  const id = await $.session.id();
  if (!sessions.has(id)) sessions.set(id, {widget:null, active:false});
  return sessions.get(id);
}
// Widget-context reads are shared with other plugins; badge only SpecDeck reads.
const isSpecDeckCall = call => isSpecDeckTool(call.tool) ||
  (call.tool === 'mcp__ccd_session__read_widget_context' && isSpecDeckWidget(call.input?.tool_name));
export function register(on) {
  on('ui.render', {component:'ToolUse'}, async ($, e, next) => {
    const original = await next(e);
    if (e.surface !== 'desktop' || !original) return original;
    if (!isSpecDeckCall(e.props)) return original;
    const {Box, Svg} = $.ui.resolve(e);
    if (!Svg) return original;
    return Box({flexDirection:'row', alignItems:'flex-start', columnGap:1, children:[
      // Align with the native header, without centring against expanded results.
      Box({paddingTop:0.4, flexShrink:0, children:[Svg({source:diamondSVG, alt:'SpecDeck', width:14, height:14})]}),
      Box({flexDirection:'column', flexGrow:1, flexShrink:1, children:[original]}),
    ]});
  });

  on('session.start', async ($, e, next) => {
    const current = await state($); current.widget = null; current.active = false;
    await $.command.register({name:'specdeck-context', description:'Check current SpecDeck selection delivery', immediate:true});
    try {
      const messages = await $.session.messages();
      if (Array.isArray(messages)) for (const message of messages) for (const tool of message.toolUses || []) {
        if (isSpecDeckWidget(tool.tool)) current.widget = tool.tool;
        if (isSpecDeckTool(tool.tool)) current.active = true;
      }
    } catch { /* Fresh tool calls restore discovery when resume history is unavailable. */ }
    return next(e);
  });
  on('command.run', {command:'specdeck-context'}, async $ => {
    const current = await state($);
    if (!current.widget) return {text:'Open a SpecDeck report first.'};
    try {const snapshot = await readFreshContext($, current.widget); return {text:`${snapshot.count} SpecDeck selection(s) in this message snapshot. Context attaches when you send.`};}
    catch {return {text:'SpecDeck context is unavailable. Reopen the viewer and try again.'};}
  });
  on('prompt.submit', async ($, e, next) => {
    if (e.command || /^\s*\//.test(e.text)) return next(e);
    const current = await state($), widget = current.widget;
    if (!widget) return next(e);
    try {
      const snapshot = await readFreshContext($, widget);
      if (widget !== current.widget) throw Error('Viewer changed during submission.');
      return next({...e, context:appendContext(e.context, snapshot.blocks)});
    } catch {
      // Never reuse old evidence, block the prompt indefinitely or replace its text.
      return next({...e, context:[...(e.context || []), 'SpecDeck could not attach fresh viewer context. Do not assume an earlier selection is still current.']});
    }
  });
  on('tool.call', async ($, e, next) => {
    const current = await state($);
    if (isSpecDeckWidget(e.tool)) current.widget = e.tool;
    if (isSpecDeckTool(e.tool) && !current.active) {current.active = true; $.ui.invalidate('ui.render');}
    return next(e);
  });
  on('ui.render', {component:'AbovePrompt'}, async ($, e, next) => {
    const original = await next(e);
    if (e.surface !== 'desktop' || e.props.hasSurvey || !(await state($)).active) return original;
    const {Box, Text, Svg, Button} = $.ui.resolve(e);
    if (!Svg) return original;
    return Box({flexDirection:'column', children:[...(original ? [original] : []),
      Box({flexDirection:'row', alignItems:'center', columnGap:1, children:[
        Svg({source:diamondSVG, alt:'SpecDeck', width:14, height:14}),
        Text({dimColor:true, children:['SpecDeck']}),
        Button({key:'specdeck-ask-selection', label:'Ask SpecDeck', onPress:async () => {
          const {text} = await $.prompt.read(), phrase = "Tell me about what I’m viewing in SpecDeck.";
          if (!text.includes(phrase)) await $.prompt.fill({text:(text.trim() ? '\n\n' : '')+phrase, mode:'append'});
        }}),
      ]}),
    ]});
  });
}
