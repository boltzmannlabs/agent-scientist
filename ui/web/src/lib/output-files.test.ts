// @vitest-environment jsdom
import { afterEach, expect, it, vi } from 'vitest';
import { downloadOutputFile, outputFileReference, outputFilesInResult, outputFilesInResponse, outputFilesLink } from './output-files';

afterEach(() => { vi.restoreAllMocks(); vi.unstubAllGlobals(); delete window.__HERMES_SESSION_TOKEN__; });

it('recognizes files independently of extensions, preserves paths and scope, and excludes external/executable links', () => {
  for (const name of ['pairs.csv', 'model.pdb', 'reads.fasta', 'report.pdf', 'plot.png', 'report.docx', 'data.xlsx',
    'outputs.zip', 'weights.safetensors', 'archive.unknown', 'README', '测量 report.json', 'script.exe']) {
    const path = '/workspace/outputs/' + name;
    const file = outputFileReference(path)!;
    expect(file).toEqual({ path, name });
    expect(outputFilesInResult(JSON.stringify({ result: { output_paths: [path] } }))).toEqual([file]);
    expect(outputFilesInResult(JSON.stringify({ provider_specific_result: { arbitrary_name: path } }))).toEqual([]);
    const query = new URL(outputFilesLink(file, { profile: 'lab a', sessionId: 'saved&1' }), 'https://sci.test').searchParams;
    expect(query.get('path')).toBe('/workspace/outputs');
    expect(query.get('file')).toBe(path); expect(query.get('profile')).toBe('lab a'); expect(query.get('session_id')).toBe('saved&1');
  }
  expect(outputFileReference('file:///C:/Lab/run%20one/file.csv')?.path).toBe('C:/Lab/run one/file.csv');
  expect(outputFileReference('C:\\Lab\\run one\\file.csv')?.name).toBe('file.csv');
  const relative = outputFileReference('outputs/report.csv', undefined, true)!;
  expect(new URL(outputFilesLink(relative, { profile: 'a', sessionId: 'saved' }), 'https://sci.test').searchParams.get('path')).toBe('outputs');
  for (const path of ['https://other.test/report.csv', 'javascript:/report.csv', '//other/report.csv',
    'file://other/report.csv', '\\\\other\\report.csv', '/project/bad\0.txt', '/project/bad\n.txt']) expect(outputFileReference(path, 'https://sci.test')).toBeNull();
  expect(outputFilesInResult('```python\nprint("/workspace/secret.csv")\n```')).toEqual([]);
});

it('reads only output_paths and excludes GCP, instructions, unrelated fields and inferred filenames', () => {
  const local = '/workspace/outputs/docking_res.json';
  const result = { output_paths: [local], gcp_paths: ['bucket/job/docking_res.json'],
    path: '/workspace/input.csv', files: [{ path: '/workspace/unused.csv' }],
    content: 'Saved `/workspace/example.csv`', metadata: { output_paths: ['/workspace/example.csv'] } };
  expect(outputFilesInResult(JSON.stringify(result))).toEqual([{ path: local, name: 'docking_res.json' }]);
  expect(outputFilesInResult(JSON.stringify({ results: [{ result: JSON.stringify(result) }] }))).toEqual([{ path: local, name: 'docking_res.json' }]);
  expect(outputFilesInResult('Saved `/workspace/example.csv`')).toEqual([]);
  expect(outputFilesInResult(JSON.stringify({ gcp_paths: ['bucket/job/res.json'] }))).toEqual([]);
  expect(outputFilesInResponse('Saved in /workspace/outputs/\nnot-downloaded.csv')).toEqual([]);
});

it('checks errors with authenticated HEAD then uses native downloads without buffering bytes or persisting tokens', async () => {
  window.__HERMES_SESSION_TOKEN__ = 'fixture-only-token';
  const fetch = vi.fn().mockResolvedValue({ ok: true, status: 200, blob: vi.fn(), json: async () => ({ ticket: 'path-bound-fixture-ticket' }) });
  vi.stubGlobal('fetch', fetch);
  const click = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(function (this: HTMLAnchorElement) {
    const query = new URL(this.href).searchParams;
    expect(query.get('profile')).toBe('a'); expect(query.get('session_id')).toBe('a-session');
    expect(query.has('token')).toBe(false); expect(query.get('ticket')).toBe('path-bound-fixture-ticket'); expect(this.download).toBe('a file.unknown');
  });
  const file = outputFileReference('/workspace/a file.unknown')!;
  await downloadOutputFile(file, { profile: 'a', sessionId: 'a-session' });
  expect(fetch.mock.calls[0][1].method).toBe('HEAD');
  expect(fetch.mock.calls[0][1].headers.get('X-Hermes-Session-Token')).toBe('fixture-only-token');
  expect(fetch.mock.calls[0][0]).not.toContain('token=');
  expect(fetch.mock.calls[1][0]).toContain('/api/files/ticket');
  expect(JSON.parse(fetch.mock.calls[1][1].body)).toMatchObject({ route: 'download', profile: 'a', session_id: 'a-session', path: file.path });
  expect(click).toHaveBeenCalledOnce(); expect(document.querySelector('a')).toBeNull();
  for (const status of [401, 403, 404, 409, 413]) {
    fetch.mockResolvedValueOnce({ ok: false, status });
    await expect(downloadOutputFile(file, { profile: 'a' })).rejects.toThrow();
  }
  expect(click).toHaveBeenCalledOnce();
});


it('resolves result filenames across formats without guessing a folder or using hidden references', () => {
  const known = [{ name: 'report.pdf', path: '/workspace/project one/report.pdf' }];
  expect(outputFilesInResponse('Download report.pdf and an unrelated.csv', known)).toEqual(known);
  expect(outputFilesInResponse('Read `contract.json`. Use `/boltzmann_login` or `/tmp`.')).toEqual([]);
  expect(outputFilesInResponse('Results saved in `C:\\Lab\\outputs\\`\n\n| File |\n| --- |\n| results.csv / structure.pdb |').map(file => file.path)).toEqual([]);
  expect(outputFilesInResponse('Saved in /custom/cache/spillover/\ncall_123.txt')).toEqual([]);
  expect(outputFilesInResponse('Saved in /workspace/outputs/\n```python\nprint("example.csv")\n```')).toEqual([]);
});
