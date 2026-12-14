import type { Translation } from "@/i18n/i18n";
import type { restartBannerMessages } from "@/i18n/messages/restart-banner";

export default {
  confirmTitle: "Redémarrer ai-os ?",
  confirmBody: "Les tours en cours sont arrêtés. La page se recharge à son retour.",
  confirmAction: "Redémarrer",
  changed: "{file} a changé depuis le démarrage d'ai-os dans une partie qui ne s'applique qu'après un redémarrage : canaux, web, propriétaire ou accès aux collections.",
  restartNow: "Redémarrer maintenant",
} satisfies Translation<typeof restartBannerMessages>;
