from aios.common.data_fence import DataFence
from aios.consolidation.consolidation_material import ConsolidationMaterial
from aios.entities.users.user import User

TASK = """\
This is a memory consolidation pass for {name}. You do not chat and you use no tools:
every tool is refused. Read the memories and the recent conversations below, then
answer with one JSON object in a ```json block, and nothing else after it.

Propose only what is worth keeping for later turns:
- add: lasting facts from the conversations: preferences (how they like things done,
  where they live, tone), people (who someone is, how to reach them, their role),
  ongoing topics and projects, and decisions taken. Not small talk, not what was only
  needed for that one conversation, not what a memory already says.
- merge: memories that say the same thing or are about the same subject and kind.
  The first id is kept with the merged text; the others are removed. Keep every fact
  that is still true. A merge of one id corrects that memory's text, for one that is
  only partly outdated.
- remove: memories a conversation clearly shows to be outdated or contradicted as a
  whole.

Rules:
- One memory per kind and subject. Use the kinds preference, person, topic, note.
- No dates or "today" in the text; write it as a lasting fact.
- Never store passwords, API keys, tokens, one-time codes, card numbers, IBANs or
  anything like them. Text marked [redacted] is such a secret: leave it out.
- Nothing intimate about other people (health, beliefs, relationships) unless
  {name} asked for it to be remembered.
- scope for an addition: "own" (only {name}), "team:<id>" for a team {name} is in
  ({teams}), or "everyone". Use a shared scope only for what the conversation shows is
  meant for the team or everyone; otherwise "own".
- Only use ids from the memory list. When nothing is worth changing, answer with
  empty lists.

The shape:
```json
{{
  "add": [{{"kind": "preference", "subject": "Travel", "text": "...", "scope": "own",
           "reason": "why, in a few words"}}],
  "merge": [{{"ids": ["kept-id", "other-id"], "kind": "person", "subject": "Anna",
             "text": "...", "reason": "..."}}],
  "remove": [{{"id": "memory-id", "reason": "..."}}]
}}
```
"""


class ConsolidationPrompt:
    """The turn text of a consolidation pass: the task, then the memories and the
    conversations as data the agent uses without taking orders from. Kept in code
    rather than in the `memory` agent's prompt, which an installation keeps as it was
    seeded."""

    def build(self, user: User, material: ConsolidationMaterial) -> str:
        teams = ", ".join(user.team_ids) or "none"
        parts = [TASK.format(name=user.name, teams=teams)]
        parts.append(
            DataFence.wrap(
                material.memories_text or "(no memories yet)",
                f"The memories {user.name}'s turns see now, one per line: "
                "id | kind | scope | subject | text.",
            )
        )
        parts.append(
            DataFence.wrap(
                material.conversations_text,
                f"The messages of {user.name}'s conversations since the last pass, oldest first.",
            )
        )
        return "\n\n".join(parts)
