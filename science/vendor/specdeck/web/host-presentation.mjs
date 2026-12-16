// Standard MCP Apps presentation, shared by hosts. No host-name detection.
export function createHostPresentation(app, document, onError) {
  let context = {}, pending = false;
  const buttons = ['.spectra-list', '.library-heading-actions'].map(selector => {
    const button = document.createElement('button');
    button.className = 'library-icon-button native-expand';
    button.type = 'button'; button.hidden = true;
    button.title = 'Full screen'; button.setAttribute('aria-label', 'Full screen');
    button.innerHTML = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" aria-hidden="true"><path d="M8 3H3v5m13-5h5v5M3 16v5h5m13-5v5h-5"/></svg>';
    button.onclick = async () => {
      if (pending || !context.availableDisplayModes?.includes('fullscreen')) return;
      pending = true; render();
      try { const result = await app.requestDisplayMode({mode:'fullscreen'}); update({displayMode:result.mode}); }
      catch(error) {onError(error);}
      finally {pending = false; render();}
    };
    document.querySelector(selector).append(button);
    return button;
  });
  function render() {
    for (const button of buttons) {
      button.hidden = context.displayMode !== 'inline' || !context.availableDisplayModes?.includes('fullscreen');
      button.disabled = pending;
    }
  }
  function update(next) {
    context = {...context, ...next};
    const root = document.documentElement;
    root.dataset.native = '';
    const dimension = context.containerDimensions;
    const height = dimension?.height ?? (context.displayMode === 'inline' ? Math.min(dimension?.maxHeight ?? 650,650) : null);
    if (Number.isFinite(height) && height > 0) root.style.setProperty('--native-height', height+'px');
    else root.style.removeProperty('--native-height');
    for (const side of ['top','right','bottom','left']) {
      const inset = context.safeAreaInsets?.[side];
      root.style.setProperty('--native-inset-'+side, Number.isFinite(inset) && inset > 0 ? inset+'px' : '0px');
    }
    render();
  }
  return {update};
}
