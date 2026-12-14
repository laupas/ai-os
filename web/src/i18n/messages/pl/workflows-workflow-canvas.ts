import type { Translation } from "@/i18n/i18n";
import type { workflowsWorkflowCanvasMessages } from "@/i18n/messages/workflows-workflow-canvas";

export default {
  notConnected: "niepołączony",
  then: "wtedy",
  else: "inaczej",
  after: "potem",
  each: "każdy",
  start: "Start",
  frame: "każdy {item} z {step}",
  cut: "Przetnij to połączenie",
  paletteTitle: "Przeciągnij na obszar roboczy lub kliknij, aby dodać obok przepływu",
} satisfies Translation<typeof workflowsWorkflowCanvasMessages>;
