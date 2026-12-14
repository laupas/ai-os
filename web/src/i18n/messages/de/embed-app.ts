import type { Translation } from "@/i18n/i18n";
import type { embedAppMessages } from "@/i18n/messages/embed-app";

export default {
  notice: "Du chattest mit einem KI-Assistenten. Antworten werden von KI erzeugt und können falsch sein.",
  typeCode: "Melde dich im Fenster an, das sich geöffnet hat, und gib dort diesen Code ein:",
  openWindow: "Anmeldefenster öffnen",
  waiting: "Warte auf die Anmeldung…",
  signIn: "Anmelden",
  conversations: "Unterhaltungen",
  newConversation: "Neue Unterhaltung",
  signOut: "Abmelden",
  ask: "Frag {title}.",
  noConversations: "Noch keine Unterhaltungen.",
  conversation: "Unterhaltung",
  waitingForAdmin: "Warte darauf, dass ein Administrator einen Schritt erlaubt…",
  working: "Arbeitet",
} satisfies Translation<typeof embedAppMessages>;
