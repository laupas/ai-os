import type { Translation } from "@/i18n/i18n";
import type { workflowsWorkflowCanvasMessages } from "@/i18n/messages/workflows-workflow-canvas";

export default {
  notConnected: "non connectée",
  then: "alors",
  else: "sinon",
  after: "après",
  each: "chaque",
  start: "Début",
  frame: "chaque {item} de {step}",
  cut: "Couper cette connexion",
  paletteTitle: "Glissez sur le canevas, ou cliquez pour l'ajouter à côté du flux",
} satisfies Translation<typeof workflowsWorkflowCanvasMessages>;
