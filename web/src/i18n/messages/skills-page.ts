import { defineMessages } from "@/i18n/i18n";

/** English, the source. The other languages are in ./<language>/skills-page.ts. */
export const skillsPageMessages = defineMessages("skills-page", {
  title: "Skills",
  description: "Instructions an agent loads when a task calls for them. Which agent may use a skill is set on the agent.",
  newSkill: "New skill",
  noun: "skills",
  facetAgents: "agents",
  unused: "unused",
  empty: "No skills yet.",
  usedBy: "Used by {agents}",
  noAgentYet: "no agent yet: grant it on an agent's page",
  duplicateWhat: "skill",
  savedNextTurn: "Saved. Applies to the next turn.",
  created: "Created. Now grant it on an agent's page.",
  deleteTitle: "Delete {name}?",
  deleteBody: "Agents that have it lose it.",
  appliesNextTurn: "Applies to the next turn.",
  nameHint: "Lower-case letters, digits and dashes.",
  whenToUse: "When to use it",
  whenToUseHint: "The agent reads this to decide whether to load the skill, so say when it applies.",
  instructions: "Instructions",
  instructionsHint: "Markdown, loaded as written.",
});
