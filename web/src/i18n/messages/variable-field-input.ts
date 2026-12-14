import { defineMessages } from "@/i18n/i18n";

/** English, the source. The other languages are in ./<language>/variable-field-input.ts. */
export const variableFieldInputMessages = defineMessages("variable-field-input", {
  sourceVariable: "set",
  sourceEnvironment: "from the environment",
  sourceDefault: "default",
  secretSet: "Set. Leave empty to keep it; type to replace it.",
  secretEnv: "Taken from the environment. Type to set it here instead.",
  notSet: "not set",
});
