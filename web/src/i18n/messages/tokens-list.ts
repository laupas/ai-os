import { defineMessages } from "@/i18n/i18n";

/** English, the source. The other languages are in ./<language>/tokens-list.ts. */
export const tokensListMessages = defineMessages("tokens-list", {
  heading: "Tokens",
  newToken: "New token",
  none: "No tokens.",
  kindEmbed: "Embedded chat {subject}",
  kindTrigger: "Webhook of trigger {subject}",
  kindMcp: "MCP client {name}",
  kindApi: "API token {name}",
  kindRunner: "Runner {subject}",
  kindJoin: "Join token for runner {subject}",
  readOnly: "read only",
  owner: "of {user}",
  noOwner: "of no user",
  madeBy: "made by {user}",
  kindOther: "Token {name}",
  details: "made {created} · last used {used}",
  never: "never",
  expires: "ends {expires}",
  noEnd: "until revoked",
  end: "Revoke",
  ended: "Token revoked; whatever used it is refused from now on.",
});
