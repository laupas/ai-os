import type { Translation } from "@/i18n/i18n";
import type { iconsCardMessages } from "@/i18n/messages/icons-card";

export default {
  title: "Icone",
  description: "Le emoji davanti ai messaggi che ai-os scrive da sé, su Slack e Teams. Vale subito.",
  hint: "Uno shortcode di Slack senza i due punti, ad esempio sparkles o robot_face; vuoto mantiene il predefinito, spento toglie l'icona. A destra c'è ciò che mostra Teams; un ? rosso è un nome che Teams non sa mostrare (un emoji proprio del workspace Slack: associalo in channels.teams.emoji in aios.yaml).",
  saved: "Icone salvate e committate. Valgono subito.",
  unknown: "Non è un emoji standard: Teams mostra lo shortcode come testo",
  show: "Mostra l'icona per {label}",
  shortcode: "Shortcode per {label}",
  started: "ai-os è partito",
  trigger: "Esecuzione di un trigger",
  webhook: "Esecuzione di un trigger tramite webhook",
  workflow: "Esecuzione di un workflow",
  backgroundAgent: "Agente avviato da un altro agente",
  updateAvailable: "Nuova versione di ai-os disponibile",
  storeUpdated: "Store: aggiornato automaticamente",
  storeFailed: "Store: aggiornamento non riuscito",
  storeAvailable: "Store: versioni più recenti",
  approval: "Domanda o approvazione",
  working: "In corso",
  done: "Fatto",
  voice: "Trascrizione di un messaggio vocale",
} satisfies Translation<typeof iconsCardMessages>;
