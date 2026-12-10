// The "?" texts of the Memories page: longer explanations kept out of the page.

const KINDS = (
  <>
    <p>
      <strong>preference</strong>: a stable fact about the owner that should shape every answer. Use for location, timezone, languages, working hours, tone, mail signoff. Subject: the theme (&quot;Timezone&quot;),
      text: the fact (&quot;Europe/Zurich&quot;). Goes into every turn in full, so keep it to a line.
    </p>
    <p>
      <strong>person</strong>: what ai-os should know about someone. Use for relationships, birthdays, how they like to be reached. Subject: their name (&quot;Anna&quot;), text: the facts (&quot;My sister,
      birthday 3 May, prefers Signal.&quot;). Their phone number or mail address belongs on the user under Settings → People, not here.
    </p>
    <p>
      <strong>topic</strong>: anything else ai-os should recall by name. Use for a house, a car, a plan, a rule for an agent, or a result one trigger leaves for the next. Subject: the name (&quot;Matten
      chalet&quot;), text: what matters (&quot;Heating by Homey; normal 19 °C; caretaker Hans.&quot;).
    </p>
    <p>People and topics: every turn sees the list of subjects; the full text comes in when the message names the subject as a whole word (&quot;Is the Matten chalet warm?&quot;).</p>
    <p>
      <strong>note</strong>: everything else, like a journal entry or an idea. Never in the prompt; found only when you ask for it (&quot;what did I note about …&quot;).
    </p>
  </>
);

export const MEMORY_HELP = {
  page: (
    <>
      <p>What ai-os should know without being told again. The memory agent saves one when you say &quot;remember …&quot;; you can also add and edit them here.</p>
      {KINDS}
      <p>One entry per subject: add new facts to it rather than a second entry. Duplicates and look-alikes are marked; merge them. Prompt shows exactly what a person&apos;s turns get.</p>
      <p>Only the agent answering a turn first (the orchestrator, or the one a trigger or embed names) reads memories in its prompt; it passes on what a helper agent needs.</p>
    </>
  ),
  kind: KINDS,
  owner: (
    <>
      <p>Whose memory it is. Your own reach only your turns, a team&apos;s every member&apos;s, shared ones everyone&apos;s (household facts, company rules).</p>
      <p>Shared memories need the right to manage shared memories, and an agent&apos;s save of a shared or team memory waits for approval.</p>
    </>
  ),
  subject: (
    <>
      <p>A short name for what it is about, e.g. &quot;Homes&quot;, &quot;Anna&quot; or &quot;Matten chalet&quot;. Entries with the same kind and subject are grouped, and should be merged into one.</p>
      <p>For people and topics, the subject is the word a message must contain for the full text to come into the prompt, so use the name you actually say.</p>
    </>
  ),
};
