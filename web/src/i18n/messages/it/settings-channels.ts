import type { Translation } from "@/i18n/i18n";
import type { settingsChannelsMessages } from "@/i18n/messages/settings-channels";

export default {
  intro: "Dove si può parlare con ai-os e dove gli agenti possono inviare messaggi. Token e numeri vengono salvati come variabili (una segreta cifrata); un valore nell'ambiente (.env) viene usato quando qui non ne è impostato nessuno. Le modifiche si applicano dopo un riavvio. Chi riceve un messaggio e dove è l'account di canale di ogni utente, in {users}.",
  usersLink: "Utenti",
  saved: "{title} salvato. Riavvia ai-os per applicarlo.",
  chat: "chat",
  sends: "invia",
  posts: "pubblica",
  running: "attivo",
  onAfterRestart: "attivo dopo un riavvio",
  offAfterRestart: "spento dopo un riavvio",
  switchLabel: "{title} attivo",
  tryValues: "Prova i valori, digitati o salvati, senza inviare nulla",
  test: "Prova",
  works: "Funziona: {detail}",
  doesNotWork: "Non funziona: {detail}",
  notSavedYet: ". Non ancora salvato.",
  howToSetUp: "Come configurare {title}",
  commonProblems: "Problemi comuni",
} satisfies Translation<typeof settingsChannelsMessages>;
