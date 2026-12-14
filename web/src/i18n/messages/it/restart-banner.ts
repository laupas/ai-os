import type { Translation } from "@/i18n/i18n";
import type { restartBannerMessages } from "@/i18n/messages/restart-banner";

export default {
  confirmTitle: "Riavviare ai-os?",
  confirmBody: "I turni in corso vengono fermati. La pagina si ricarica quando ai-os torna attivo.",
  confirmAction: "Riavvia",
  changed: "{file} è cambiato dall'avvio di ai-os in una parte che vale solo dopo un riavvio: canali, web, proprietario o accesso alle raccolte.",
  restartNow: "Riavvia ora",
} satisfies Translation<typeof restartBannerMessages>;
