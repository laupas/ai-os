import type { Translation } from "@/i18n/i18n";
import type { connectPageMessages } from "@/i18n/messages/connect-page";

export default {
  title: "Accedi a una chat incorporata",
  warning: "Continua solo se hai appena cliccato tu stesso su «Accedi» in questa chat.",
  chat: "Chat",
  shownOn: "Mostrata su",
  codeLabel: "Il codice che mostra la chat",
  code: "Codice",
  signIn: "Accedi",
  done: "Accesso effettuato. Questa finestra si chiude; torna alla chat.",
} satisfies Translation<typeof connectPageMessages>;
