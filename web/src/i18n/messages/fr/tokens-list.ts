import type { Translation } from "@/i18n/i18n";
import type { tokensListMessages } from "@/i18n/messages/tokens-list";

export default {
  heading: "Jetons",
  newToken: "Nouveau jeton",
  none: "Aucun jeton.",
  kindEmbed: "Chat intégré {subject}",
  kindTrigger: "Webhook du déclencheur {subject}",
  kindMcp: "Client MCP {name}",
  kindApi: "Jeton API {name}",
  kindRunner: "Runner {subject}",
  kindJoin: "Jeton d'adhésion du runner {subject}",
  readOnly: "lecture seule",
  owner: "de {user}",
  noOwner: "d'aucun utilisateur",
  madeBy: "créé par {user}",
  kindOther: "Jeton {name}",
  details: "créé {created} · dernière utilisation {used}",
  never: "jamais",
  expires: "valable jusqu'au {expires}",
  noEnd: "jusqu'à révocation",
  end: "Révoquer",
  ended: "Jeton révoqué ; ce qui l'utilise est refusé dès maintenant.",
} satisfies Translation<typeof tokensListMessages>;
