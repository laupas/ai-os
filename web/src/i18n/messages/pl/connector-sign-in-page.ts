import type { Translation } from "@/i18n/i18n";
import type { connectorSignInPageMessages } from "@/i18n/messages/connector-sign-in-page";

export default {
  title: "Zaloguj się do {connector}",
  description: "Swoim własnym kontem. Potem rozmowa toczy się dalej sama.",
  connectors: "Konektory",
  opening: "Otwieranie logowania…",
} satisfies Translation<typeof connectorSignInPageMessages>;
