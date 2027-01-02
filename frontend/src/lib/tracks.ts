/* Sending a track of a board's soundtrack (v3.1), and how its name and length are written. */
import { API, ApiError } from './api';
import type { UploadMoment } from './soundtrack';

/** the name of the file, without its ending or the underscores */
export const titleOf = (file: string): string => file.replace(/\.[a-z0-9]{2,4}$/i, '').replace(/_+/g, ' ').trim().slice(0, 80) || file.slice(0, 80);

/** by its name, something the server could take: the rest is not even sent */
export const isTrackName = (file: string): boolean => /\.(mp3|m4a)$/i.test(file);

/** What was let go over the page: its files and, apart, the names of the folders (they cannot be uploaded). */
export function dropped(from: Pick<DataTransfer, 'items' | 'files'>): [files: File[], folders: string[]] {
  const folders = [...from.items].filter((i) => i.kind === 'file').map((i) => i.webkitGetAsEntry?.()).filter((e) => e?.isDirectory).map((e) => e!.name);
  // a folder also comes as a «file» with its name and no type
  return [[...from.files].filter((f) => f.type || !folders.includes(f.name)), folders];
}

/** 192.4 → 3:12 */
export const clock = (seconds: number): string => `${Math.floor(seconds / 60)}:${String(Math.floor(seconds) % 60).padStart(2, '0')}`;

/** The file as it is, in the body. With XMLHttpRequest: fetch does not say how much has gone. */
export function sendTrack(board: string, moment: UploadMoment, title: string, file: Blob, progress: (percent: number) => void): Promise<void> {
  return new Promise((done, fail) => {
    const x = new XMLHttpRequest();
    x.open('POST', `${API}/admin/soundtrack?${new URLSearchParams({ board, moment, title })}`);
    x.setRequestHeader('X-Requested-With', 'ptaspoly');
    x.setRequestHeader('Content-Type', 'application/octet-stream');
    x.upload.onprogress = (e) => e.lengthComputable && progress((100 * e.loaded) / e.total);
    x.onerror = () => fail(new ApiError(0, 'network'));
    x.onload = () => {
      if (x.status === 201) return done();
      let code = x.status === 413 ? 'track_too_big' : 'generic';
      try {
        code = JSON.parse(x.responseText).detail.code ?? code;
      } catch {
        /* not ours: a proxy's page */
      }
      fail(new ApiError(x.status, code));
    };
    x.send(file);
  });
}
