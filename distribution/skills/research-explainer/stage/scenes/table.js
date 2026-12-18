// The table: rows that appear in turn, inline bars or heat under the key columns, structure
// thumbnails, rows that glide into order on a word, a column that lights on its word, and a
// closing row. Everything is a pure function of time.
(() => {
  'use strict';
  const S = window.SciStage;
  const U = S.util;
  const WIDTH = 1544;                                  // the full slot's width
  const numeric = text => { const found = /-?\d+(?:\.\d+)?/.exec(String(text)); return found ? parseFloat(found[0]) : null; };

  document.head.appendChild(U.el('style', '', `
.layer.table { display: flex; flex-direction: column; justify-content: center; font-variant-numeric: tabular-nums; }
.layer.table .thead { display: flex; align-items: center; height: 46px; padding: 0 24px; box-sizing: border-box;
  color: var(--ink-2); font-size: 23px; letter-spacing: .05em; text-transform: uppercase; }
.layer.table .tbody { position: relative; }
.layer.table .trow { position: absolute; left: 0; right: 0; display: flex; align-items: center; padding: 0 24px;
  box-sizing: border-box; font-size: 34px; border-top: 1px solid var(--hair); will-change: top; }
.layer.table .cell { position: relative; padding: 0 18px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.layer.table .cell.num { text-align: right; }
.layer.table .cell.with-bar { padding-bottom: 14px; }
.layer.table .cell img { display: block; height: 74px; width: auto; max-width: 280px; }
.layer.table .cell .tbar { position: absolute; left: 18px; right: 18px; bottom: 5px; height: 4px; border-radius: 2px;
  background: rgba(56, 140, 250, .62); transform-origin: right center; }
.layer.table .cell.heat { box-shadow: inset 0 0 0 999px rgba(56, 140, 250, var(--heat, 0)); border-radius: 8px; }
.layer.table .trow.lead { color: #ffffff; font-weight: 700; box-shadow: inset 6px 0 0 var(--accent); }
.layer.table .trow.struck { color: var(--ink-3); text-decoration: line-through; }
.layer.table .trow.footer { color: var(--ink-2); font-size: 28px; border-top: 1px solid var(--ink-3); }
.layer.table .cell.focused { color: #ffffff; text-shadow: 0 0 18px rgba(56, 140, 250, .75); }
.layer.table .cell .unit { color: var(--ink-2); font-size: .72em; margin-left: 8px; }
.layer.table .table-caption { font-size: 24px; color: var(--ink-2); margin: 24px 24px 0; }`));

  const split = text => {                         // "64 %" or "20–30 °C": the number, then what follows it
    const found = /(-?\d+(?:\.\d+)?)(.*)/.exec(String(text));
    return found ? [found[1], found[2]] : [String(text), ''];
  };

  S.scenes.table = {
    build(def) {
      const row = def.rowHeight || 62;
      // A column is as wide as its longest cell asks for: structures fixed, text by its length.
      const weight = (column, index) => {
        if (column.visual === 'image') return 300;
        const longest = Math.max(12, ...def.rows.map(item => String(item.cells[index].text).length));
        return Math.min(column.visual ? 300 : 820, longest * (column.visual ? 22 : 19) + (column.visual ? 100 : 48));
      };
      const weights = def.columns.map(weight);
      const total = weights.reduce((sum, value) => sum + value, 0);
      const width = (column, index) => `${(weights[index] / total * 100).toFixed(3)}%`;
      const data = def.rows.filter(item => !item.footer);
      // The widest bar belongs to the largest magnitude, so a column of negative scores still reads.
      const maxima = def.columns.map((column, index) => Math.max(0, ...data.map(item => Math.abs(numeric(item.cells[index].text) ?? 0))));
      const node = U.el('div', 'layer table');
      node.innerHTML = `<div class="thead">${def.columns.map((column, index) =>
        `<div class="cell ${column.visual === 'image' ? '' : 'num'}" data-col="${index}" style="width:${width(column, index)}">${U.esc(column.name)}</div>`).join('')}</div>` +
        `<div class="tbody" style="height:${def.rows.length * row}px">${def.rows.map((item, index) => {
          const classes = ['trow', item.lead ? 'lead' : '', item.struck ? 'struck' : '', item.footer ? 'footer' : ''].join(' ');
          return `<div class="${classes}" data-cue="${U.esc(item.cue)}" data-row="${index}">${item.cells.map((cell, colIndex) => {
            const column = def.columns[colIndex];
            const value = numeric(cell.text);
            const [number, rest] = split(cell.text);
            let body = cell.image ? `<img alt="" src="${cell.image}">` : U.esc(cell.text);
            let bar = '', heat = '';
            if (!item.footer && value !== null && maxima[colIndex] > 0) {
              if (column.visual === 'bar') bar = `<span class="tbar" style="transform:scaleX(${(Math.abs(value) / maxima[colIndex]).toFixed(4)})"></span>`;
              if (column.visual === 'heat') heat = `--heat:${(0.06 + 0.26 * Math.abs(value) / maxima[colIndex]).toFixed(3)};`;
            }
            const kind = [column.visual === 'image' ? '' : 'num', column.visual === 'heat' ? 'heat' : '',
                          column.visual === 'bar' && bar ? 'with-bar' : ''].join(' ');
            return `<div class="cell ${kind}" data-col="${colIndex}" style="width:${width(column, colIndex)};${heat}">${body}${bar}</div>`;
          }).join('')}</div>`;
        }).join('')}</div>${def.caption ? `<p class="table-caption">${U.esc(def.caption)}</p>` : ''}`;
      return node;
    },
    frame(live, layer, t) {
      const def = live.def, row = def.rowHeight || 62;
      const rows = live.node.querySelectorAll('.trow');
      const p = def.sort ? U.ease.inout(U.clamp01((t - def.sort.at) / 0.7)) : 0;
      rows.forEach((node, index) => {
        const target = def.sort ? (def.sort.after[index] ?? index) : index;
        node.style.top = `${U.lerp(index, target, p) * row}px`;
        node.style.zIndex = String(10 + Math.round(p * 5));
      });
      let active = -1;
      for (const item of def.focus || []) if (t >= item.at) active = item.index;
      live.node.querySelectorAll('[data-col]').forEach(cell => cell.classList.toggle('focused', Number(cell.dataset.col) === active));
    },
    signature(live) {
      let text = '';
      live.node.querySelectorAll('.trow').forEach(node => { text += node.style.top + node.style.opacity + node.style.transform; });
      live.node.querySelectorAll('.cell.focused').forEach(node => { text += node.dataset.col; });
      return text;
    },
  };
})();
