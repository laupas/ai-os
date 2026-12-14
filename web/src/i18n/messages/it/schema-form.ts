import type { Translation } from "@/i18n/i18n";
import type { schemaFormMessages } from "@/i18n/messages/schema-form";

export default {
  noChoices: "Nessuna scelta da offrire: {error}",
  lockedTitle: "Si cambia solo qui, da un amministratore; gli agenti no",
  locked: "bloccato per gli agenti",
  backToDefault: "Torna al predefinito",
  reset: "Reimposta {name}",
  default: "predefinito",
  defaultWith: "predefinito ({value})",
  notSet: "non impostato",
  configure: "Configura",
  editOnJson: "Modifica questo nella scheda JSON.",
  onePerLine: "uno per riga",
  defaultMap: "Predefinito: {entries}",
  key: "chiave",
  value: "valore",
  change: "Cambia",
} satisfies Translation<typeof schemaFormMessages>;
