// The "?" texts of the Memories page: longer explanations kept out of the page.

export const MEMORY_HELP = {
  page: (
    <>
      <p>What ai-os remembers about people and things, written by the memory agent when someone says "remember …", or added here.</p>
      <p>Each turn's main agent (the orchestrator, or the agent a trigger or embed names) is told part of it in its prompt; agents it hands work to are not. Prompt shows exactly what a person's turns get.</p>
      <p>Several entries on one subject, or ones that look alike, are marked; merge them into one to keep the prompt short.</p>
    </>
  ),
  kind: (
    <>
      <p>
        <strong>preference</strong>: a stable fact about the owner (location, tone, signoff). Goes into every turn in full, so keep it short.
      </p>
      <p>
        <strong>person</strong>: what is known about someone; the subject is their name.
      </p>
      <p>
        <strong>topic</strong>: anything else recalled by name, such as a house, a plan or a job that triggers share results through.
      </p>
      <p>For people and topics, every turn sees the subject in a list, and the full text when the message names the subject as a whole word.</p>
      <p>
        <strong>note</strong>: everything else. Never in the prompt; found only when an agent searches for it.
      </p>
    </>
  ),
  owner: (
    <>
      <p>Whose memory it is. A person's own memories reach only their turns. A team's reach every member's turns. Shared ones reach everyone's.</p>
      <p>Shared memories need the right to manage shared memories, and an agent's save of a shared or team memory waits for approval.</p>
    </>
  ),
  subject: (
    <>
      <p>A short name for what it is about, e.g. "Homes", "Anna" or "Matten chalet". Entries with the same kind and subject are grouped, and should usually be merged into one.</p>
      <p>For people and topics, the subject is the word a message must contain for the full text to come into the prompt.</p>
    </>
  ),
};
