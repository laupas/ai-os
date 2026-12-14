import type { Translation } from "@/i18n/i18n";
import type { settingsChannelsMessages } from "@/i18n/messages/settings-channels";

export default {
  intro: "Gdzie można rozmawiać z ai-os i dokąd agenci mogą wysyłać wiadomości. Tokeny i numery są zapisywane jako zmienne (tajna zaszyfrowana); wartość ze środowiska (.env) jest używana, gdy żadna nie jest ustawiona tutaj. Zmiany działają po ponownym uruchomieniu. Kto dostaje wiadomość i gdzie, to konto kanału każdego użytkownika, w sekcji {users}.",
  usersLink: "Użytkownicy",
  saved: "Zapisano {title}. Uruchom ponownie ai-os, aby zastosować.",
  chat: "czat",
  sends: "wysyła",
  posts: "publikuje",
  running: "działa",
  onAfterRestart: "włączony po ponownym uruchomieniu",
  offAfterRestart: "wyłączony po ponownym uruchomieniu",
  switchLabel: "{title} włączony",
  tryValues: "Wypróbuj wartości, wpisane lub zapisane, niczego nie wysyłając",
  test: "Testuj",
  works: "Działa: {detail}",
  doesNotWork: "Nie działa: {detail}",
  notSavedYet: ". Jeszcze nie zapisano.",
  howToSetUp: "Jak skonfigurować {title}",
  commonProblems: "Częste problemy",
} satisfies Translation<typeof settingsChannelsMessages>;
