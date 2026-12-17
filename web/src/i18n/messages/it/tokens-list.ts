import type { Translation } from "@/i18n/i18n";
import type { tokensListMessages } from "@/i18n/messages/tokens-list";

export default {
  heading: "Token",
  newToken: "Nuovo token",
  none: "Nessun token.",
  kindEmbed: "Chat incorporata {subject}",
  kindTrigger: "Webhook del trigger {subject}",
  kindMcp: "Client MCP {name}",
  kindApi: "Token API {name}",
  kindRunner: "Runner {subject}",
  kindJoin: "Token di adesione del runner {subject}",
  readOnly: "sola lettura",
  owner: "di {user}",
  noOwner: "di nessun utente",
  madeBy: "creato da {user}",
  kindOther: "Token {name}",
  details: "creato {created} · ultimo uso {used}",
  never: "mai",
  expires: "valido fino al {expires}",
  noEnd: "fino alla revoca",
  end: "Revoca",
  ended: "Token revocato; chi lo usa viene rifiutato da ora in poi.",
} satisfies Translation<typeof tokensListMessages>;
