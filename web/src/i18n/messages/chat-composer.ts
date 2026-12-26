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
  addFiles: "Attach files",
  addFilesHint: "Attach images, PDFs, Office or text files such as code or YAML (or paste or drop them anywhere)",
  dropFiles: "Drop images, PDFs, Office or text files to attach them",
  dropImages: "Drop images to attach them",
  notSupported: "Only images, PDFs, Word, Excel and PowerPoint files (.docx, .xlsx, .pptx) and text files (code, YAML, CSV, …) can be attached: {names}",
  notAnImage: "Only images can be attached here: {names}",
  tooManyFiles: {
    one: "At most {count} file per message.",
    other: "At most {count} files per message.",
  },
  fileTooLarge: "{name} is larger than {size} MB.",
  filesTooLarge: "{name} does not fit: the files of one message are too large together.",
  listening: "Listening… tap the microphone to finish",
  stopDictating: "Stop dictating",
  dictate: "Dictate",
  stopAndInsert: "Stop and put the text in the box",
  stop: "Stop",
  send: "Send",
  talk: "Voice mode",
});
