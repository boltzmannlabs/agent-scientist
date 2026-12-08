// @vitest-environment jsdom
import { act } from 'react';
import { createRoot, type Root } from 'react-dom/client';
import { MemoryRouter } from 'react-router';
import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import { ModelPickerDialog } from './ModelPickerDialog';
import type { ModelOptionsResult } from '@sci/shared';

let root: Root;
let container: HTMLDivElement;
const options: ModelOptionsResult = { provider: 'boltzmann_models', model: 'discoveryrsi', providers: [{
  slug: 'boltzmann_models', name: 'Boltzmann', models: ['discoveryrsi', 'qwen'],
  capabilities: {
    discoveryrsi: { reasoning: true, fast: false, supported_efforts: ['low', 'medium', 'high'], can_disable_reasoning: false },
    qwen: { reasoning: false, fast: false, supported_efforts: [] },
  },
}] };
async function click(text: string) {
  const button = Array.from(document.querySelectorAll('button')).find(b => b.textContent?.trim().startsWith(text));
  expect(button).toBeDefined();
  await act(async () => button!.click());
}
beforeEach(() => {
  (globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
  container = document.createElement('div'); document.body.append(container); root = createRoot(container);
});
afterEach(async () => { await act(async () => root.unmount()); container.remove(); vi.useRealTimers(); });

it('offers only supported efforts and preserves the selected effort through cost confirmation', async () => {
  const onApply = vi.fn().mockResolvedValueOnce({ confirm_required: true, confirm_message: 'Review cost' }).mockResolvedValueOnce({});
  await act(async () => root.render(<MemoryRouter><ModelPickerDialog loader={async () => options}
    onApply={onApply} onClose={vi.fn()} reasoningEffort="medium" /></MemoryRouter>));
  await click('discoveryrsi');
  const select = document.querySelector('[aria-label="Reasoning effort"]') as HTMLSelectElement;
  expect(Array.from(select.options).map(o => o.value)).toEqual(['', 'low', 'medium', 'high']);
  expect(select.value).toBe('medium');
  await act(async () => { select.value = 'high'; select.dispatchEvent(new Event('change', { bubbles: true })); });
  await click('Switch'); await click('Switch anyway');
  expect(onApply.mock.calls.map(call => call[0])).toEqual([
    expect.objectContaining({ model: 'discoveryrsi', reasoningEffort: 'high', persistGlobal: false, confirmExpensiveModel: false }),
    expect.objectContaining({ model: 'discoveryrsi', reasoningEffort: 'high', persistGlobal: false, confirmExpensiveModel: true }),
  ]);
});

it('does not send an effort for a route that declares no effort control', async () => {
  const request = vi.fn().mockImplementation(async (method: string) => method === 'model.options' ? options : {});
  await act(async () => root.render(<MemoryRouter><ModelPickerDialog gw={{ request } as never}
    sessionId="owned-session" onClose={vi.fn()} reasoningEffort="medium" /></MemoryRouter>));
  await click('qwen');
  expect(document.querySelector('[aria-label="Reasoning effort"]')).toBeNull();
  expect(document.body.textContent).toContain('provider manages');
  await click('Switch');
  expect(request).toHaveBeenCalledWith('config.set', expect.objectContaining({
    session_id: 'owned-session', value: 'qwen --provider boltzmann_models',
  }));
});

// A provider whose catalog is not in the server's cache yet: signed in, no models listed.
const unloaded: ModelOptionsResult = { provider: 'openai-codex', model: 'gpt-6.1-sol', providers: [
  { slug: 'boltzmann_models', name: 'Boltzmann models', authenticated: true, models: [] },
  { slug: 'anthropic', name: 'Anthropic', authenticated: false, source: 'canonical', models: [] },
] };
const boltzmann = { slug: 'boltzmann_models', name: 'Boltzmann models', authenticated: true, models: ['inkling', 'discoveryrsi'] };
const loaded: ModelOptionsResult = { ...unloaded, providers: [boltzmann, unloaded.providers[1]] };
async function openPicker(loader: (options?: { refresh?: boolean }) => Promise<ModelOptionsResult>) {
  await act(async () => root.render(<MemoryRouter><ModelPickerDialog loader={loader} onApply={vi.fn()} onClose={vi.fn()} /></MemoryRouter>));
}

it('loads a signed-in provider catalog by itself when the first response lists none', async () => {
  vi.useFakeTimers();
  const loader = vi.fn().mockResolvedValueOnce(unloaded).mockResolvedValue(loaded);
  await openPicker(loader);
  expect(document.body.textContent).toContain('0 models');
  await act(async () => { await vi.advanceTimersByTimeAsync(700); });
  expect(loader).toHaveBeenCalledTimes(2);
  // The list arrived from a plain re-read, not from an explicit refresh.
  expect(loader.mock.calls.every(([arg]) => !arg?.refresh)).toBe(true);
  expect(document.body.textContent).toContain('inkling');
});

it('does not re-read when every signed-in provider already lists its models', async () => {
  vi.useFakeTimers();
  const loader = vi.fn().mockResolvedValue(loaded);
  await openPicker(loader);
  await act(async () => { await vi.advanceTimersByTimeAsync(10_000); });
  expect(loader).toHaveBeenCalledTimes(1);
});

it('asks for an explicit refresh once when the catalog does not arrive by itself', async () => {
  vi.useFakeTimers();
  const loader = vi.fn().mockResolvedValue(unloaded);
  await openPicker(loader);
  await act(async () => { await vi.advanceTimersByTimeAsync(10_000); });
  // Open, three re-reads while the server's background fetch runs, then one refresh.
  expect(loader).toHaveBeenCalledTimes(5);
  expect(loader.mock.calls.filter(([arg]) => arg?.refresh)).toHaveLength(1);
});

it('keeps the model picked while another provider catalog was still loading', async () => {
  vi.useFakeTimers();
  const nvidia = (models: string[]) => ({ slug: 'nvidia', name: 'NVIDIA NIM', authenticated: true, models });
  const first = { ...loaded, providers: [boltzmann, nvidia([])] };
  const loader = vi.fn().mockResolvedValueOnce(first)
    .mockResolvedValue({ ...first, providers: [boltzmann, nvidia(['kimi-k3.1-pro'])] });
  await openPicker(loader);
  await click('inkling');
  await act(async () => { await vi.advanceTimersByTimeAsync(700); });
  expect(loader).toHaveBeenCalledTimes(2);
  const confirm = Array.from(document.querySelectorAll('button')).find(b => b.textContent?.trim() === 'Switch') as HTMLButtonElement;
  expect(confirm.disabled).toBe(false);
});
