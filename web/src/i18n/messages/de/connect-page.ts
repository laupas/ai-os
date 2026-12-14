import type { Translation } from "@/i18n/i18n";
import type { connectPageMessages } from "@/i18n/messages/connect-page";

export default {
  title: "Eingebetteten Chat anmelden",
  warning: "Fahre nur fort, wenn du gerade selbst in diesem Chat auf «Anmelden» geklickt hast.",
  chat: "Chat",
  shownOn: "Angezeigt auf",
  codeLabel: "Der Code, den der Chat anzeigt",
  code: "Code",
  signIn: "Anmelden",
  done: "Angemeldet. Dieses Fenster schliesst sich; geh zurück zum Chat.",
} satisfies Translation<typeof connectPageMessages>;
