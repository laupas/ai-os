import type { Translation } from "@/i18n/i18n";
import type { connectorSignInPageMessages } from "@/i18n/messages/connector-sign-in-page";

export default {
  title: "Bei {connector} anmelden",
  description: "Mit deinem eigenen Konto. Danach geht die Unterhaltung von selbst weiter.",
  connectors: "Connectors",
  opening: "Anmeldung wird geöffnet…",
} satisfies Translation<typeof connectorSignInPageMessages>;
