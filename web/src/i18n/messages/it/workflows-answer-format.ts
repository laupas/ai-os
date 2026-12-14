import type { Translation } from "@/i18n/i18n";
import type { workflowsAnswerFormatMessages } from "@/i18n/messages/workflows-answer-format";

export default {
  typeString: "testo",
  typeNumber: "numero",
  typeInteger: "numero intero",
  typeBoolean: "sì / no",
  typeArray: "lista",
  typeObject: "oggetto",
  answerIs: "La risposta è",
  fromExampleTitle: "Prendi i campi da ciò che il passo ha risposto",
  fromExample: "Dall'esempio",
  modeText: "Testo",
  modeChoice: "Uno tra",
  modeFields: "Campi",
  modeJson: "Schema",
  textHint: "Qualsiasi cosa scriva l'agente.",
  choiceHint: "Uno per riga. L'agente deve rispondere con esattamente uno di questi; quella risposta è l'output.",
  branch: "Dirama in base alla risposta",
  removeField: "Rimuovi {name}",
  field: "Campo",
  fieldsHint: "L'agente risponde con questi campi; i passi successivi li leggono come steps.<id>.output.<field>.",
  notJson: "Non è JSON: {problem}",
  jsonHint: "Uno schema JSON, per tutto ciò che le altre scelte non coprono.",
} satisfies Translation<typeof workflowsAnswerFormatMessages>;
