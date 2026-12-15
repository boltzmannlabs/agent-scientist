import {getTheme} from './theme.mjs';
// Image anchors use normalized coordinates: top-left (0,0), bottom-right (1,1).
// The camera covers the fixed viewing box, including any space around the image.
// Expand one axis to preserve aspect ratio; camera bounds may extend beyond [0,1].
// Only stored image anchors are constrained to the image itself.
export function fitImageWindow(asset, window, available) {
  const spans = {x:window.x[1]-window.x[0],y:window.y[1]-window.y[0]};
  const ratio = available.width / available.height * asset.height / asset.width;
  if (spans.x / spans.y < ratio) spans.x = spans.y * ratio;
  else spans.y = spans.x / ratio;
  return Object.fromEntries(['x','y'].map(axis => {
    const center = (window[axis][0] + window[axis][1]) / 2;
    const lo = center-spans[axis]/2;
    return [axis,[lo,lo+spans[axis]]];
  }));
}

export function drawImageView(context, image, window, rect) {
  const width = rect.width / (window.x[1] - window.x[0]);
  const height = rect.height / (window.y[1] - window.y[0]);
  // Draw the complete decoded image, clipped only by the fixed viewport.
  // This also avoids assuming decoded and file pixel dimensions are identical.
  context.save();
  context.beginPath(); context.rect(rect.left, rect.top, rect.width, rect.height); context.clip();
  if (getTheme().mode === 'dark') {
    context.fillStyle = '#ffffff';
    context.fillRect(rect.left - window.x[0] * width, rect.top - window.y[0] * height, width, height);
  }
  context.drawImage(image, rect.left - window.x[0] * width,
    rect.top - window.y[0] * height, width, height);
  context.restore();
}

export function imageRegion(asset_id, coordinates) {
  const bounds = Object.fromEntries(['x', 'y'].map(axis => [axis,
    coordinates[axis].map(value => Math.max(0, Math.min(1, value))).sort((a, b) => a - b)]));
  if (['x', 'y'].some(axis => bounds[axis][0] === bounds[axis][1])) return null;
  return {asset_id, kind: 'region', coordinates: bounds};
}

export function imageContext(asset) {
  if (!asset) return undefined;
  const {id, mime_type, width, height, sha256} = asset;
  return {id, mime_type, width, height, sha256, provenance:asset.details?.provenance,
    coordinate_system: 'normalized; origin top-left; x rightward, y downward'};
}
