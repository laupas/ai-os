import { useT } from "@/i18n/i18n";
import { agentHelpMessages } from "@/i18n/messages/agent-help";

// The "?" texts of the agent editor: longer explanations kept out of the page.

type Key = keyof (typeof agentHelpMessages)["en"];

const TOPICS = {
  page: ["page1", "page2", "page3"],
  description: ["description1", "description2"],
  model: ["model1", "model2"],
  enabled: ["enabled1"],
  proposals: ["proposals1", "proposals2"],
  builtin: ["builtin1", "builtin2", "builtin3"],
  skills: ["skills1", "skills2"],
  connectors: ["connectors1", "connectors2", "connectors3", "connectors4"],
  data: ["data1", "data2", "data3"],
  available: ["available1", "available2"],
  runsOn: ["runsOn1", "runsOn2"],
  prompt: ["prompt1", "prompt2", "prompt3"],
} satisfies Record<string, Key[]>;

export type AgentHelpTopic = keyof typeof TOPICS;

/** One topic's paragraphs, in the console's language. */
export function AgentHelp({ topic }: { topic: AgentHelpTopic }) {
  const t = useT(agentHelpMessages);
  const keys: Key[] = TOPICS[topic];
  return (
    <>
      {keys.map((key) => (
        <p key={key}>
          {key === "connectors4"
            ? t.rich(key, { aios: <code>aios</code> })
            : key === "prompt2"
              ? t.rich(key, { agents: <code>{"{{agents}}"}</code> })
              : t(key)}
        </p>
      ))}
    </>
  );
}
