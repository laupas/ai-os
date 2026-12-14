import type { Translation } from "@/i18n/i18n";
import type { approvalPreviewMessages } from "@/i18n/messages/approval-preview";

export default {
  showAll: "Tout afficher",
  showLess: "Afficher moins",
  fullScreen: "Plein écran",
  source: "Source",
  rendered: "Aperçu",
  htmlOffline: "Affiché hors ligne : aucun script ne s'exécute et rien n'est chargé d'ailleurs.",
  image: "Image à approuver",
  noImage: "Cette image ne peut pas être affichée.",
  noFile: "Cette image ou ce document ne peut pas être affiché ici.",
} satisfies Translation<typeof approvalPreviewMessages>;
