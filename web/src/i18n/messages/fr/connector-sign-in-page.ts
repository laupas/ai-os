import type { Translation } from "@/i18n/i18n";
import type { connectorSignInPageMessages } from "@/i18n/messages/connector-sign-in-page";

export default {
  title: "Se connecter à {connector}",
  description: "Avec votre propre compte. Ensuite, la conversation continue d'elle-même.",
  connectors: "Connecteurs",
  opening: "Ouverture de la connexion…",
} satisfies Translation<typeof connectorSignInPageMessages>;
