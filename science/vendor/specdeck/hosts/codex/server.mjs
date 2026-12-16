// Optional presentation metadata; scientific schemas and handlers are shared.
import {destinationPath} from '../../web/view-links.mjs';

export function nativeViewLink(base, destination) {
  if (typeof base !== 'string' || !/^codex:\/\/plugins\/[^/?#]+\/app\/specdeck_home$/.test(base))
    throw new Error('Codex evidence links are not configured for this installation');
  return base + '?path=' + encodeURIComponent(destinationPath(destination));
}

export function entrypointMetadata(type, extra = {}, env = process.env) {
  return env.SPECDECK_HOST === 'claude' ? {} : {'openai/ui': {entrypoints:[{type, ...extra}]}};
}
export function displayMetadata(env = process.env) {
  return env.SPECDECK_HOST === 'claude' ? {} : {'openai/ui': {preferredDisplayMode:'fullscreen', availableDisplayModes:['inline','fullscreen']}};
}
