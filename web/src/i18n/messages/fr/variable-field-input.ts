import type { Translation } from "@/i18n/i18n";
import type { variableFieldInputMessages } from "@/i18n/messages/variable-field-input";

export default {
  sourceVariable: "défini",
  sourceEnvironment: "depuis l'environnement",
  sourceDefault: "par défaut",
  secretSet: "Défini. Laissez vide pour le conserver ; saisissez pour le remplacer.",
  secretEnv: "Pris dans l'environnement. Saisissez pour le définir ici à la place.",
  notSet: "non défini",
} satisfies Translation<typeof variableFieldInputMessages>;
