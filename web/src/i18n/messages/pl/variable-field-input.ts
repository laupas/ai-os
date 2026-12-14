import type { Translation } from "@/i18n/i18n";
import type { variableFieldInputMessages } from "@/i18n/messages/variable-field-input";

export default {
  sourceVariable: "ustawione",
  sourceEnvironment: "ze środowiska",
  sourceDefault: "domyślne",
  secretSet: "Ustawione. Zostaw puste, aby zachować; wpisz, aby zastąpić.",
  secretEnv: "Pobrane ze środowiska. Wpisz, aby ustawić je tutaj.",
  notSet: "nie ustawiono",
} satisfies Translation<typeof variableFieldInputMessages>;
