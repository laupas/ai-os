import { defineMessages } from "@/i18n/i18n";

/** English, the source. The other languages are in ./<language>/restart-banner.ts. */
export const restartBannerMessages = defineMessages("restart-banner", {
  confirmTitle: "Restart ai-os?",
  confirmBody: "Running turns are stopped. The page reloads when it is back.",
  confirmAction: "Restart",
  changed: "{file} changed since ai-os started in a part that applies only after a restart: channels, web, owner or collection access.",
  restartNow: "Restart now",
});
