import {nativeViewLink} from '../hosts/codex/server.mjs';
import {destinationPath, validateDestination} from '../web/view-links.mjs';
import {createBrowserViewer} from './browser-viewer-client.mjs';

// The destination and library are shared; only native URL syntax belongs to a host.
export function createViewLinker(library, {env = process.env, browser = createBrowserViewer(library.root)} = {}) {
  return async destination => {
    const revision = await library.access(destination.report_id, ({pkg}) => {
      validateDestination(destination, {
        views:pkg.views, datasets:[...pkg.datasets.values()], annotations:pkg.doc.annotations || [],
      });
      return pkg.revision;
    });
    const base = env.SPECDECK_HOST === 'claude' ? undefined : env.SPECDECK_APP_LINK_BASE;
    const url = base ? nativeViewLink(base, destination)
      : new URL('?path=' + encodeURIComponent(destinationPath(destination)), await browser.open()).href;
    return {url, report_id:destination.report_id, view_id:destination.view_id, revision};
  };
}
