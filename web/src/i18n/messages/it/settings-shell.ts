import type { Translation } from "@/i18n/i18n";
import type { settingsShellMessages } from "@/i18n/messages/settings-shell";

export default {
  title: "Shell",
  description: "Un terminale nel container di ai-os, per gli amministratori. Ogni sessione è nel registro di audit; una sessione senza tasti premuti per 30 minuti (shell.idle_minutes) viene chiusa.",
  warning: "La shell gira con lo stesso utente di ai-os: può leggere la cartella dei dati e ogni segreto di ai-os. Attivala solo finché serve.",
  switchedOn: "Shell attivata.",
  switchedOff: "Shell disattivata. Le sessioni aperte restano finché terminano.",
  terminal: "Terminale",
  connect: "Connetti",
  disconnect: "Disconnetti",
  status_idle: "Non connesso.",
  status_connecting: "Connessione…",
  status_open: "Connesso.",
  status_closed: "Sessione terminata.",
  ended: "Sessione terminata.",
  failed: "Connessione non riuscita.",
} satisfies Translation<typeof settingsShellMessages>;
