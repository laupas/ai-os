import type { Translation } from "@/i18n/i18n";
import type { workflowsWorkflowCanvasMessages } from "@/i18n/messages/workflows-workflow-canvas";

export default {
  notConnected: "non collegato",
  then: "allora",
  else: "altrimenti",
  after: "dopo",
  each: "ogni",
  start: "Inizio",
  frame: "ogni {item} di {step}",
  cut: "Taglia questo collegamento",
  paletteTitle: "Trascina sull'area di lavoro, o clicca per aggiungerlo accanto al flusso",
} satisfies Translation<typeof workflowsWorkflowCanvasMessages>;
