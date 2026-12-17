import type { Translation } from "@/i18n/i18n";
import type { tokensListMessages } from "@/i18n/messages/tokens-list";

export default {
  heading: "Tokeny",
  newToken: "Nowy token",
  none: "Brak tokenów.",
  kindEmbed: "Osadzony czat {subject}",
  kindTrigger: "Webhook wyzwalacza {subject}",
  kindMcp: "Klient MCP {name}",
  kindApi: "Token API {name}",
  kindRunner: "Runner {subject}",
  kindJoin: "Token dołączenia runnera {subject}",
  readOnly: "tylko odczyt",
  owner: "użytkownika {user}",
  noOwner: "bez użytkownika",
  madeBy: "utworzony przez {user}",
  kindOther: "Token {name}",
  details: "utworzony {created} · ostatnio użyty {used}",
  never: "nigdy",
  expires: "ważny do {expires}",
  noEnd: "do odwołania",
  end: "Odwołaj",
  ended: "Token odwołany; to, co go używa, jest od teraz odrzucane.",
} satisfies Translation<typeof tokensListMessages>;
