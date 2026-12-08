// @vitest-environment jsdom
import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import { downloadOutputFile, type OutputFileScope } from './output-files';

const mocks = vi.hoisted(() => ({ authed: vi.fn(), ticket: vi.fn() }));
vi.mock('./api', () => ({
  authedFetch: mocks.authed,
  fetchJSON: mocks.ticket,
  SCI_BASE_PATH: '',
}));

const scope: OutputFileScope = { profile: 'lab' };
const file = { path: '/workspace/outputs/result.csv', name: 'result.csv' };
const ok = (body: BodyInit | null, contentType = 'text/csv') =>
  new Response(body, { status: 200, headers: { 'Content-Type': contentType } });

let appended: HTMLAnchorElement[];
beforeEach(() => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  mocks.authed.mockReset(); mocks.ticket.mockReset();
  appended = [];
  vi.spyOn(document.body, 'append').mockImplementation((...nodes) => { appended.push(...nodes as HTMLAnchorElement[]); });
  vi.spyOn(URL, 'createObjectURL').mockReturnValue('blob:mock');
  vi.spyOn(URL, 'revokeObjectURL').mockImplementation(() => {});
  HTMLAnchorElement.prototype.click = vi.fn();
});
afterEach(() => { vi.restoreAllMocks(); });
const anchor = () => appended[0]!;

it('downloads through a ticket when the serving surface mints one', async () => {
  mocks.authed.mockResolvedValue(ok(null));
  mocks.ticket.mockResolvedValue({ ticket: 't-123' });
  await downloadOutputFile(file, scope);
  expect(anchor().getAttribute('href')).toBe(`/api/fs/download?path=${encodeURIComponent(file.path)}&profile=lab&ticket=t-123`);
  expect(anchor().getAttribute('download')).toBe('result.csv');
  expect(mocks.ticket).toHaveBeenCalledWith('/api/files/ticket', expect.objectContaining({ method: 'POST' }));
});

it('falls back to the authenticated stream when the surface does not mint tickets', async () => {
  mocks.authed
    .mockResolvedValueOnce(ok(null))                       // HEAD precheck
    .mockResolvedValueOnce(ok('id,name\n1,ok\n'));         // fallback stream
  mocks.ticket.mockRejectedValue(new Error('Not Found'));  // dashboard policy: tickets off
  await downloadOutputFile(file, scope);
  expect(mocks.authed).toHaveBeenNthCalledWith(2, `/api/fs/download?path=${encodeURIComponent(file.path)}&profile=lab`);
  expect(URL.createObjectURL).toHaveBeenCalledTimes(1);
  expect(anchor().getAttribute('href')).toBe('blob:mock');
  expect(anchor().getAttribute('download')).toBe('result.csv');
  expect(URL.revokeObjectURL).toHaveBeenCalledWith('blob:mock');
});

it('reports the precheck failure instead of attempting a download', async () => {
  mocks.authed.mockResolvedValue(new Response(null, { status: 404 }));
  await expect(downloadOutputFile(file, scope)).rejects.toThrow('no longer available');
  expect(mocks.ticket).not.toHaveBeenCalled();
});
