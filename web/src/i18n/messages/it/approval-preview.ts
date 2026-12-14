import type { Translation } from "@/i18n/i18n";
import type { approvalPreviewMessages } from "@/i18n/messages/approval-preview";

export default {
  showAll: "Mostra tutto",
  showLess: "Mostra meno",
  fullScreen: "Schermo intero",
  source: "Sorgente",
  rendered: "Anteprima",
  htmlOffline: "Mostrato offline: nessuno script viene eseguito e nulla viene caricato da altrove.",
  image: "Immagine da approvare",
  noImage: "Questa immagine non può essere mostrata.",
  noFile: "Questa immagine o questo documento non può essere mostrato qui.",
} satisfies Translation<typeof approvalPreviewMessages>;
