import type { Translation } from "@/i18n/i18n";
import type { commandPaletteMessages } from "@/i18n/messages/command-palette";

export default {
  pages: "Seiten",
  appearance: "Persönliche Einstellungen",
  appearanceWords: "Thema Farbe dunkel hell Sprache erreichen Benachrichtigungen Kanäle Slack Teams",
  account: "Konto",
  settings: "Einstellungen",
  agents: "Agenten",
  conversations: "Unterhaltungen",
  recentConversations: "Letzte Unterhaltungen",
  noMessages: "(keine Nachrichten)",
  goTo: "Gehe zu",
  placeholder: "Gehe zu einer Seite, einem Agenten oder einer Unterhaltung",
  nothingFound: "Nichts gefunden.",
  toMove: "↑ ↓ zum Bewegen",
  toOpen: "Enter zum Öffnen",
  toClose: "Esc zum Schliessen",
} satisfies Translation<typeof commandPaletteMessages>;
