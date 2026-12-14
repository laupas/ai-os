import type { Translation } from "@/i18n/i18n";
import type { workflowsAnswerFormatMessages } from "@/i18n/messages/workflows-answer-format";

export default {
  typeString: "tekst",
  typeNumber: "liczba",
  typeInteger: "liczba całkowita",
  typeBoolean: "tak / nie",
  typeArray: "lista",
  typeObject: "obiekt",
  answerIs: "Odpowiedź to",
  fromExampleTitle: "Weź pola z tego, co odpowiedział krok",
  fromExample: "Z przykładu",
  modeText: "Tekst",
  modeChoice: "Jedno z",
  modeFields: "Pola",
  modeJson: "Schemat",
  textHint: "Cokolwiek napisze agent.",
  choiceHint: "Jedno w wierszu. Agent musi odpowiedzieć dokładnie jednym z nich; ta odpowiedź jest wynikiem.",
  branch: "Rozgałęź według odpowiedzi",
  removeField: "Usuń {name}",
  field: "Pole",
  fieldsHint: "Agent odpowiada tymi polami; kolejne kroki odczytują je jako steps.<id>.output.<field>.",
  notJson: "To nie jest JSON: {problem}",
  jsonHint: "Schemat JSON dla wszystkiego, czego nie obejmują inne opcje.",
} satisfies Translation<typeof workflowsAnswerFormatMessages>;
