import { renderToStaticMarkup } from 'react-dom/server';
import { MemoryRouter } from 'react-router';
import { expect, it } from 'vitest';
import { Markdown } from './Markdown';
it('renders comparison tables and preserves escaped pipes and inline formatting', () => {
  const html = renderToStaticMarkup(<Markdown content={'Comparison\n\n| Measure | Result |\n| --- | --- |\n| **Count** | 12 |\n| Symbol | a\\|b |'} />);
  expect(html).toContain('<table'); expect(html).toContain('<thead>');
  expect(html).toContain('Count</strong>'); expect(html).toContain('a|b');
  expect(html.match(/<td /g)).toHaveLength(4);
});
it('keeps code fences literal and blocks unsafe links inside table cells', () => {
  const html = renderToStaticMarkup(<Markdown content={'| Link | Value |\n| --- | --- |\n| [unsafe](javascript:alert) | <script>bad</script> |\n\n```text\n| A | B |\n| --- | --- |\n```'} />);
  expect(html.match(/<table/g)).toHaveLength(1);
  expect(html).not.toContain('href="javascript:'); expect(html).not.toContain('<script>');
  expect(html).toContain('&lt;script&gt;'); expect(html).toContain('<pre');
});
it('renders bare POSIX and Windows file paths as OutviewFile chips while keeping trailing text', () => {
  const html = renderToStaticMarkup(
    <MemoryRouter>
      <Markdown
        fileScope={{ profile: 'default' }}
        content={
          'Winning artifacts:\n\n' +
          '/home/boltzmann20/.sci/outputs/curriculum/20261214-100117-e015/artifacts/heavy_H-11.csv (32 heavy chains)\n' +
          'Windows copy: C:\\Users\\Admin\\.sci\\outputs\\light_L-11.csv'
        }
      />
    </MemoryRouter>,
  );
  expect(html).toContain('heavy_H-11.csv');
  expect(html).toContain('light_L-11.csv');
  expect(html).toContain('Preview');
  expect(html).toContain('Download heavy_H-11.csv');
  expect(html).toContain('Download light_L-11.csv');
  expect(html).toContain('Show in Files');
  expect(html).toContain('(32 heavy chains)');
});
it('does not convert URLs, /api/ paths, or cache spillover paths into file chips', () => {
  const html = renderToStaticMarkup(
    <MemoryRouter>
      <Markdown
        fileScope={{ profile: 'default' }}
        content={
          'URL https://example.com/a/b.csv and route /api/files/data.json and /home/user/.sci/cache/spillover/out.txt'
        }
      />
    </MemoryRouter>,
  );
  expect(html).not.toContain('Show in Files');
  expect(html).not.toContain('Download b.csv');
  expect(html).not.toContain('Download data.json');
  expect(html).not.toContain('Download out.txt');
  expect(html).toContain('https://example.com/a/b.csv');
  expect(html).toContain('/api/files/data.json');
  expect(html).toContain('/home/user/.sci/cache/spillover/out.txt');
});
