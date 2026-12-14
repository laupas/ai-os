import type { Translation } from "@/i18n/i18n";
import type { workflowsAnswerFormatMessages } from "@/i18n/messages/workflows-answer-format";

export default {
  typeString: "texte",
  typeNumber: "nombre",
  typeInteger: "nombre entier",
  typeBoolean: "oui / non",
  typeArray: "liste",
  typeObject: "objet",
  answerIs: "La réponse est",
  fromExampleTitle: "Reprendre les champs de ce que l'étape a répondu",
  fromExample: "D'après l'exemple",
  modeText: "Texte",
  modeChoice: "L'un de",
  modeFields: "Champs",
  modeJson: "Schéma",
  textHint: "Ce que l'agent écrit.",
  choiceHint: "Un par ligne. L'agent doit répondre avec exactement l'un d'eux ; cette réponse est la sortie.",
  branch: "Brancher selon la réponse",
  removeField: "Supprimer {name}",
  field: "Champ",
  fieldsHint: "L'agent répond avec ces champs ; les étapes suivantes les lisent comme steps.<id>.output.<field>.",
  notJson: "Pas du JSON : {problem}",
  jsonHint: "Un schéma JSON, pour tout ce que les autres choix ne couvrent pas.",
} satisfies Translation<typeof workflowsAnswerFormatMessages>;
