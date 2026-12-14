import type { Translation } from "@/i18n/i18n";
import type { sessionsListMessages } from "@/i18n/messages/sessions-list";

export default {
  aBrowser: "Ein Browser",
  browserOn: "{browser} auf {os}",
  signedOutCount: {
    one: "{count} Browser abgemeldet.",
    other: "{count} Browser abgemeldet.",
  },
  proxy: "Die Anmeldung erledigt der Login-Proxy vor ai-os; beende Sitzungen dort.",
  nowhere: "Nirgends angemeldet.",
  thisBrowser: "dieser Browser",
  details: "zuletzt aktiv {seen} · angemeldet {created} ({mode})",
  signOut: "Abmelden",
  everywhere: "Überall abmelden",
  allOthers: "Alle anderen Browser abmelden",
} satisfies Translation<typeof sessionsListMessages>;
