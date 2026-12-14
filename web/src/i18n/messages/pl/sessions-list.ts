import type { Translation } from "@/i18n/i18n";
import type { sessionsListMessages } from "@/i18n/messages/sessions-list";

export default {
  aBrowser: "Przeglądarka",
  browserOn: "{browser} w systemie {os}",
  signedOutCount: {
    one: "Wylogowano {count} przeglądarkę.",
    few: "Wylogowano {count} przeglądarki.",
    many: "Wylogowano {count} przeglądarek.",
    other: "Wylogowano {count} przeglądarki.",
  },
  proxy: "Logowaniem zajmuje się proxy logowania przed ai-os; tam kończ sesje.",
  nowhere: "Nigdzie nie jesteś zalogowany.",
  thisBrowser: "ta przeglądarka",
  details: "ostatnio aktywna {seen} · zalogowano {created} ({mode})",
  signOut: "Wyloguj",
  everywhere: "Wyloguj wszędzie",
  allOthers: "Wyloguj wszystkie inne przeglądarki",
} satisfies Translation<typeof sessionsListMessages>;
