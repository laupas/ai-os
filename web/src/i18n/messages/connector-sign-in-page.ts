import { defineMessages } from "@/i18n/i18n";

/** English, the source. The other languages are in ./<language>/connector-sign-in-page.ts. */
export const connectorSignInPageMessages = defineMessages("connector-sign-in-page", {
  title: "Sign in to {connector}",
  description: "With your own account. Afterwards the conversation goes on by itself.",
  connectors: "Connectors",
  opening: "Opening the sign-in…",
});
