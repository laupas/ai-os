import type { Translation } from "@/i18n/i18n";
import type { commandPaletteMessages } from "@/i18n/messages/command-palette";

export default {
  pages: "Pages",
  appearance: "Paramètres personnels",
  appearanceWords: "thème couleur sombre clair langue joindre notifications canaux slack teams",
  account: "Compte",
  settings: "Paramètres",
  agents: "Agents",
  conversations: "Conversations",
  recentConversations: "Conversations récentes",
  noMessages: "(aucun message)",
  goTo: "Aller à",
  placeholder: "Aller à une page, un agent ou une conversation",
  nothingFound: "Rien trouvé.",
  toMove: "↑ ↓ pour se déplacer",
  toOpen: "Entrée pour ouvrir",
  toClose: "Échap pour fermer",
} satisfies Translation<typeof commandPaletteMessages>;
