import type { Translation } from "@/i18n/i18n";
import type { appearancePageMessages } from "@/i18n/messages/appearance-page";

export default {
  title: "Paramètres personnels",
  description: "Enregistré dans votre compte : identique dans chaque navigateur où vous vous connectez.",
  language: "Langue",
  languageDescription: "La langue de la console, et celle dans laquelle ai-os vous écrit, sur chaque canal. Les agents répondent dans une autre si vous leur écrivez dans celle-ci.",
  followDefault: "Comme l'installation ({language})",
  mode: "Mode",
  modeSystem: "Comme l'appareil",
  modeLight: "Clair",
  modeDark: "Sombre",
  colour: "Couleur",
  colourDescription: "L'accent des boutons, des interrupteurs et de la page où vous êtes. Tout le reste reste neutre.",
  previewSave: "Enregistrer",
  reach: "Où ai-os vous joint",
  reachDescription: "Pour les conversations que vous n'avez pas commencées. Elles sont toujours aussi ici dans la console ; la console ne vous sollicite pas.",
  reachRuns: "Exécutions",
  reachRunsHint: "L'exécution d'un déclencheur, et un agent lancé par un autre agent.",
  reachQuestions: "Questions",
  reachQuestionsHint: "Un workflow qui attend votre réponse, ou qui a échoué.",
  reachEvery: "Sur chaque canal",
  reachChoose: "Seulement sur les canaux cochés",
  reachConsoleOnly: "Aucun coché : seulement ici dans la console.",
  reachNoChannels: "ai-os ne peut commencer de conversation avec vous sur aucun canal de chat : tout arrive ici dans la console.",
  reachFallback: "Si aucun des canaux cochés ne peut plus vous joindre, chaque canal est utilisé, pour que rien ne se perde.",
} satisfies Translation<typeof appearancePageMessages>;
