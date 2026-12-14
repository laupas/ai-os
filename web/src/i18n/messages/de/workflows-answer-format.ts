import type { Translation } from "@/i18n/i18n";
import type { workflowsAnswerFormatMessages } from "@/i18n/messages/workflows-answer-format";

export default {
  typeString: "Text",
  typeNumber: "Zahl",
  typeInteger: "ganze Zahl",
  typeBoolean: "ja / nein",
  typeArray: "Liste",
  typeObject: "Objekt",
  answerIs: "Die Antwort ist",
  fromExampleTitle: "Die Felder aus dem übernehmen, was der Schritt geantwortet hat",
  fromExample: "Aus dem Beispiel",
  modeText: "Text",
  modeChoice: "Eines von",
  modeFields: "Felder",
  modeJson: "Schema",
  textHint: "Was auch immer der Agent schreibt.",
  choiceHint: "Eines pro Zeile. Der Agent muss mit genau einem davon antworten; diese Antwort ist die Ausgabe.",
  branch: "Nach der Antwort verzweigen",
  removeField: "{name} entfernen",
  field: "Feld",
  fieldsHint: "Der Agent antwortet mit diesen Feldern; spätere Schritte lesen sie als steps.<id>.output.<field>.",
  notJson: "Kein JSON: {problem}",
  jsonHint: "Ein JSON-Schema, für alles, was die anderen Möglichkeiten nicht abdecken.",
} satisfies Translation<typeof workflowsAnswerFormatMessages>;
