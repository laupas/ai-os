import type { Translation } from "@/i18n/i18n";
import type { sessionsListMessages } from "@/i18n/messages/sessions-list";

export default {
  aBrowser: "Un browser",
  browserOn: "{browser} su {os}",
  signedOutCount: {
    one: "{count} browser disconnesso.",
    other: "{count} browser disconnessi.",
  },
  proxy: "L'accesso è gestito dal proxy di login davanti ad ai-os; chiudi le sessioni lì.",
  nowhere: "Nessun accesso attivo.",
  thisBrowser: "questo browser",
  details: "ultima attività {seen} · accesso {created} ({mode})",
  signOut: "Esci",
  everywhere: "Esci ovunque",
  allOthers: "Disconnetti tutti gli altri browser",
} satisfies Translation<typeof sessionsListMessages>;
