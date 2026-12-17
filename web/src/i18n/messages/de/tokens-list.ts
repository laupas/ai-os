import type { Translation } from "@/i18n/i18n";
import type { tokensListMessages } from "@/i18n/messages/tokens-list";

export default {
  heading: "Tokens",
  newToken: "Neuer Token",
  none: "Keine Tokens.",
  kindEmbed: "Eingebetteter Chat {subject}",
  kindTrigger: "Webhook des Triggers {subject}",
  kindMcp: "MCP-Client {name}",
  kindApi: "API-Token {name}",
  kindRunner: "Runner {subject}",
  kindJoin: "Join-Token für Runner {subject}",
  readOnly: "nur lesen",
  owner: "von {user}",
  noOwner: "keinem Benutzer zugeordnet",
  madeBy: "erstellt von {user}",
  kindOther: "Token {name}",
  details: "erstellt {created} · zuletzt benutzt {used}",
  never: "nie",
  expires: "gültig bis {expires}",
  noEnd: "bis zum Widerruf",
  end: "Widerrufen",
  ended: "Token widerrufen; was ihn benutzt, wird ab jetzt abgewiesen.",
} satisfies Translation<typeof tokensListMessages>;
