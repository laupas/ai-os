/** The API addresses of a space and its files; a path inside the space always goes in the query. */
export const spaceApi = (name: string) => `/api/spaces/${encodeURIComponent(name)}`;

export const fileUrl = (space: string, path: string, extra = "") =>
  `${spaceApi(space)}/file?path=${encodeURIComponent(path)}${extra}`;

export const parentOf = (path: string) => (path.includes("/") ? path.slice(0, path.lastIndexOf("/")) : "");

export const joinPath = (folder: string, name: string) => [folder, name].filter(Boolean).join("/");

export function sizeOf(bytes: number): string {
  if (bytes >= 1_000_000_000) return `${(bytes / 1_000_000_000).toFixed(1)} GB`;
  if (bytes >= 1_000_000) return `${(bytes / 1_000_000).toFixed(1)} MB`;
  return `${Math.max(1, Math.round(bytes / 1000))} KB`;
}

const PICTURES = /\.(png|jpe?g|gif|webp)$/i;
const TEXTS = /\.(txt|md|markdown|csv|json)$/i;
const PAGES = /\.html?$/i;

/** How the console shows a file: as a picture, as text, as a sandboxed page, or not at all. */
export function previewKind(path: string): "picture" | "text" | "page" | null {
  if (PICTURES.test(path)) return "picture";
  if (TEXTS.test(path)) return "text";
  if (PAGES.test(path)) return "page";
  return null;
}

/** Sends a file as the raw body: a space takes it under `path`, a file there becoming a version. */
export async function uploadFile(space: string, path: string, file: Blob): Promise<void> {
  const response = await fetch(fileUrl(space, path), {
    method: "PUT",
    headers: { "X-Aios": "1", "Content-Type": "application/octet-stream" },
    body: file,
  });
  if (!response.ok) throw new Error((await response.text()) || String(response.status));
}
