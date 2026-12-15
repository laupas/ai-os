import type { Translation } from "@/i18n/i18n";
import type { commandPaletteMessages } from "@/i18n/messages/command-palette";

export default {
  pages: "Pagine",
  appearance: "Impostazioni personali",
  appearanceWords: "tema colore scuro chiaro lingua raggiungere notifiche canali slack teams",
  account: "Account",
  settings: "Impostazioni",
  agents: "Agenti",
  conversations: "Conversazioni",
  recentConversations: "Conversazioni recenti",
  noMessages: "(nessun messaggio)",
  goTo: "Vai a",
  placeholder: "Vai a una pagina, un agente o una conversazione",
  nothingFound: "Nessun risultato.",
  toMove: "↑ ↓ per spostarti",
  toOpen: "Invio per aprire",
  toClose: "Esc per chiudere",
} satisfies Translation<typeof commandPaletteMessages>;
