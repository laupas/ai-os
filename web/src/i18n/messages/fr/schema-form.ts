import type { Translation } from "@/i18n/i18n";
import type { schemaFormMessages } from "@/i18n/messages/schema-form";

export default {
  noChoices: "Aucun choix à proposer : {error}",
  lockedTitle: "Modifiable seulement ici, par un administrateur ; les agents ne le peuvent pas",
  locked: "verrouillé pour les agents",
  backToDefault: "Revenir à la valeur par défaut",
  reset: "Réinitialiser {name}",
  default: "par défaut",
  defaultWith: "par défaut ({value})",
  notSet: "non défini",
  configure: "Configurer",
  editOnJson: "Modifiez celui-ci dans l'onglet JSON.",
  onePerLine: "un par ligne",
  defaultMap: "Par défaut : {entries}",
  key: "clé",
  value: "valeur",
  change: "Modifier",
} satisfies Translation<typeof schemaFormMessages>;
