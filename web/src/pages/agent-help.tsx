// The "?" texts of the agent editor: longer explanations kept out of the page.

export const AGENT_HELP = {
  page: (
    <>
      <p>Every message goes to the orchestrator first. It answers simple things itself and hands the rest to the enabled agents with its Task tool, choosing by their descriptions.</p>
      <p>An agent sees only what the orchestrator passes it, never the conversation itself, and may use only the tools, skills, connectors and data granted on its page.</p>
      <p>A trigger or an embedded chat can name one agent; it then answers alone, with only its own grants.</p>
    </>
  ),
  description: (
    <>
      <p>The orchestrator reads this to decide when to hand work to the agent, so say what it is for and give a few example requests, e.g. "Use for 'what's on my calendar', 'move my 3 pm'".</p>
      <p>Two agents with overlapping descriptions make the choice a guess.</p>
    </>
  ),
  model: (
    <>
      <p>Default uses the default model from Settings → Agents.</p>
      <p>haiku is fast and cheap for simple lookups, sonnet the usual choice, opus for hard reasoning. A bigger model costs more per turn; Usage shows what each agent spends.</p>
    </>
  ),
  enabled: <p>A switched-off agent is not offered to the orchestrator, and a trigger or embedded chat that names it fails until it is on again. Its settings are kept. Fixed agents are part of ai-os and always on.</p>,
  builtin: (
    <>
      <p>Tools that come with Claude itself: searching and reading the web, reading and writing files in the folders Settings → Files allows (none by default), a todo list, and for the orchestrator Task, which hands work to other agents.</p>
      <p>Bash is offered only to agents that run on a runner, never inside ai-os. Settings → Agents sets which tools any agent may be given.</p>
      <p>Next to each ticked tool you choose whether a call asks a person first: Default follows Settings → Permissions.</p>
    </>
  ),
  skills: (
    <>
      <p>A skill is a set of instructions, and sometimes files, that the agent loads when a task matches it, e.g. how to write a report in your format.</p>
      <p>Skills are managed on the Skills page; tick the ones this agent may use.</p>
    </>
  ),
  connectors: (
    <>
      <p>Connectors link ai-os to other services (mail, calendar, home automation) and give the agent their tools.</p>
      <p>"every tool" also grants tools a connector adds later; "only these" is safer for connectors that can change or send things.</p>
      <p>A per-user connector works only for people who signed in to it under Connectors; for others the agent goes without it.</p>
      <p>
        The <code>aios</code> connector holds ai-os's own tools: messages, questions to a person, artifacts, logs, conversation search.
      </p>
    </>
  ),
  data: (
    <>
      <p>ai-os's stored data (users, memories, triggers, …) is read and written with the data tools, which every agent has. This decides per collection what they may do.</p>
      <p>No access: invisible. Read: look only. Ask: every write waits for a person's approval. Write: writes go through without asking, unless the collection always asks.</p>
      <p>Collections marked as owned only ever show the current user's documents and those shared with them.</p>
    </>
  ),
  available: (
    <>
      <p>Who may talk to this agent directly, or have the orchestrator use it in their turns. Pick groups, teams, or everyone.</p>
      <p>Nothing picked means administrators only. Administrators can always use every agent.</p>
    </>
  ),
  runsOn: (
    <>
      <p>A runner is a small program on another computer (e.g. your laptop) that connects to ai-os and runs agent turns there, with access to that computer.</p>
      <p>The agent then has no subagents. Its connectors keep running in ai-os and are relayed to it, so their secrets stay in ai-os; ai-os still decides and approves every tool call.</p>
    </>
  ),
  prompt: (
    <>
      <p>The agent's instructions: its role, how it works, what to avoid and how to answer. Write it for someone who knows nothing about this conversation.</p>
      <p>
        <code>{"{{agents}}"}</code> is replaced by the list of enabled agents.
      </p>
      <p>Only the agent answering a turn first (the orchestrator, or the agent a trigger or embed names) gets the user's remembered preferences; agents it delegates to do not.</p>
    </>
  ),
};
