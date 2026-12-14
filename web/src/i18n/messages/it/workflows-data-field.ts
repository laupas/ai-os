import type { Translation } from "@/i18n/i18n";
import type { workflowsDataFieldMessages } from "@/i18n/messages/workflows-data-field";

export default {
  collapse: "Comprimi",
  expand: "Espandi",
  insertTitle: "Inserisci un valore dagli input o da un passo precedente",
  data: "dati",
  pickHint: "Clicca su un valore per inserirlo. I valori vengono dai test e dall'ultima esecuzione.",
} satisfies Translation<typeof workflowsDataFieldMessages>;
