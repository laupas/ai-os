import type { Translation } from "@/i18n/i18n";
import type { commandPaletteMessages } from "@/i18n/messages/command-palette";

export default {
  pages: "Strony",
  appearance: "Ustawienia osobiste",
  appearanceWords: "motyw kolor ciemny jasny język powiadomienia kanały slack teams",
  account: "Konto",
  settings: "Ustawienia",
  agents: "Agenci",
  conversations: "Rozmowy",
  recentConversations: "Ostatnie rozmowy",
  noMessages: "(brak wiadomości)",
  goTo: "Przejdź do",
  placeholder: "Przejdź do strony, agenta lub rozmowy",
  nothingFound: "Nic nie znaleziono.",
  toMove: "↑ ↓, aby przejść",
  toOpen: "Enter, aby otworzyć",
  toClose: "Esc, aby zamknąć",
} satisfies Translation<typeof commandPaletteMessages>;
