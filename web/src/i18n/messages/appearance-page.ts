import { defineMessages } from "@/i18n/i18n";

/** English, the source. The other languages are in ./<language>/appearance-page.ts. */
export const appearancePageMessages = defineMessages("appearance-page", {
  title: "Your settings",
  description: "Kept with your account: the same in every browser you sign in from.",
  language: "Language",
  languageDescription: "The console's language, and the one ai-os writes to you in, on every channel. Agents answer in another if you write to them in it.",
  followDefault: "Like the installation ({language})",
  mode: "Mode",
  modeSystem: "Like the device",
  modeLight: "Light",
  modeDark: "Dark",
  colour: "Colour",
  colourDescription: "The accent of buttons, switches and the page you are on. Everything else stays neutral.",
  previewSave: "Save",
  reach: "Where ai-os reaches you",
  reachDescription: "For conversations you did not start. They are always here in the console too; the console asks for no attention.",
  reachRuns: "Runs",
  reachRunsHint: "A trigger's run, and an agent that another agent started.",
  reachQuestions: "Questions",
  reachQuestionsHint: "A workflow that needs your answer, or that failed.",
  reachEvery: "On every channel",
  reachChoose: "Only on the channels ticked",
  reachConsoleOnly: "None ticked: here in the console only.",
  reachNoChannels: "ai-os cannot start a conversation with you on any chat channel, so everything comes here to the console.",
  reachFallback: "If none of the ticked channels can reach you any more, every channel is used, so nothing is lost.",
});
