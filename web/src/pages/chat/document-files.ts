// Documents for a chat message: PDFs, Excel, Word and PowerPoint files, and text
// files of any kind (CSV, code, YAML, JSON, notes), sent as they are. The server looks at the bytes and keeps only what
// really is one (`DocumentKeeper`); old binary Office files (.doc, .xls, .ppt) are
// not read.

export const MAX_FILES = 10;
/** What the server keeps of one document. */
export const MAX_FILE_MB = 32;
/** What one message may carry in all: the server takes 48 MB of base64. */
const MAX_TOTAL_BYTES = 34 * 1024 ** 2;

export interface PendingFile {
  /** Base64, without a data: prefix. */
  data: string;
  name: string;
  size: number;
}

const TYPES = [
  "application/pdf",
  "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
  "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
  "application/vnd.openxmlformats-officedocument.presentationml.presentation",
  "text/csv",
  "text/plain",
  "text/markdown",
];
const SUFFIXES = /\.(pdf|xlsx|docx|pptx|csv|txt|md|log|json|ya?ml|toml|xml)$/i;

/** A document by the type or name the browser gives it. Any other file may still be
 * text, which only its bytes tell: `isDocumentFile`. */
export function isDocument(file: File): boolean {
  return TYPES.includes(file.type) || file.type.startsWith("text/") || SUFFIXES.test(file.name);
}

/** Whether a file is a document to send: one known by name, or any file whose
 * first bytes read as text (UTF-8 without NUL bytes, or UTF-16 with its mark), as
 * the server decides too. A picture or an archive is not. */
export async function isDocumentFile(file: File): Promise<boolean> {
  if (isDocument(file)) return true;
  if (file.type.startsWith("image/") || file.type.startsWith("audio/") || file.type.startsWith("video/")) return false;
  try {
    const head = new Uint8Array(await file.slice(0, 8192).arrayBuffer());
    if ((head[0] === 0xff && head[1] === 0xfe) || (head[0] === 0xfe && head[1] === 0xff)) return true;
    if (head.includes(0)) return false;
    new TextDecoder("utf-8", { fatal: true }).decode(head, { stream: true });
    return true;
  } catch {
    return false;
  }
}

/** What kind of document a file name or an artifact format names, for its icon. */
export type DocumentKind = "pdf" | "sheet" | "word" | "slides" | "text";

export function documentKind(nameOrFormat: string): DocumentKind {
  const ext = nameOrFormat.toLowerCase().split(".").pop() ?? "";
  if (ext === "xlsx" || ext === "csv") return "sheet";
  if (ext === "docx") return "word";
  if (ext === "pptx") return "slides";
  if (ext === "pdf") return "pdf";
  return "text";
}

export function tooLarge(file: File): boolean {
  return file.size > MAX_FILE_MB * 1024 ** 2;
}

export function overTotal(files: { size: number }[], adding: number): boolean {
  return files.reduce((sum, f) => sum + f.size, 0) + adding > MAX_TOTAL_BYTES;
}

export async function readDocument(file: File): Promise<PendingFile> {
  const url = await new Promise<string>((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(reader.result as string);
    reader.onerror = () => reject(reader.error ?? new Error(file.name));
    reader.readAsDataURL(file);
  });
  return { data: url.slice(url.indexOf(",") + 1), name: file.name, size: file.size };
}
