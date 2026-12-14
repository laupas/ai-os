import type { Translation } from "@/i18n/i18n";
import type { variableFieldInputMessages } from "@/i18n/messages/variable-field-input";

export default {
  sourceVariable: "gesetzt",
  sourceEnvironment: "aus der Umgebung",
  sourceDefault: "Standard",
  secretSet: "Gesetzt. Leer lassen, um es zu behalten; tippen, um es zu ersetzen.",
  secretEnv: "Aus der Umgebung übernommen. Tippe, um es stattdessen hier zu setzen.",
  notSet: "nicht gesetzt",
} satisfies Translation<typeof variableFieldInputMessages>;
