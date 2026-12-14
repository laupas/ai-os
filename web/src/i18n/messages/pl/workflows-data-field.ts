import type { Translation } from "@/i18n/i18n";
import type { workflowsDataFieldMessages } from "@/i18n/messages/workflows-data-field";

export default {
  collapse: "Zwiń",
  expand: "Rozwiń",
  insertTitle: "Wstaw wartość z danych wejściowych lub wcześniejszego kroku",
  data: "dane",
  pickHint: "Kliknij wartość, aby ją wstawić. Wartości pochodzą z testów i ostatniego uruchomienia.",
} satisfies Translation<typeof workflowsDataFieldMessages>;
