import type { Translation } from "@/i18n/i18n";
import type { connectorSignInPageMessages } from "@/i18n/messages/connector-sign-in-page";

export default {
  title: "Accedi a {connector}",
  description: "Con il tuo account. Dopo, la conversazione prosegue da sola.",
  connectors: "Connettori",
  opening: "Apertura dell'accesso…",
} satisfies Translation<typeof connectorSignInPageMessages>;
