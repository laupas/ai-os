import type { Translation } from "@/i18n/i18n";
import type { schemaFormMessages } from "@/i18n/messages/schema-form";

export default {
  noChoices: "Brak opcji do wyboru: {error}",
  lockedTitle: "Zmieniane tylko tutaj, przez administratora; agenci nie mogą",
  locked: "zablokowane dla agentów",
  backToDefault: "Przywróć domyślne",
  reset: "Zresetuj {name}",
  default: "domyślne",
  defaultWith: "domyślne ({value})",
  notSet: "nie ustawiono",
  configure: "Skonfiguruj",
  editOnJson: "Edytuj to na karcie JSON.",
  onePerLine: "jeden w wierszu",
  defaultMap: "Domyślnie: {entries}",
  key: "klucz",
  value: "wartość",
  change: "Zmień",
} satisfies Translation<typeof schemaFormMessages>;
