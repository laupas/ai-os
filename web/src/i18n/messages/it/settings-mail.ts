import type { Translation } from "@/i18n/i18n";
import type { settingsMailMessages } from "@/i18n/messages/settings-mail";

export default {
  held: "Mail trattenute",
  heldHint: "Mail che ai-os non ha accettato: da un indirizzo sconosciuto, o che non superano il controllo di autenticità. Non ricevono mai risposta.",
  noHeld: "Nessuna mail trattenuta.",
  release: "Rilascia",
  releaseHint: "Affidala comunque a un agente. Aggiungi prima l'indirizzo del mittente a un utente.",
  released: "Rilasciata. Se il mittente è ancora sconosciuto, resta trattenuta.",
  deleteTitle: "Eliminare questa mail?",
  deleteBody: "Non si potrà recuperare.",
  unknown_sender: "mittente sconosciuto",
  not_authenticated: "non autenticata",
  malformed: "illeggibile",
  no_route: "nessuna regola",
} satisfies Translation<typeof settingsMailMessages>;
