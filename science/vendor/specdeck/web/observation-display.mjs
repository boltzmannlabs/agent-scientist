let viewNoteSequence = 0;
// Render semantic fields directly; line breaks never change their role.
export function observationText(document, observation, className, tag = 'p') {
  const body = document.createElement(tag);
  body.className = className;
  if (observation.summary?.trim()) {
    const summary = document.createElement('strong');
    summary.textContent = observation.summary;
    body.append(summary);
  }
  if (observation.explanation) {
    const explanation = document.createElement('span');
    explanation.className = 'observation-explanation';
    explanation.textContent = observation.explanation;
    body.append(explanation);
  }
  return body;
}

// A broad return target, while retaining normal text selection and copying.
export function bindObservationReturn(card, label, onReturn) {
  card.tabIndex = 0;
  card.setAttribute('role', 'button');
  card.title = label;
  let start, dragged = false;
  card.onpointerdown = event => {start = {x: event.clientX, y: event.clientY}; dragged = false;};
  card.onpointermove = event => {
    if (start && event.buttons && Math.hypot(event.clientX - start.x, event.clientY - start.y) > 4) dragged = true;
  };
  card.onpointercancel = () => {start = null; dragged = true;};
  card.onclick = () => {
    const selection = card.ownerDocument.getSelection();
    const selectingText = selection && !selection.isCollapsed &&
      (card.contains(selection.anchorNode) || card.contains(selection.focusNode));
    if (!dragged && !selectingText) onReturn();
    start = null;
  };
  card.onkeydown = event => {
    if (event.target === card && (event.key === 'Enter' || event.key === ' ')) {
      event.preventDefault();
      if (!event.repeat) onReturn();
    }
  };
}

// Keep visible and hidden evidence summaries aligned across every view type.
export function evidenceSummary(document, {title, prompt, summary, summaryTitle, visible, onShow, view, noteOpen = false, onNoteChange}) {
  const element = (tag, className, text) => {
    const node = document.createElement(tag);
    node.className = className;
    if (text !== undefined) node.textContent = text;
    return node;
  };
  const hasNote = !!(view?.summary?.trim() || view?.explanation?.trim());
  const textTag = hasNote ? 'span' : 'div';
  const empty = element('section', 'spectrum-inspector-empty');
  const note = element(textTag, 'spectrum-inspector-empty-note spectrum-inspector-empty-status');
  const instruction = element('span', '', prompt);
  note.append(instruction);
  if (!visible) {
    // Retain the normal prompt's wrapped height while showing the hidden status.
    instruction.style.visibility = 'hidden';
    instruction.setAttribute('aria-hidden', 'true');
    note.append(element('span', '', 'Annotations are currently hidden from view.'));
  }
  const footer = element(hasNote && visible ? 'span' : 'div', 'spectrum-inspector-empty-footer');
  if (visible) {
    if (summary) {
      const count = element(textTag, 'spectrum-inspector-empty-count', summary);
      if (summaryTitle) count.title = summaryTitle;
      footer.append(count);
    }
  } else {
    const show = element('button', 'evidence-action', 'Show annotations');
    show.type = 'button';
    show.onclick = onShow;
    footer.append(show);
  }
  const heading = element(textTag, 'spectrum-inspector-empty-title', title);
  if (hasNote) {
    const button = element('button', 'view-note-trigger');
    button.type = 'button';
    heading.append(infoIcon(document));
    button.append(heading, note);
    // Keep the independent Show annotations action outside the note button.
    if (visible) button.append(footer);
    empty.append(button);
    if (!visible) empty.append(footer);
    button.title = 'View explanation';
    button.setAttribute('aria-label', 'View explanation: ' + view.title);
    const card = element('section', 'spectrum-detail-view spectrum-compact-inspector observation-card view-note-card');
    card.id = 'view-note-' + ++viewNoteSequence;
    card.hidden = true;
    const header = element('header', 'spectrum-compact-header');
    header.append(element('span', 'spectrum-compact-heading agent-observation-title', view.title));
    card.append(header, observationText(document, {summary:view.summary || '', explanation:view.explanation}, 'observation-body'));
    button.setAttribute('aria-controls', card.id);
    button.setAttribute('aria-expanded', 'false');
    const render = open => {
      button.hidden = footer.hidden = open;
      card.hidden = !open;
      empty.classList.toggle('view-note-open', open);
      button.setAttribute('aria-expanded', String(open));
    };
    const show = open => {
      render(open);
      onNoteChange?.(open);
      (open ? card : button).focus();
    };
    bindObservationReturn(card, 'Return to view summary', () => show(false));
    const activate = card.onkeydown;
    card.onkeydown = event => {
      if (event.key === 'Escape') {event.preventDefault(); show(false);}
      else activate(event);
    };
    button.onclick = () => show(true);
    empty.append(card);
    render(noteOpen); // Restore presentation without moving focus or changing the preference.
  } else {
    empty.append(heading, note, footer);
  }
  return empty;
}

// Shared Circle Info control for molecule and view notes.
export function infoButton(document) {
  const button = document.createElement('button');
  button.className = 'molecule-info-button';
  button.type = 'button';
  button.append(infoIcon(document));
  return button;
}

function infoIcon(document) {
  const svgElement = (tag, attributes) => {
    const node = document.createElementNS('http://www.w3.org/2000/svg', tag);
    for (const [key, value] of Object.entries(attributes)) node.setAttribute(key, value);
    return node;
  };
  const icon = svgElement('svg', {
    viewBox: '0 0 24 24', fill: 'none', stroke: 'currentColor',
    'stroke-width': 1.8, 'stroke-linecap': 'round', 'stroke-linejoin': 'round',
    'aria-hidden': 'true', focusable: 'false',
  });
  icon.append(svgElement('circle', {cx: 12, cy: 12, r: 10}), svgElement('path', {d: 'M12 16v-4 M12 8h.01'}));
  return icon;
}
