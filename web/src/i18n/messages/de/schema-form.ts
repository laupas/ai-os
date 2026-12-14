import type { Translation } from "@/i18n/i18n";
import type { schemaFormMessages } from "@/i18n/messages/schema-form";

export default {
  noChoices: "Keine Auswahl verfügbar: {error}",
  lockedTitle: "Nur hier änderbar, von einem Administrator; Agenten nicht",
  locked: "für Agenten gesperrt",
  backToDefault: "Zurück zum Standard",
  reset: "{name} zurücksetzen",
  default: "Standard",
  defaultWith: "Standard ({value})",
  notSet: "nicht gesetzt",
  configure: "Einrichten",
  editOnJson: "Diesen Wert im JSON-Tab bearbeiten.",
  onePerLine: "eine pro Zeile",
  defaultMap: "Standard: {entries}",
  key: "Schlüssel",
  value: "Wert",
  change: "Ändern",
} satisfies Translation<typeof schemaFormMessages>;
