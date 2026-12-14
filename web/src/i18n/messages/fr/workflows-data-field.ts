import type { Translation } from "@/i18n/i18n";
import type { workflowsDataFieldMessages } from "@/i18n/messages/workflows-data-field";

export default {
  collapse: "Replier",
  expand: "Déplier",
  insertTitle: "Insérer une valeur des entrées ou d'une étape précédente",
  data: "données",
  pickHint: "Cliquez sur une valeur pour l'insérer. Les valeurs viennent des tests et de la dernière exécution.",
} satisfies Translation<typeof workflowsDataFieldMessages>;
