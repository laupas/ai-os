import type { Translation } from "@/i18n/i18n";
import type { variableFieldInputMessages } from "@/i18n/messages/variable-field-input";

export default {
  sourceVariable: "impostato",
  sourceEnvironment: "dall'ambiente",
  sourceDefault: "predefinito",
  secretSet: "Impostato. Lascia vuoto per mantenerlo; scrivi per sostituirlo.",
  secretEnv: "Preso dall'ambiente. Scrivi per impostarlo qui invece.",
  notSet: "non impostato",
} satisfies Translation<typeof variableFieldInputMessages>;
