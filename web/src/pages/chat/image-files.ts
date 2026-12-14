// Images for a chat message: scaled in the browser before they are sent, so a
// phone photo of several megabytes goes up as a few hundred kilobytes. The server
// checks and scales them again; this only saves the upload.

import { tr } from "@/i18n/i18n";
import { chatImageFilesMessages } from "@/i18n/messages/chat-image-files";

/** Claude's useful maximum; larger images are scaled down by the model anyway. */
const MAX_SIDE = 1568;
export const MAX_IMAGES = 10;

export interface PendingImage {
  /** Base64, without a data: prefix. */
  data: string;
  /** An object URL for the thumbnail; revoke it when the image is dropped. */
  preview: string;
  name: string;
}

export function isImage(file: File): boolean {
  return file.type.startsWith("image/");
}

export async function prepareImage(file: File): Promise<PendingImage> {
  const bitmap = await createImageBitmap(file);
  const scale = Math.min(1, MAX_SIDE / Math.max(bitmap.width, bitmap.height));
  const width = Math.max(1, Math.round(bitmap.width * scale));
  const height = Math.max(1, Math.round(bitmap.height * scale));
  const canvas = document.createElement("canvas");
  canvas.width = width;
  canvas.height = height;
  const context = canvas.getContext("2d");
  if (!context) throw new Error(tr(chatImageFilesMessages)("cannotPrepare"));
  context.drawImage(bitmap, 0, 0, width, height);
  bitmap.close();
  // A PNG (a screenshot) keeps sharp text and transparency; anything else is a photo.
  const type = file.type === "image/png" ? "image/png" : "image/jpeg";
  const blob = await new Promise<Blob>((resolve, reject) =>
    canvas.toBlob((b) => (b ? resolve(b) : reject(new Error(tr(chatImageFilesMessages)("cannotRead")))), type, 0.9),
  );
  return { data: await base64(blob), preview: URL.createObjectURL(blob), name: file.name || tr(chatImageFilesMessages)("defaultName") };
}

async function base64(blob: Blob): Promise<string> {
  const url = await new Promise<string>((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(reader.result as string);
    reader.onerror = () => reject(reader.error ?? new Error(tr(chatImageFilesMessages)("cannotRead")));
    reader.readAsDataURL(blob);
  });
  return url.slice(url.indexOf(",") + 1);
}
