import type { Translation } from "@/i18n/i18n";
import type { settingsShellMessages } from "@/i18n/messages/settings-shell";

export default {
  title: "Shell",
  description: "Ein Terminal in den Container von ai-os, für Administratoren. Jede Sitzung steht im Audit-Trail; eine ohne Tastendruck während 30 Minuten (shell.idle_minutes) wird geschlossen.",
  warning: "Die Shell läuft als derselbe Benutzer wie ai-os: Sie kann das Datenverzeichnis und jedes Geheimnis von ai-os lesen. Schalte sie nur ein, solange du sie brauchst.",
  switchedOn: "Shell eingeschaltet.",
  switchedOff: "Shell ausgeschaltet. Offene Sitzungen bleiben, bis sie enden.",
  terminal: "Terminal",
  connect: "Verbinden",
  disconnect: "Trennen",
  status_idle: "Nicht verbunden.",
  status_connecting: "Verbinde…",
  status_open: "Verbunden.",
  status_closed: "Sitzung beendet.",
  ended: "Sitzung beendet.",
  failed: "Verbindung nicht möglich.",
} satisfies Translation<typeof settingsShellMessages>;
