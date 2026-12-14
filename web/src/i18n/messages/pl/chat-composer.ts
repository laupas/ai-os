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
  listening: "Słucham… dotknij mikrofonu, aby zakończyć",
  stopDictating: "Zakończ dyktowanie",
  dictate: "Dyktuj",
  stopAndInsert: "Zakończ i wstaw tekst do pola",
  stop: "Zatrzymaj",
  send: "Wyślij",
} satisfies Translation<typeof chatComposerMessages>;
