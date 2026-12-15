import type { Translation } from "@/i18n/i18n";
import type { appearancePageMessages } from "@/i18n/messages/appearance-page";

export default {
  title: "Impostazioni personali",
  description: "Salvato nel tuo account: uguale in ogni browser da cui accedi.",
  language: "Lingua",
  languageDescription: "La lingua della console e quella in cui ai-os ti scrive, su ogni canale. Gli agenti rispondono in un'altra se scrivi loro in quella.",
  followDefault: "Come l'installazione ({language})",
  mode: "Modalità",
  modeSystem: "Come il dispositivo",
  modeLight: "Chiara",
  modeDark: "Scura",
  colour: "Colore",
  colourDescription: "L'accento di pulsanti, interruttori e della pagina in cui ti trovi. Tutto il resto resta neutro.",
  previewSave: "Salva",
  reach: "Dove ai-os ti raggiunge",
  reachDescription: "Per le conversazioni che non hai iniziato tu. Sono sempre anche qui nella console; la console non richiede attenzione.",
  reachRuns: "Esecuzioni",
  reachRunsHint: "L'esecuzione di un trigger, e un agente avviato da un altro agente.",
  reachQuestions: "Domande",
  reachQuestionsHint: "Un workflow che ha bisogno della tua risposta, o che non è riuscito.",
  reachEvery: "Su ogni canale",
  reachChoose: "Solo sui canali selezionati",
  reachConsoleOnly: "Nessuno selezionato: solo qui nella console.",
  reachNoChannels: "ai-os non può iniziare una conversazione con te su nessun canale di chat, quindi tutto arriva qui nella console.",
  reachFallback: "Se nessuno dei canali selezionati può più raggiungerti, si usa ogni canale, così non si perde nulla.",
} satisfies Translation<typeof appearancePageMessages>;
