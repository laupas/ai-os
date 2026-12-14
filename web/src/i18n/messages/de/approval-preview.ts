import type { Translation } from "@/i18n/i18n";
import type { approvalPreviewMessages } from "@/i18n/messages/approval-preview";

export default {
  showAll: "Alles zeigen",
  showLess: "Weniger zeigen",
  fullScreen: "Vollbild",
  source: "Quelltext",
  rendered: "Vorschau",
  htmlOffline: "Offline angezeigt: Es laufen keine Skripte, und nichts wird von anderswo geladen.",
  image: "Zu genehmigendes Bild",
  noImage: "Dieses Bild kann nicht angezeigt werden.",
  noFile: "Dieses Bild oder Dokument kann hier nicht angezeigt werden.",
} satisfies Translation<typeof approvalPreviewMessages>;
