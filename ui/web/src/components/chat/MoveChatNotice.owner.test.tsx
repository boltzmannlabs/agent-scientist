// @vitest-environment jsdom
import { act } from 'react';
import { createRoot } from 'react-dom/client';
import { expect, it, vi } from 'vitest';
import { MoveChatNotice } from './MoveChatNotice';

async function render(props: Partial<React.ComponentProps<typeof MoveChatNotice>> = {}) {
  (globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
  const host = document.createElement('div'); document.body.append(host); const root = createRoot(host);
  await act(async () => root.render(<MoveChatNotice movable={false} moving={false} error="" waiting={false}
    onMove={vi.fn().mockResolvedValue(true)} onCheck={vi.fn().mockResolvedValue(undefined)} onCancelWait={vi.fn()} {...props} />));
  return { host, root };
}
const text = (host: HTMLElement) => host.textContent ?? '';
const buttons = (host: HTMLElement) => [...host.querySelectorAll('button')].map(b => b.textContent?.trim());

it('names the terminal and asks to close there, with no move action', async () => {
  const { host, root } = await render({ ownerSurface: 'cli' });
  expect(host.querySelector('[role="status"]')?.textContent).toBe('This chat is open in the terminal');
  expect(text(host)).toContain('Close this chat in the terminal first, then open it here.');
  expect(buttons(host)).toEqual(['Check availability']);
  await act(async () => root.unmount()); host.remove();
});

it('names the desktop app the same way', async () => {
  const { host, root } = await render({ ownerSurface: 'desktop' });
  expect(host.querySelector('[role="status"]')?.textContent).toBe('This chat is open in the desktop app');
  expect(buttons(host)).toEqual(['Check availability']);
  await act(async () => root.unmount()); host.remove();
});

it('keeps the original wording and actions for a web holder, an unknown holder, and no field', async () => {
  for (const props of [{ ownerSurface: 'web' }, { ownerSurface: 'phone' }, { ownerSurface: '' }, {}]) {
    const { host, root } = await render(props);
    expect(host.querySelector('[role="status"]')?.textContent).toBe('This chat is open elsewhere');
    expect(text(host)).toContain('Keep using the other window.');
    expect(buttons(host)).toEqual(['Check availability']);
    await act(async () => root.unmount()); host.remove();
  }
});

it('never names the holder once a transfer applies: movable, waiting or moving', async () => {
  for (const props of [{ ownerSurface: 'cli', movable: true, supportsWait: true }, { ownerSurface: 'cli', waiting: true }, { ownerSurface: 'cli', moving: true }]) {
    const { host, root } = await render(props);
    expect(text(host)).not.toMatch(/open in the terminal|Close this chat in/);
    await act(async () => root.unmount()); host.remove();
  }
});
