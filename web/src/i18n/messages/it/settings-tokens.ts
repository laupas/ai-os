import type { Translation } from "@/i18n/i18n";
import type { settingsTokensMessages } from "@/i18n/messages/settings-tokens";

export default {
  newTitle: "Nuovo token API",
  newDescription: "Con questo token un programma (uno script, n8n, un job CI) chiama l'API della console a tuo nome. Non ha mai administer né altri diritti che controllano ai-os, e un token di sola lettura non può cambiare nulla.",
  name: "Nome",
  namePlaceholder: "n8n sul server",
  validity: "Valido per",
  days: "{count} giorni",
  readOnly: "Sola lettura",
  readOnlyHint: "solo richieste GET",
  create: "Crea token",
  shownOnceTitle: "Il tuo nuovo token",
  shownOnce: "Copialo ora: viene mostrato solo questa volta e ai-os ne conserva solo l'hash.",
  usage: "Invialo come header:",
  copied: "Copiato.",
  copyFailed: "Impossibile copiare; selezionalo e copialo a mano.",
  done: "Fatto",
  mineTitle: "I tuoi token",
  mineDescription: "I tuoi token API, le chat incorporate in cui hai effettuato l'accesso e i webhook dei tuoi trigger.",
  allTitle: "Tutti i token",
  allDescription: "I token di tutti gli utenti e dei runner, senza i visitatori delle chat incorporate anonime. Un token revocato viene rifiutato dalla richiesta successiva.",
} satisfies Translation<typeof settingsTokensMessages>;
