import { defineMessages } from "@/i18n/i18n";

/** English, the source. The other languages are in ./<language>/approval-preview.ts. */
export const approvalPreviewMessages = defineMessages("approval-preview", {
  showAll: "Show all",
  showLess: "Show less",
  fullScreen: "Full screen",
  source: "Source",
  rendered: "Preview",
  htmlOffline: "Shown offline: no scripts run and nothing is loaded from elsewhere.",
  image: "Image to approve",
  noImage: "This image cannot be shown.",
  noFile: "This picture or document cannot be shown here.",
});
