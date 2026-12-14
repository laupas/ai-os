import { defineMessages } from "@/i18n/i18n";

/** English, the source. The other languages are in ./<language>/chat-composer.ts. */
export const chatComposerMessages = defineMessages("chat-composer", {
  placeholder: "Message ai-os…",
  tooManyImages: {
    one: "At most {count} image per message.",
    other: "At most {count} images per message.",
  },
  image: "Image",
  microphone: "Microphone: {error}",
  removeImage: "Remove {name}",
  addImages: "Add images",
  addImagesHint: "Add images (or paste or drop them)",
  listening: "Listening… tap the microphone to finish",
  stopDictating: "Stop dictating",
  dictate: "Dictate",
  stopAndInsert: "Stop and put the text in the box",
  stop: "Stop",
  send: "Send",
});
