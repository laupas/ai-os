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
  listening: "Hört zu… tippe aufs Mikrofon, um zu beenden",
  stopDictating: "Diktat beenden",
  dictate: "Diktieren",
  stopAndInsert: "Beenden und den Text ins Feld setzen",
  stop: "Stopp",
  send: "Senden",
} satisfies Translation<typeof chatComposerMessages>;
