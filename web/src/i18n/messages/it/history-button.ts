import type { Translation } from "@/i18n/i18n";
import type { historyButtonMessages } from "@/i18n/messages/history-button";

export default {
  title: "Cronologia di {label}",
  description: "Ogni salvataggio è un commit; ripristinare ne crea uno nuovo.",
  noHistory: "Ancora nessuna cronologia.",
  restoreTitle: "Ripristinare questa versione?",
  restoreBody: "Diventa la versione attuale, come al {when}. Non si perde nulla: la versione che sostituisce resta nella cronologia.",
  restored: "Ripristinato. Vale dal prossimo turno.",
  restoreVersion: "Ripristina questa versione",
  noChange: "Nessuna modifica in questo file.",
} satisfies Translation<typeof historyButtonMessages>;
