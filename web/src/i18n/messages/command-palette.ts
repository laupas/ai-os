import { defineMessages } from "@/i18n/i18n";

/** English, the source. The other languages are in ./<language>/command-palette.ts. */
export const commandPaletteMessages = defineMessages("command-palette", {
  pages: "Pages",
  appearance: "Appearance and language",
  appearanceWords: "theme colour color dark light language",
  account: "Account",
  settings: "Settings",
  agents: "Agents",
  conversations: "Conversations",
  recentConversations: "Recent conversations",
  noMessages: "(no messages)",
  goTo: "Go to",
  placeholder: "Go to a page, agent or conversation",
  nothingFound: "Nothing found.",
  toMove: "↑ ↓ to move",
  toOpen: "Enter to open",
  toClose: "Esc to close",
});
