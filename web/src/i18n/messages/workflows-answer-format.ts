import { defineMessages } from "@/i18n/i18n";

/** English, the source. The other languages are in ./<language>/workflows-answer-format.ts. */
export const workflowsAnswerFormatMessages = defineMessages("workflows-answer-format", {
  typeString: "text",
  typeNumber: "number",
  typeInteger: "whole number",
  typeBoolean: "yes / no",
  typeArray: "list",
  typeObject: "object",
  answerIs: "The answer is",
  fromExampleTitle: "Take the fields from what the step answered",
  fromExample: "From the example",
  modeText: "Text",
  modeChoice: "One of",
  modeFields: "Fields",
  modeJson: "Schema",
  textHint: "Whatever the agent writes.",
  choiceHint: "One per line. The agent must answer with exactly one of them; that answer is the output.",
  branch: "Branch on the answer",
  removeField: "Remove {name}",
  field: "Field",
  fieldsHint: "The agent answers with these fields; later steps read them as steps.<id>.output.<field>.",
  notJson: "Not JSON: {problem}",
  jsonHint: "A JSON schema, for anything the other choices do not cover.",
});
