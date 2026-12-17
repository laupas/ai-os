import type { Translation } from "@/i18n/i18n";
import type { mcpToolPickerMessages } from "@/i18n/messages/mcp-tool-picker";

export default {
  title: "MCP-Tools",
  inactive: "Diese Gruppe gibt das Recht mcp nicht, darum bietet sie diese Tools niemandem an. Hake oben mcp an, damit sie zählen.",
  hint: "Connector-Tools, die Mitglieder mit dem Recht mcp direkt aus einem MCP-Client aufrufen dürfen, ohne Agent-Turn. Ein Mitglied bekommt die aller seiner Gruppen, nur wenn der Connector eingeschaltet und ihm verfügbar ist; die Berechtigungen gelten weiter, und ein Tool auf ask wartet auf seine Bestätigung.",
  all: "Alle Tools",
  noTools: "Noch keine Tools bekannt: Starte den Connector einmal (Seite Connectors), damit sie erscheinen.",
  off: "ausgeschaltet",
  none: "Keine Connectors.",
} satisfies Translation<typeof mcpToolPickerMessages>;
