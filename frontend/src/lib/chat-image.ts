/**
 * Images in the game chat (#253): what the browser does before sending one.
 *
 * The picture is drawn again on a canvas, with its longest side at most MAX_SIDE px, and encoded
 * as WebP (JPEG where the browser cannot make WebP). Drawing it again leaves the camera's
 * metadata behind (EXIF: where and when it was taken, the phone), and turns any format the
 * browser can open (HEIC on an iPhone, a GIF, a big PNG screenshot) into a small file.
 * The server checks it again (services/images.py) and refuses anything over MAX_BYTES.
 */

export const MAX_SIDE = 1600;
/** the same limit as the backend (services/images.py MAX_BYTES) */
export const MAX_BYTES = 2 * 1024 * 1024;

/** a picture ready to send: what goes to the API and what the preview shows */
export type PreparedImage = { base64: string; dataUrl: string; width: number; height: number; type: string; bytes: number };

/** the size that fits within `max` on its longest side, keeping the shape (never bigger) */
export function fitWithin(width: number, height: number, max = MAX_SIDE): { width: number; height: number } {
  if (width <= 0 || height <= 0) return { width: 0, height: 0 };
  const scale = Math.min(1, max / Math.max(width, height));
  return { width: Math.max(1, Math.round(width * scale)), height: Math.max(1, Math.round(height * scale)) };
}

type ClipItem = { kind: string; type: string; getAsFile: () => File | null };

/**
 * The image someone pasted, if any. When the clipboard also has plain text (cells copied from a
 * spreadsheet come as text and as a picture of them) the text wins: pasting works as usual.
 */
export function imageFromClipboard(items: ArrayLike<ClipItem> | null | undefined): File | null {
  if (!items) return null;
  const list = Array.from(items);
  if (list.some((i) => i.kind === 'string' && i.type === 'text/plain')) return null;
  const item = list.find((i) => i.kind === 'file' && i.type.startsWith('image/'));
  return item?.getAsFile() ?? null;
}

/** a file someone chose or pasted looks like a picture (the browser will tell for sure when it opens it) */
export function looksLikeImage(file: { type: string; name?: string }): boolean {
  return file.type.startsWith('image/') || (!file.type && /\.(jpe?g|png|webp|gif|heic|heif|avif|bmp)$/i.test(file.name ?? ''));
}

/** the attempts, from the best to the smallest, until the file fits under MAX_BYTES */
export const ATTEMPTS = [
  { side: MAX_SIDE, quality: 0.82 },
  { side: 1280, quality: 0.75 },
  { side: 1024, quality: 0.68 },
  { side: 800, quality: 0.6 }
];

let webp: boolean | undefined;
/** older Safari cannot encode WebP (it makes a PNG instead): JPEG there */
function canMakeWebp(): boolean {
  if (webp === undefined) {
    const c = document.createElement('canvas');
    c.width = c.height = 1;
    webp = c.toDataURL('image/webp').startsWith('data:image/webp');
  }
  return webp;
}

function toBlob(canvas: HTMLCanvasElement, type: string, quality: number): Promise<Blob | null> {
  return new Promise((resolve) => canvas.toBlob(resolve, type, quality));
}

function readAsDataUrl(blob: Blob): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result));
    reader.onerror = () => reject(reader.error);
    reader.readAsDataURL(blob);
  });
}

/** open the picture, turned the right way up (phones save it sideways and say so in the EXIF) */
async function open(file: Blob): Promise<{ source: CanvasImageSource; width: number; height: number; close: () => void }> {
  if (typeof createImageBitmap === 'function') {
    try {
      const bmp = await createImageBitmap(file, { imageOrientation: 'from-image' });
      return { source: bmp, width: bmp.width, height: bmp.height, close: () => bmp.close() };
    } catch {
      /* an older browser: through an <img> below */
    }
  }
  // a data: URL, not a blob: one (the page's Content-Security-Policy allows only data: images)
  const url = await readAsDataUrl(file);
  const img = new Image();
  img.src = url;
  await img.decode();
  return { source: img, width: img.naturalWidth, height: img.naturalHeight, close: () => {} };
}

/** shrink, clean and encode a picture to send. Throws when the browser cannot open it. */
export async function prepareImage(file: Blob): Promise<PreparedImage> {
  const pic = await open(file);
  try {
    if (!pic.width || !pic.height) throw new Error('empty image');
    const type = canMakeWebp() ? 'image/webp' : 'image/jpeg';
    let out: Blob | null = null;
    let size = { width: 0, height: 0 };
    for (const step of ATTEMPTS) {
      size = fitWithin(pic.width, pic.height, step.side);
      const canvas = document.createElement('canvas');
      canvas.width = size.width;
      canvas.height = size.height;
      const ctx = canvas.getContext('2d');
      if (!ctx) throw new Error('no canvas');
      if (type === 'image/jpeg') {
        ctx.fillStyle = '#fff'; // JPEG has no transparency: on white, not black
        ctx.fillRect(0, 0, size.width, size.height);
      }
      ctx.drawImage(pic.source, 0, 0, size.width, size.height);
      out = await toBlob(canvas, type, step.quality);
      if (out && out.size <= MAX_BYTES) break;
    }
    if (!out || out.size > MAX_BYTES) throw new Error('too big');
    const dataUrl = await readAsDataUrl(out);
    return { base64: dataUrl.slice(dataUrl.indexOf(',') + 1), dataUrl, ...size, type: out.type, bytes: out.size };
  } finally {
    pic.close();
  }
}
