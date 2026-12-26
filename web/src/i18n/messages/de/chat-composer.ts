import type { Translation } from "@/i18n/i18n";
import type { chatComposerMessages } from "@/i18n/messages/chat-composer";

export default {
  placeholder: "Nachricht an ai-os…",
  tooManyImages: {
    one: "Höchstens {count} Bild pro Nachricht.",
    other: "Höchstens {count} Bilder pro Nachricht.",
  },
  image: "Bild",
  microphone: "Mikrofon: {error}",
  removeImage: "{name} entfernen",
  addImages: "Bilder hinzufügen",
  addImagesHint: "Bilder hinzufügen (oder einfügen oder hineinziehen)",
  addFiles: "Dateien anhängen",
  addFilesHint: "Bilder, PDFs, Office- oder Textdateien wie Code oder YAML anhängen (oder irgendwo einfügen oder ablegen)",
  dropFiles: "Bilder, PDFs, Office- oder Textdateien hier ablegen, um sie anzuhängen",
  dropImages: "Bilder hier ablegen, um sie anzuhängen",
  notSupported: "Nur Bilder, PDFs, Word-, Excel- und PowerPoint-Dateien (.docx, .xlsx, .pptx) und Textdateien (Code, YAML, CSV, …) können angehängt werden: {names}",
  notAnImage: "Hier können nur Bilder angehängt werden: {names}",
  tooManyFiles: {
    one: "Höchstens {count} Datei pro Nachricht.",
    other: "Höchstens {count} Dateien pro Nachricht.",
  },
  fileTooLarge: "{name} ist grösser als {size} MB.",
  filesTooLarge: "{name} passt nicht mehr: Die Dateien einer Nachricht sind zusammen zu gross.",
  listening: "Hört zu… tippe aufs Mikrofon, um zu beenden",
  stopDictating: "Diktat beenden",
  dictate: "Diktieren",
  stopAndInsert: "Beenden und den Text ins Feld setzen",
  stop: "Stopp",
  send: "Senden",
  talk: "Sprachmodus",
} satisfies Translation<typeof chatComposerMessages>;
