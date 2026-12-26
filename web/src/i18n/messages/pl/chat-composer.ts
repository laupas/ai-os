import type { Translation } from "@/i18n/i18n";
import type { chatComposerMessages } from "@/i18n/messages/chat-composer";

export default {
  placeholder: "Wiadomość do ai-os…",
  tooManyImages: {
    one: "Najwyżej {count} obraz na wiadomość.",
    few: "Najwyżej {count} obrazy na wiadomość.",
    many: "Najwyżej {count} obrazów na wiadomość.",
    other: "Najwyżej {count} obrazu na wiadomość.",
  },
  image: "Obraz",
  microphone: "Mikrofon: {error}",
  removeImage: "Usuń {name}",
  addImages: "Dodaj obrazy",
  addImagesHint: "Dodaj obrazy (albo je wklej lub upuść)",
  addFiles: "Dołącz pliki",
  addFilesHint: "Dołącz obrazy, pliki PDF, pliki Office lub tekstowe, np. kod lub YAML (albo wklej lub upuść je w dowolnym miejscu)",
  dropFiles: "Upuść obrazy, pliki PDF, pliki Office lub tekstowe, aby je dołączyć",
  dropImages: "Upuść obrazy, aby je dołączyć",
  notSupported: "Można dołączyć tylko obrazy, pliki PDF, pliki Word, Excel i PowerPoint (.docx, .xlsx, .pptx) oraz pliki tekstowe (kod, YAML, CSV, …): {names}",
  notAnImage: "Tutaj można dołączyć tylko obrazy: {names}",
  tooManyFiles: {
    one: "Najwyżej {count} plik na wiadomość.",
    few: "Najwyżej {count} pliki na wiadomość.",
    many: "Najwyżej {count} plików na wiadomość.",
    other: "Najwyżej {count} pliku na wiadomość.",
  },
  fileTooLarge: "{name} jest większy niż {size} MB.",
  filesTooLarge: "{name} się nie mieści: pliki jednej wiadomości są razem za duże.",
  listening: "Słucham… dotknij mikrofonu, aby zakończyć",
  stopDictating: "Zakończ dyktowanie",
  dictate: "Dyktuj",
  stopAndInsert: "Zakończ i wstaw tekst do pola",
  stop: "Zatrzymaj",
  send: "Wyślij",
  talk: "Tryb głosowy",
} satisfies Translation<typeof chatComposerMessages>;
