import { defineMessages } from "@/i18n/i18n";

/** English, the source. The other languages are in ./<language>/settings-shell.ts. */
export const settingsShellMessages = defineMessages("settings-shell", {
  title: "Shell",
  description: "A terminal into ai-os's own container, for administrators. Every session is in the audit trail; one without a keystroke for 30 minutes (shell.idle_minutes) is closed.",
  warning: "The shell runs as the same user as ai-os: it can read the data directory and every secret ai-os holds. Switch it on only while you need it.",
  switchedOn: "Shell switched on.",
  switchedOff: "Shell switched off. Open sessions stay until they end.",
  terminal: "Terminal",
  connect: "Connect",
  disconnect: "Disconnect",
  status_idle: "Not connected.",
  status_connecting: "Connecting…",
  status_open: "Connected.",
  status_closed: "Session ended.",
  ended: "Session ended.",
  failed: "Could not connect.",
});
