import type { Translation } from "@/i18n/i18n";
import type { workflowsWorkflowCanvasMessages } from "@/i18n/messages/workflows-workflow-canvas";

export default {
  notConnected: "nicht verbunden",
  then: "dann",
  else: "sonst",
  after: "danach",
  each: "jedes",
  start: "Start",
  frame: "jedes {item} von {step}",
  cut: "Diese Verbindung trennen",
  paletteTitle: "Auf die Arbeitsfläche ziehen oder klicken, um ihn neben dem Ablauf hinzuzufügen",
} satisfies Translation<typeof workflowsWorkflowCanvasMessages>;
