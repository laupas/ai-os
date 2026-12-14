import { defineMessages } from "@/i18n/i18n";

/** English, the source. The other languages are in ./<language>/duplicate-button.ts. */
export const duplicateButtonMessages = defineMessages("duplicate-button", {
  badName: "A name is lower-case letters, digits, - and _.",
  copied: "{name} is a copy of {original}.",
  title: "Duplicate {original}",
  description: "A new {what} with everything {original} has, under a name of its own. It is not linked to {original} afterwards, nor to the Store.",
  nameHint: "Lower-case letters, digits, - and _.",
  copying: "Copying…",
});
