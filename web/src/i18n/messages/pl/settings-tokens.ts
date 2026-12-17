import type { Translation } from "@/i18n/i18n";
import type { settingsTokensMessages } from "@/i18n/messages/settings-tokens";

export default {
  newTitle: "Nowy token API",
  newDescription: "Za jego pomocą program (skrypt, n8n, zadanie CI) wywołuje API konsoli w Twoim imieniu. Nigdy nie ma uprawnienia administer ani żadnego innego, które steruje ai-os, a token tylko do odczytu nie może niczego zmienić.",
  name: "Nazwa",
  namePlaceholder: "n8n na serwerze",
  validity: "Ważny przez",
  days: "{count} dni",
  readOnly: "Tylko odczyt",
  readOnlyHint: "tylko żądania GET",
  create: "Utwórz token",
  shownOnceTitle: "Twój nowy token",
  shownOnce: "Skopiuj go teraz: jest pokazywany tylko ten jeden raz, a ai-os przechowuje tylko jego skrót.",
  usage: "Wysyłaj go jako nagłówek:",
  copied: "Skopiowano.",
  copyFailed: "Nie udało się skopiować; zaznacz go i skopiuj ręcznie.",
  done: "Gotowe",
  mineTitle: "Twoje tokeny",
  mineDescription: "Twoje tokeny API, osadzone czaty, w których jesteś zalogowany, i webhooki Twoich wyzwalaczy.",
  allTitle: "Wszystkie tokeny",
  allDescription: "Tokeny wszystkich użytkowników i runnerów, bez odwiedzających anonimowe osadzone czaty. Odwołany token jest odrzucany od następnego żądania.",
} satisfies Translation<typeof settingsTokensMessages>;
