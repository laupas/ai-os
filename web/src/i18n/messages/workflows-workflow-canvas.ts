import { defineMessages } from "@/i18n/i18n";

/** English, the source. The other languages are in ./<language>/workflows-workflow-canvas.ts. */
export const workflowsWorkflowCanvasMessages = defineMessages("workflows-workflow-canvas", {
  notConnected: "not connected",
  then: "then",
  else: "else",
  after: "after",
  each: "each",
  start: "Start",
  frame: "each {item} of {step}",
  cut: "Cut this connection",
  paletteTitle: "Drag onto the canvas, or click to add it beside the flow",
});
