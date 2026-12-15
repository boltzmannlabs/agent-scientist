// CSS columns fragment long text into pages without truncating it or introducing
// a scrollable inspector. Only the current page's controls participate in Tab.
export function createPagedPanel(host) {
  host.classList.add("paged-panel");
  const viewport = document.createElement("div");
  viewport.className = "inspector-page-viewport";
  const content = document.createElement("div");
  content.className = "inspector-page-content";
  viewport.append(content);
  const controls = document.createElement("nav");
  controls.className = "inspector-pagination";
  controls.setAttribute("aria-label", "Details pages");
  const previous = document.createElement("button"),
    next = document.createElement("button"),
    label = document.createElement("span");
  previous.textContent = "‹";
  previous.setAttribute("aria-label", "Previous details page");
  next.textContent = "›";
  next.setAttribute("aria-label", "Next details page");
  label.setAttribute("aria-live", "polite");
  controls.append(previous, label, next);
  host.append(viewport, controls);
  let page = 0,
    pages = 1,
    queued = false,
    scrollable = false;
  const originalTabIndex = new WeakMap();
  function show() {
    const width = viewport.clientWidth;
    viewport.scrollLeft = 0; // Pagination owns horizontal position, including after focus.
    content.style.transform = `translateX(${-page * (width + 24)}px)`;
    label.textContent = `${page + 1} / ${pages}`;
    previous.disabled = page === 0;
    next.disabled = page === pages - 1;
    const r = viewport.getBoundingClientRect();
    for (const el of content.querySelectorAll(
      "button,a,input,select,textarea,summary,[tabindex]",
    )) {
      if (!originalTabIndex.has(el))
        originalTabIndex.set(el, el.getAttribute("tabindex"));
      const bounds = el.getBoundingClientRect(),
        visible = bounds.right > r.left + 1 && bounds.left < r.right - 1;
      const original = originalTabIndex.get(el);
      if (!visible) el.setAttribute("tabindex", "-1");
      else if (original === null) el.removeAttribute("tabindex");
      else el.setAttribute("tabindex", original);
    }
  }
  function measure() {
    queued = false;
    // Measure the full panel first: old paging controls must not force another page.
    controls.hidden = true;
    const width = viewport.clientWidth;
    if (!width || !viewport.clientHeight) return;
    if (scrollable) {
      page = 0;
      pages = 1;
      content.style.columnWidth = "auto";
      show();
      return;
    }
    content.style.columnWidth = width + "px";
    pages = Math.max(
      1,
      Math.ceil((content.scrollWidth + 24 - 1) / (width + 24)),
    );
    controls.hidden = pages === 1;
    if (pages > 1) {
      // Showing controls reduces the page height and may add another column.
      pages = Math.max(1, Math.ceil((content.scrollWidth + 24 - 1) / (width + 24)));
    }
    page = Math.min(page, pages - 1);
    show();
  }
  function schedule() {
    if (!queued) {
      queued = true;
      requestAnimationFrame(measure);
    }
  }
  previous.onclick = () => {
    page = Math.max(0, page - 1);
    show();
  };
  next.onclick = () => {
    page = Math.min(pages - 1, page + 1);
    show();
  };
  // Disclosure changes alter column count without changing the viewport or text.
  content.addEventListener("toggle", schedule, true);
  new ResizeObserver(schedule).observe(viewport);
  new MutationObserver(() => {
    page = 0;
    schedule();
  }).observe(content, { childList: true, subtree: true, characterData: true });
  return { content, setScrollable(value) {
    scrollable = value;
    host.classList.toggle("evidence-index-panel", value);
    viewport.scrollTop = 0;
    schedule();
  } };
}
