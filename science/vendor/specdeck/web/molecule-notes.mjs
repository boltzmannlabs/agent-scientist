import {bindObservationReturn, infoButton, observationText} from './observation-display.mjs';

let noteSequence = 0;

// Notes change only panel visibility. Evidence selection and filters stay intact.
export function renderMoleculeNotes({parent, header, evidence, headings, molecules, preview, initiallyOpen = false}) {
  const document = parent.ownerDocument;
  const element = (tag, className, text) => {
    const node = document.createElement(tag);
    node.className = className;
    if (text !== undefined) node.textContent = text;
    return node;
  };
  const notes = [];
  function show(active, focus = true) {
    preview?.reset();
    header.hidden = evidence.hidden = Boolean(active);
    for (const note of notes) {
      note.card.hidden = note !== active;
      note.button.setAttribute('aria-expanded', String(note === active));
    }
    if (focus && active) active.card.focus();
  }
  for (const [moleculeId, heading] of headings) {
    const molecule = molecules[moleculeId];
    if (!molecule?.summary?.trim() && !molecule?.explanation?.trim()) continue;
    const button = infoButton(document);
    button.className = 'molecule-note-trigger';
    const label = element('span', 'molecule-note-trigger-title', heading.textContent || molecule.title);
    button.prepend(label);
    button.type = 'button';
    button.title = 'Molecule note';
    button.setAttribute('aria-label', 'Molecule note: ' + molecule.title);
    button.setAttribute('aria-expanded', 'false');
    const card = element('section', 'spectrum-detail-view spectrum-compact-inspector observation-card molecule-note-card');
    card.id = 'molecule-note-' + ++noteSequence;
    card.hidden = true;
    const title = element('header', 'spectrum-compact-header');
    title.append(element('span', 'spectrum-compact-heading agent-observation-title', molecule.title));
    card.append(title, observationText(document, {...molecule, summary:molecule.summary || ''}, 'observation-body'));
    button.setAttribute('aria-controls', card.id);
    const close = () => { show(null); button.focus(); };
    bindObservationReturn(card, 'Return to evidence', close);
    const activate = card.onkeydown;
    card.onkeydown = event => {
      if (event.key === 'Escape') { event.preventDefault(); close(); }
      else activate(event);
    };
    const note = {button, card};
    button.onclick = () => show(note);
    notes.push(note);
    heading.replaceChildren(button);
    parent.append(card);
  }
  if (initiallyOpen && notes.length) show(notes[0], false);
}
