// Dashboard scene pack (page side): SCI's own chat page, recreated as real interface elements
// and replayed from the evidence bundle. Every pixel is a pure function of t: the question types
// into the composer and is sent, tool chips light up in order, result cards arrive, the final
// answer card types word by word on the beat's spoken times, and an optional zoom pushes the
// camera into one card over the last seconds of the shot. DOM and CSS only, no timers, no CSS
// animation, so frames can be captured in any order on both the gpu and the cpu profile.
(() => {
  'use strict';
  const S = window.SciStage;
  const U = S.util;
  const { esc, el, ease, clamp01, lerp } = U;
  const W = 1744, H = 600;                    // the recreated page's design size

  // The dashboard's mono voice; the sans voice falls through to the stage's own stack.
  try {
    for (const weight of ['Regular', 'Bold']) {
      const face = new FontFace('JetBrains Mono', `url(/assets/fonts/JetBrainsMono-${weight}.woff2)`,
        { weight: weight === 'Regular' ? '400' : '700' });
      document.fonts.add(face);
      face.load().catch(() => {});
    }
  } catch (e) { /* the stack falls back to the stage mono */ }

  const style = el('style', '', `
.dash-design { position: relative; width: ${W}px; height: ${H}px; transform-origin: 0 0; overflow: hidden;
  font-family: "Plus Jakarta Sans", "Noto Sans", system-ui, sans-serif;
  border-radius: 18px; border: 1px solid rgba(255, 255, 255, 0.10); background: #13141b;
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.09), 0 30px 80px rgba(0, 0, 0, 0.55); }
.dash-design * { box-sizing: border-box; margin: 0; }
.dash-title { position: relative; display: flex; align-items: center; height: 46px; padding: 0 18px;
  background: rgba(10, 10, 14, 0.92); border-bottom: 1px solid rgba(255, 255, 255, 0.10); }
.dash-dots { display: flex; gap: 8px; }
.dash-dots i { width: 12px; height: 12px; border-radius: 50%; background: rgba(255, 255, 255, 0.14); }
.dash-title .title { position: absolute; left: 0; right: 0; text-align: center; font-size: 20px; font-weight: 600;
  color: #9ca3af; letter-spacing: 0.02em; pointer-events: none; }
.dash-model { margin-left: auto; display: inline-flex; align-items: center; gap: 7px; height: 30px; padding: 0 12px;
  border-radius: 999px; border: 1px solid rgba(168, 107, 245, 0.30); background: rgba(79, 25, 133, 0.34);
  font-size: 20px; font-weight: 600; color: #ffffff; }
.dash-model .dot { width: 7px; height: 7px; border-radius: 50%; background: #d8b4fe; box-shadow: 0 0 6px rgba(168, 107, 245, 0.9); }
.dash-body { position: relative; height: ${H - 46}px; padding: 14px 26px 16px;
  background: radial-gradient(68% 42% at 50% 0%, rgba(79, 25, 133, 0.18), transparent 72%); }
.dash-scroll { position: relative; height: ${H - 46 - 30 - 128}px; overflow: hidden; }
.dash-hidden { display: none !important; }
.dash-column { position: absolute; left: 0; right: 0; top: 0; display: flex; flex-direction: column; gap: 13px;
  padding: 2px 4px 12px; will-change: transform; }
.dash-item { flex-shrink: 0; }

.dash-user { align-self: flex-end; max-width: 64%; width: fit-content; padding: 12px 18px;
  border-radius: 20px 20px 6px 20px; border: 1px solid rgba(168, 107, 245, 0.44);
  background: linear-gradient(135deg, rgba(107, 33, 168, 0.42) 0%, rgba(25, 22, 38, 0.95) 100%);
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.16), 0 8px 24px rgba(0, 0, 0, 0.26);
  color: #ffffff; font-size: 21px; line-height: 1.5; font-weight: 500; }
.dash-user p { white-space: pre-wrap; }

.dash-tool { align-self: flex-start; width: 76%; border-radius: 15px; border: 1px solid rgba(255, 255, 255, 0.10);
  background: #16171f; box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.10); padding: 9px 14px;
  display: flex; align-items: center; gap: 12px; }
.dash-tool .ok { width: 30px; height: 30px; border-radius: 8px; display: inline-flex; align-items: center;
  justify-content: center; flex-shrink: 0; border: 1px solid rgba(16, 185, 129, 0.30);
  background: rgba(16, 185, 129, 0.14); color: #34d399; }
.dash-tool.is-running .ok { border-color: rgba(168, 107, 245, 0.4); background: rgba(79, 25, 133, 0.34); color: #d8b4fe; }
.dash-tool .meta { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 1px; }
.dash-tool .name { font-family: "JetBrains Mono", ui-monospace, Menlo, Consolas, monospace; font-size: 20px;
  font-weight: 600; color: #ffffff; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.dash-tool .status { font-family: "JetBrains Mono", ui-monospace, Menlo, Consolas, monospace; font-size: 20px;
  color: #9ca3af; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.dash-tool .state { padding: 3px 11px; border-radius: 999px; border: 1px solid rgba(16, 185, 129, 0.30);
  background: rgba(16, 185, 129, 0.14); font-family: "JetBrains Mono", ui-monospace, Menlo, Consolas, monospace;
  font-size: 20px; font-weight: 600; color: #34d399; white-space: nowrap; }
.dash-tool.is-running .state { border-color: rgba(168, 107, 245, 0.35); background: rgba(79, 25, 133, 0.34); color: #d8b4fe; }
.dash-tool .chev { color: #6b7280; }

.dash-steps { align-self: flex-start; display: inline-flex; align-items: center; gap: 9px; max-width: 76%;
  padding: 7px 14px; border-radius: 10px; border: 1px solid rgba(255, 255, 255, 0.10); background: #13141b;
  font-size: 20px; color: #9ca3af; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.dash-steps b { color: #e5e7eb; font-weight: 600; }

.dash-card { align-self: flex-start; max-width: 78%; width: fit-content; display: flex; flex-direction: column; gap: 10px;
  padding: 14px 18px 12px; border-radius: 20px 20px 20px 6px; border: 1px solid rgba(255, 255, 255, 0.10);
  background: radial-gradient(60% 42% at 100% 0%, rgba(79, 25, 133, 0.18), transparent 68%), #16171f;
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.10), 0 10px 26px rgba(0, 0, 0, 0.14);
  color: #ffffff; font-size: 22px; line-height: 1.55; }
.dash-card .who { display: flex; align-items: center; gap: 9px; padding-bottom: 8px;
  border-bottom: 1px solid rgba(255, 255, 255, 0.10); font-size: 20px; font-weight: 700; color: #e5e7eb; }
.dash-card .who .mark { width: 28px; height: 28px; border-radius: 9px; display: inline-flex; align-items: center;
  justify-content: center; background: rgba(79, 25, 133, 0.18); border: 1px solid rgba(168, 107, 245, 0.28); color: #d8b4fe; }
.dash-card .who small { font-family: "JetBrains Mono", ui-monospace, Menlo, monospace; font-weight: 600; font-size: 20px;
  color: #9ca3af; }
.dash-foot { display: flex; align-items: center; margin-top: 2px; padding-top: 9px; border-top: 1px solid rgba(255, 255, 255, 0.10); }
.dash-foot .btn { display: inline-flex; align-items: center; gap: 6px; padding: 5px 12px; border-radius: 999px;
  border: 1px solid rgba(255, 255, 255, 0.10); background: #13141b; font-size: 20px; font-weight: 600; color: #9ca3af; }

.dash-chart .row { display: flex; align-items: baseline; gap: 10px; margin: 0; }
.dash-chart .value { opacity: 1; }          /* the core's chart value starts hidden; ours never does */
.dash-chart .label { font-size: 22px; font-weight: 600; color: #ffffff; }
.dash-chart .sub { font-family: "JetBrains Mono", ui-monospace, Menlo, monospace; font-size: 20px; color: #9ca3af; }
.dash-chart .track { position: relative; height: 16px; border-radius: 8px; background: rgba(255, 255, 255, 0.08);
  overflow: hidden; }
.dash-chart .bar { position: absolute; left: 0; top: 0; bottom: 0; width: 0; border-radius: 8px;
  background: linear-gradient(90deg, #4F1985 0%, #a86bf5 100%); }
.dash-chart .value { font-family: "JetBrains Mono", ui-monospace, Menlo, monospace; font-size: 26px; font-weight: 700;
  color: #d8b4fe; }

.dash-struct { flex-direction: row; align-items: center; gap: 16px; }
.dash-struct .stagebox { width: 168px; height: 104px; border-radius: 11px; background: #060608;
  border: 1px solid rgba(255, 255, 255, 0.10); flex-shrink: 0; }
.dash-struct .info { min-width: 0; display: flex; flex-direction: column; gap: 7px; }
.dash-struct .label { font-size: 22px; font-weight: 600; color: #ffffff; overflow-wrap: anywhere; }
.dash-struct .caption { font-size: 20px; color: #9ca3af; }
.dash-struct .view { display: inline-flex; align-items: center; gap: 7px; width: fit-content; padding: 6px 12px;
  border-radius: 9px; border: 1px solid rgba(168, 107, 245, 0.42); background: rgba(79, 25, 133, 0.14);
  color: #d8b4fe; font-size: 20px; font-weight: 500; }

.dash-answer .typed { white-space: pre-wrap; overflow-wrap: anywhere; }
.dash-caret { display: inline-block; width: 3px; height: 1.02em; border-radius: 1px; background: #a86bf5;
  box-shadow: 0 0 8px rgba(168, 107, 245, 0.9); vertical-align: text-bottom; }

.dash-progress { align-self: flex-start; display: flex; width: fit-content; align-items: center; gap: 9px;
  padding: 8px 16px; border: 1px solid rgba(168, 107, 245, 0.42); border-radius: 999px;
  background: linear-gradient(90deg, rgba(79, 25, 133, 0.34), rgba(79, 25, 133, 0.18));
  color: #ffffff; font-size: 20px; font-weight: 600; }

.dash-composer { position: absolute; left: 26px; right: 26px; bottom: 16px; border-radius: 18px;
  border: 1px solid rgba(255, 255, 255, 0.14); background: radial-gradient(65% 85% at 100% 0%,
  rgba(79, 25, 133, 0.18), transparent 62%), #13141b; box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.10);
  padding: 12px 16px 10px; }
.dash-composer .line { display: flex; align-items: center; min-height: 32px; font-size: 22px; line-height: 1.4;
  color: #ffffff; white-space: nowrap; overflow: hidden; }
.dash-composer .line .placeholder { color: #9ca3af; }
.dash-composer .actions { display: flex; align-items: center; gap: 8px; margin-top: 8px; padding-top: 9px;
  border-top: 1px solid rgba(255, 255, 255, 0.10); }
.dash-composer .chip { width: 30px; height: 30px; border-radius: 999px; border: 1px solid rgba(255, 255, 255, 0.10);
  background: #13141b; color: #9ca3af; display: inline-flex; align-items: center; justify-content: center; }
.dash-composer .hint { margin-left: auto; padding: 3px 9px; border-radius: 7px; border: 1px solid rgba(255, 255, 255, 0.10);
  background: #13141b; font-family: "JetBrains Mono", ui-monospace, Menlo, monospace; font-size: 20px;
  color: #9ca3af; }
.dash-composer .send { width: 34px; height: 34px; border-radius: 999px; display: inline-flex; align-items: center;
  justify-content: center; color: #ffffff; background: linear-gradient(180deg, #6b21a8 0%, #4F1985 100%);
  box-shadow: 0 8px 22px rgba(79, 25, 133, 0.48); }
.dash-composer .send.is-idle { opacity: 0.45; box-shadow: none; }`);
  document.head.appendChild(style);

  // ---- the dashboard's own lucide-style stroke icons, drawn inline
  const icon = (path, size = 15) =>
    `<svg width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" ` +
    `stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${path}</svg>`;
  const I = {
    check: icon('<polyline points="20 6 9 17 4 12"/>', 15),
    chevron: icon('<path d="m6 9 6 6 6-6"/>', 14),
    clip: icon('<path d="m21.44 11.05-9.19 9.19a6 6 0 0 1-8.49-8.49l8.57-8.57A4 4 0 1 1 18 8.84l-8.59 8.57a2 2 0 0 1-2.83-2.83l8.49-8.48"/>'),
    up: icon('<path d="m5 12 7-7 7 7"/><path d="M12 19V5"/>'),
    copy: icon('<rect width="13" height="13" rx="2" ry="2" x="9" y="9"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/>', 14),
    atom: icon('<circle cx="12" cy="12" r="1.6" fill="currentColor" stroke="none"/><ellipse cx="12" cy="12" rx="10" ry="4.4"/><ellipse cx="12" cy="12" rx="10" ry="4.4" transform="rotate(60 12 12)"/><ellipse cx="12" cy="12" rx="10" ry="4.4" transform="rotate(-60 12 12)"/>', 15),
    loader: `<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" ` +
      `stroke-linecap="round"><path d="M21 12a9 9 0 1 1-6.2-8.56"/></svg>`,
    b: `<svg width="18" height="18" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">` +
      `<path d="M6 3h7.2c3 0 5 1.7 5 4.3 0 1.8-1 3.2-2.6 3.8 2.1.5 3.4 2.1 3.4 4.3 0 3-2.3 4.6-5.6 4.6H6V3zm3.4 2.7v4.2h3.3c1.5 0 2.4-.8 2.4-2.1s-.9-2.1-2.4-2.1H9.4zm0 6.8v4.8h3.9c1.6 0 2.6-.9 2.6-2.4s-1-2.4-2.6-2.4H9.4z"/></svg>`,
  };
  // A schematic molecule placeholder, drawn by code: a ring, its bonds, substituents, and a ribbon.
  const MOLECULE_SVG = `<svg width="160" height="96" viewBox="0 0 164 100" aria-hidden="true">
    <g stroke="#a86bf5" stroke-width="2" fill="none" stroke-linecap="round">
      <polygon points="52,26 74,38 74,62 52,74 30,62 30,38"/>
      <line x1="52" y1="26" x2="52" y2="10"/><line x1="74" y1="62" x2="98" y2="76"/>
      <line x1="98" y1="76" x2="122" y2="62"/>
    </g>
    <g fill="#34d399"><circle cx="52" cy="10" r="5"/><circle cx="122" cy="62" r="5"/></g>
    <g fill="#818cf8"><circle cx="98" cy="76" r="4"/></g>
    <g stroke="#a47be0" stroke-width="2" fill="none" stroke-linecap="round" opacity="0.7">
      <path d="M126 28 q8 -10 16 0 q8 10 16 0"/><path d="M126 40 q8 -10 16 0 q8 10 16 0" opacity="0.45"/>
    </g></svg>`;

  const spinAt = (node, t) => { const deg = Math.round(t * 540) % 360; if (node._dashDeg !== deg) { node.style.transform = `rotate(${deg}deg)`; node._dashDeg = deg; } };
  const reveal = (node, t, at) => {
    const e = ease.out(clamp01((t - at) / 0.45));
    node.classList.toggle('dash-hidden', t < at);
    node.style.opacity = String(e);
    node.style.transform = `translateY(${(16 * (1 - e)).toFixed(2)}px)`;
  };
  const setVisible = (node, on) => { const value = on ? '' : 'none'; if (node.style.display !== value) node.style.display = value; };
  const setText = (node, text) => { if (node._dashText !== text) { node.textContent = text; node._dashText = text; } };
  const setWidth = (node, width) => { if (node._dashW !== width) { node.style.width = width; node._dashW = width; } };

  S.scenes.dashboard = {
    build(def) {
      const node = el('div', 'layer dashboard');
      const design = el('div', 'dash-design');

      const bar = el('div', 'dash-title', `<div class="dash-dots"><i></i><i></i><i></i></div><span class="title">${esc(def.title || 'Agent Scientist — Chat')}</span>`);
      if (def.model) bar.appendChild(el('div', 'dash-model', `<span class="dot"></span><span>${esc(def.model)}</span>${I.chevron}`));

      const column = el('div', 'dash-column');
      const q = def.question || {};
      const bubble = el('div', 'dash-item dash-user', `<p>${esc(q.text || '')}</p>`);
      column.appendChild(bubble);

      const chips = [];
      for (const tool of def.tools || []) {
        const chip = el('div', 'dash-item dash-tool',
          `<span class="ok"><span class="done">${I.check}</span><span class="spin">${I.loader}</span></span>` +
          `<span class="meta"><span class="name">${esc(tool.name)}</span><span class="status">${esc(tool.status || '')}</span></span>` +
          `<span class="state">Finished</span><span class="chev">${I.chevron}</span>`);
        chip.querySelector('.done').style.display = 'none';
        column.appendChild(chip);
        chips.push({ chip, done: chip.querySelector('.done'), spin: chip.querySelector('.spin'),
          state: chip.querySelector('.state'), at: tool.at, doneAt: tool.done });
      }
      const more = (def.toolTotal || 0) - (def.tools || []).length;
      let stepsNode = null;
      if (more > 0) {
        const names = (def.tools || []).map(tool => tool.name);
        stepsNode = el('div', 'dash-item dash-steps',
          `<span>${I.check}</span><span><b>${def.toolTotal} steps</b> completed (${esc(names.join(', '))} +${more} more)</span>`);
        column.appendChild(stepsNode);
      }

      const cards = [];
      for (const card of def.cards || []) {
        let inner = '';
        let extraClass = '';
        if (card.kind === 'chart') {
          extraClass = ' dash-chart';
          inner = `<div class="row"><span class="label">${esc(card.label)}</span>${card.sub ? `<span class="sub">${esc(card.sub)}</span>` : ''}</div>` +
            `<div class="track"><div class="bar"></div></div><div class="value">0</div>`;
        } else if (card.kind === 'structure') {
          extraClass = ' dash-struct';
          inner = `<div class="stagebox">${MOLECULE_SVG}</div>` +
            `<div class="info"><span class="label">${esc(card.label)}</span>` +
            `${card.caption ? `<span class="caption">${esc(card.caption)}</span>` : ''}` +
            `<span class="view">${I.atom}View structure</span></div>`;
        } else {
          inner = `<div class="who"><span class="mark">${I.b}</span>Agent Scientist<small>prediction</small></div>` +
            `<div class="text">${esc(card.text || '')}</div><div class="dash-foot"><span class="btn">${I.copy}Copy</span></div>`;
        }
        const cardNode = el('div', `dash-item dash-card${extraClass}`, inner);
        if (card.kind !== 'text') cardNode.setAttribute('data-zoom', card.kind);
        column.appendChild(cardNode);
        cards.push({ node: cardNode, kind: card.kind, at: card.at, value: card.value || 0, decimals: card.decimals || 2,
          max: card.max || 1, bar: cardNode.querySelector('.bar'), readout: cardNode.querySelector('.value') });
      }

      const progress = el('div', 'dash-item dash-progress', `<span class="spin">${I.loader}</span>Working…`);
      column.appendChild(progress);
      const answer = def.answer || {};
      const answerNode = el('div', 'dash-item dash-card dash-answer',
        `<div class="who"><span class="mark">${I.b}</span>Agent Scientist<small>final answer</small></div>` +
        `<div class="typed"></div><div class="dash-foot"><span class="btn">${I.copy}Copy</span></div>`);
      answerNode.setAttribute('data-zoom', 'answer');
      column.appendChild(answerNode);
      const typedEl = answerNode.querySelector('.typed');
      const answerText = document.createTextNode('');
      const caretEl = el('span', 'dash-caret');
      caretEl.style.display = 'none';
      typedEl.appendChild(answerText);
      typedEl.appendChild(caretEl);

      const composer = el('div', 'dash-composer',
        `<div class="line"><span class="text"></span><span class="placeholder">Message Agent Scientist…</span><span class="caret dash-caret"></span></div>` +
        `<div class="actions"><span class="chip">${I.clip}</span>` +
        `<span class="hint">Enter to send</span><span class="send">${I.up}</span></div>`);

      const body = el('div', 'dash-body');
      const scroll = el('div', 'dash-scroll');
      scroll.appendChild(column);
      body.appendChild(scroll);
      design.appendChild(bar);
      design.appendChild(body);
      design.appendChild(composer);
      node.appendChild(design);

      node._dash = {
        design, column, composer, bubble, chips, stepsNode, cards, progress, answerNode, typedEl, answerText, caretEl,
        qText: q.text || '', qAt: q.at || 0, qTypedBy: q.typedBy || q.at || 0,
        aText: answer.text || '', aAt: answer.at || 0, aWords: answer.words || [],
        lineText: composer.querySelector('.line .text'), linePlaceholder: composer.querySelector('.placeholder'),
        lineCaret: composer.querySelector('.line .caret'), send: composer.querySelector('.send'),
        progressSpin: progress.querySelector('.spin'),
        zoom: def.zoom || null,
        inited: false, events: null, rect: null, last: { typed: null, offset: -1, zoom: '' },
      };
      return node;
    },

    // The whole picture is a function of t alone.
    frame(live, layer, t) {
      const st = live.node._dash;
      if (!st) return;
      const node = live.node;
      if (!st.inited) initMeasurements(st);

      const slotW = node.clientWidth || W;
      const sFit = slotW / W;

      // composer: the question types itself, then is sent and the line clears
      const typing = t >= st.qAt && t < st.qTypedBy;
      const sent = t >= st.qTypedBy;
      let prefix = '';
      if (typing) {
        const p = clamp01((t - st.qAt) / Math.max(0.05, st.qTypedBy - st.qAt));
        prefix = st.qText.slice(0, Math.max(0, Math.round(p * st.qText.length)));
      }
      setText(st.lineText, prefix);
      setVisible(st.linePlaceholder, !typing);
      setVisible(st.lineCaret, typing);
      st.send.classList.toggle('is-idle', sent);
      reveal(st.bubble, t, st.qTypedBy);

      // tool chips light up in order
      let lastDone = 0;
      for (const chip of st.chips) {
        reveal(chip.chip, t, chip.at);
        const running = t >= chip.at && t < chip.doneAt;
        const done = t >= chip.doneAt;
        chip.chip.classList.toggle('is-running', running);
        setVisible(chip.done, done);
        setVisible(chip.spin, running);
        if (running) spinAt(chip.spin, t);
        setText(chip.state, done ? 'Finished' : 'Running');
        if (done) lastDone = Math.max(lastDone, chip.doneAt);
      }
      if (st.stepsNode) {
        const at = st.chips.length ? st.chips[st.chips.length - 1].doneAt : st.qTypedBy;
        reveal(st.stepsNode, t, at + 0.05);
      }

      // result cards arrive
      for (const card of st.cards) {
        reveal(card.node, t, card.at);
        if (card.kind === 'chart' && t >= card.at) {
          const p = ease.out(clamp01((t - card.at) / 0.7));
          setWidth(card.bar, `${(clamp01(card.value / Math.max(1e-6, card.max)) * 100 * p).toFixed(2)}%`);
          setText(card.readout, (card.value * p).toFixed(card.decimals));
        }
      }

      // the run is busy from the send until the answer begins
      const busy = sent && t < st.aAt && Boolean(st.chips.length || st.cards.length);
      setVisible(st.progress, busy);
      if (busy) { reveal(st.progress, t, st.qTypedBy); spinAt(st.progressSpin, t); }

      // the answer card types word by word on the beat's spoken times
      const words = st.aWords;
      let shown = '';
      if (t >= st.aAt && words.length) {
        let k = 0;
        while (k < words.length && t >= words[k].s) k++;
        shown = words.slice(0, k).map(w => w.text).join(' ');
      }
      if (st.last.typed !== shown) {
        st.answerText.nodeValue = shown;
        st.last.typed = shown;
      }
      reveal(st.answerNode, t, st.aAt);
      const aDone = words.length ? words[words.length - 1].e : st.aAt + 0.4;
      const typingAnswer = t >= st.aAt && t < aDone + 0.8;
      setVisible(st.caretEl, typingAnswer && ((t * 2.4) % 1 < 0.58));   // the blink is a function of t

      // the transcript stays pinned to the newest revealed item, exactly like the live page
      setScroll(st, t);

      // the zoom: a slow push into one card over the last seconds of the shot
      applyZoom(st, node, t, sFit);
    },

    // A cut that carries the layer away keeps a static copy of the current picture.
    snapshot(live) {
      return live.node.cloneNode(true);
    },
  };

  // ---- helpers -------------------------------------------------------

  function initMeasurements(st) {
    st.inited = true;
    // The answer card is laid out at its full size from the start, so heights never shift
    // while the words appear; measure everything once, then clear the typed text.
    st.answerText.nodeValue = st.aText;
    const designRect = st.design.getBoundingClientRect();
    const scale = designRect.width / W || 1;
    const columnRect = st.column.getBoundingClientRect();
    const viewportH = st.column.parentElement.clientHeight / scale;
    const bottomOf = (node2) => (node2.getBoundingClientRect().bottom - columnRect.top) / scale;
    const items = [{ node: st.bubble, at: st.qTypedBy }];
    for (const chip of st.chips) items.push({ node: chip.chip, at: chip.at });
    if (st.stepsNode) items.push({ node: st.stepsNode, at: st.chips.length ? st.chips[st.chips.length - 1].doneAt : st.qTypedBy });
    for (const card of st.cards) items.push({ node: card.node, at: card.at });
    items.push({ node: st.answerNode, at: st.aAt });
    st.events = items.map(item => ({ at: item.at, bottom: bottomOf(item.node) }));
    st.viewportH = viewportH;
    st.answerText.nodeValue = '';

    // zoom targets, in design coordinates, while the design transform is still the identity
    st.rect = {};
    for (const name of ['chart', 'structure', 'answer']) {
      const target = st.design.querySelector(`[data-zoom="${name}"]`);
      if (!target) continue;
      const r = target.getBoundingClientRect();
      st.rect[name] = { x: (r.x - designRect.x) / scale, y: (r.y - designRect.y) / scale,
        w: r.width / scale, h: r.height / scale };
    }
  }

  function setScroll(st, t) {
    let offset = 0;
    let previous = 0;
    for (const event of st.events) {
      if (t < event.at) break;
      const target = Math.max(0, event.bottom - st.viewportH + 6);
      offset = Math.max(offset, lerp(previous, target, ease.out(clamp01((t - event.at) / 0.55))));
      previous = target;
    }
    if (st.last.offset !== offset) {
      st.column.style.transform = `translateY(${(-offset).toFixed(1)}px)`;
      st.last.offset = offset;
    }
  }

  function applyZoom(st, node, t, sFit) {
    let transform = `translate(0px, 0px) scale(${sFit.toFixed(4)})`;
    const zoom = st.zoom;
    const rect = zoom && st.rect && st.rect[zoom.target];
    if (zoom && rect && zoom.end > zoom.start && t > zoom.start) {
      const p = clamp01((t - zoom.start) / (zoom.end - zoom.start));
      const e = ease.inout(p);
      const zEnd = Math.min(3.2, Math.max(1.12,
        Math.min((node.clientWidth * 0.86) / (rect.w * sFit), (H * 0.86) / (rect.h * sFit))));
      const scale = lerp(sFit, sFit * zEnd, e);
      const cx = rect.x + rect.w / 2;
      const cy = rect.y + rect.h / 2 - (st.last.offset || 0);   // where the card sits on screen now
      const tx = lerp(cx * sFit, node.clientWidth / 2, e) - cx * scale;
      const ty = lerp(cy * sFit, H / 2, e) - cy * scale;
      transform = `translate(${tx.toFixed(1)}px, ${ty.toFixed(1)}px) scale(${scale.toFixed(4)})`;
    }
    if (st.last.zoom !== transform) {
      st.design.style.transform = transform;
      st.last.zoom = transform;
    }
  }

})();
