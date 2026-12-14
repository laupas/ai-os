import type { Translation } from "@/i18n/i18n";
import type { embedAppMessages } from "@/i18n/messages/embed-app";

export default {
  notice: "Stai chattando con un assistente IA. Le risposte sono generate dall'IA e possono essere sbagliate.",
  typeCode: "Accedi nella finestra che si è aperta e digita lì questo codice:",
  openWindow: "Apri la finestra di accesso",
  waiting: "In attesa dell'accesso…",
  signIn: "Accedi",
  conversations: "Conversazioni",
  newConversation: "Nuova conversazione",
  signOut: "Esci",
  ask: "Chiedi a {title}.",
  noConversations: "Ancora nessuna conversazione.",
  conversation: "Conversazione",
  waitingForAdmin: "In attesa che un amministratore consenta un passaggio…",
  working: "Al lavoro",
} satisfies Translation<typeof embedAppMessages>;
