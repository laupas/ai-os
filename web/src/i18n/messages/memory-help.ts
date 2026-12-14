import { defineMessages } from "@/i18n/i18n";

/** English, the source. The other languages are in ./<language>/memory-help.ts. */
export const memoryHelpMessages = defineMessages("memory-help", {
  preference: "{kind}: a stable fact about the owner that should shape every answer. Use for location, timezone, languages, working hours, tone, mail signoff. Subject: the theme (\"Timezone\"), text: the fact (\"Europe/Zurich\"). Goes into every turn in full, so keep it to a line.",
  person: "{kind}: what ai-os should know about someone. Use for relationships, birthdays, how they like to be reached. Subject: their name (\"Anna\"), text: the facts (\"My sister, birthday 3 May, prefers Signal.\"). Their phone number or mail address belongs on the user under Settings → Users, not here.",
  topic: "{kind}: anything else ai-os should recall by name. Use for a house, a car, a plan, a rule for an agent, or a result one trigger leaves for the next. Subject: the name (\"Matten chalet\"), text: what matters (\"Heating by Homey; normal 19 °C; caretaker Hans.\").",
  named: "People and topics: every turn sees the list of subjects; the full text comes in when the message names the subject as a whole word (\"Is the Matten chalet warm?\").",
  note: "{kind}: everything else, like a journal entry or an idea. Never in the prompt; found only when you ask for it (\"what did I note about …\").",
  page1: "What ai-os should know without being told again. The memory agent saves one when you say \"remember …\"; you can also add and edit them here.",
  page2: "One entry per subject: add new facts to it rather than a second entry. Duplicates and look-alikes are marked; merge them. Prompt shows exactly what a person's turns get.",
  page3: "Only the agent answering a turn first (the orchestrator, or the one a trigger or embed names) reads memories in its prompt; it passes on what a helper agent needs.",
  owner1: "Whose memory it is. Your own reach only your turns, a team's every member's, shared ones everyone's (household facts, company rules).",
  owner2: "Shared memories need the right to manage shared memories, and an agent's save of a shared or team memory waits for approval.",
  subject1: "A short name for what it is about, e.g. \"Homes\", \"Anna\" or \"Matten chalet\". Entries with the same kind and subject are grouped, and should be merged into one.",
  subject2: "For people and topics, the subject is the word a message must contain for the full text to come into the prompt, so use the name you actually say.",
});
