import type { Translation } from "@/i18n/i18n";
import type { workflowsDataFieldMessages } from "@/i18n/messages/workflows-data-field";

export default {
  collapse: "Zuklappen",
  expand: "Aufklappen",
  insertTitle: "Einen Wert aus den Eingaben oder einem früheren Schritt einfügen",
  data: "Daten",
  pickHint: "Klicke auf einen Wert, um ihn einzufügen. Die Werte stammen aus Tests und dem letzten Lauf.",
} satisfies Translation<typeof workflowsDataFieldMessages>;
