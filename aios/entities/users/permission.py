from enum import StrEnum


class Permission(StrEnum):
    """What a group can grant. The only list of rights that lives in code."""

    CHAT = "chat"
    """May talk to ai-os on a channel, the web console included, and keep their own
    memories there."""

    VOICE = "voice"
    """May talk to ai-os by voice in the web console (each recording is sent for
    transcription, which costs)."""

    APPROVE = "approve"
    """May answer the tool questions of their own conversations and of everyone who
    shares a team with them: the family of `approve_own` and `approve_team`
    (`PermissionFamilies`)."""

    APPROVE_OWN = "approve_own"
    """May answer the tool questions asked for themselves: in their own chats,
    trigger runs, workflow runs and MCP calls."""

    APPROVE_TEAM = "approve_team"
    """May answer the tool questions asked for anyone who shares a team with them,
    their own included."""

    TRUSTED_RECIPIENT = "trusted_recipient"
    """May be sent a message without asking for approval first. Says how ai-os
    treats them, not something they do. Was `receive_unapproved`."""

    MANAGE_AGENTS = "manage_agents"
    """May create, change and delete agents other than the fixed ones, granting only
    connectors available to them and only to their own groups or everyone."""

    MANAGE_SKILLS = "manage_skills"
    """May create, change and delete skills."""

    MANAGE_CONNECTORS = "manage_connectors"
    """May add, change and delete connectors, sign in their shared accounts, and set
    the variables and secrets they read (never read a secret back). A connector can
    run a program on the server and reads secrets, so this is as good as
    administering. Took over `manage_variables`."""

    MANAGE_TRIGGERS = "manage_triggers"
    """May create and change triggers that run for themselves."""

    MANAGE_WORKFLOWS = "manage_workflows"
    """May create, change and delete workflows, only for their own groups or
    everyone. A run acts with the rights of whoever starts it."""

    MANAGE_SHARED_MEMORIES = "manage_shared_memories"
    """May write memories shared with every user: in the console, and by approving an
    agent's request to write one from a chat."""

    MCP = "mcp"
    """May make MCP tokens and use ai-os from an MCP client (`/mcp`): ask it, and
    call the connector tools `mcp.connectors` offers, as themselves."""

    MANAGE_SYNC = "manage_sync"
    """May make a storage mirror a SharePoint, OneDrive or Drive folder and make the
    trigger that syncs it, choosing whose sign-in it reads with: so they can bring
    anyone's files into a shared storage."""

    VIEW_LOGS = "view_logs"
    """May read the logs, the audit trail and the health page."""

    VIEW_USAGE = "view_usage"
    """May see everyone's usage and costs on the Usage page, not only their own."""

    VIEW_GOALS = "view_goals"
    """May see every goal on the Goals page, not only their own and their teams'."""

    MANAGE_GOALS = "manage_goals"
    """May see, change and end every goal, not only their own and their teams'."""

    MANAGE_KNOWLEDGE = "manage_knowledge"
    """May create, change and delete knowledge collections that read only storages
    available to them. Folders on the server and the knowledge settings stay with
    administrators."""

    MANAGE_TEAMS = "manage_teams"
    """May create, change and delete teams and set who is in them. A team grants no
    right, but its members see what is shared with it."""

    MANAGE_PEOPLE = "manage_people"
    """May add, change and remove users and groups, and approve an agent's change to
    them, except anything that gives or holds a powerful right: that stays with
    administrators. Resets the passwords of people without a powerful right. Was
    `manage_users`."""

    ADMINISTER = "administer"
    """Everything in the console: the rights above that manage something, every
    user's triggers, memories and conversations, settings, store and restart."""

    @property
    def description(self) -> str:
        """What the right means, for the console's group editor."""
        return {
            Permission.CHAT: (
                "Talk to ai-os on every channel they have an account on and in the web "
                "console, with memories and conversations of their own."
            ),
            Permission.VOICE: (
                "Speak to ai-os in the web console. Each recording is sent for "
                "transcription, which costs."
            ),
            Permission.MCP: (
                "Use ai-os from an MCP client such as Claude Code or Claude Desktop, "
                "with a token they make themselves."
            ),
            Permission.APPROVE: (
                "Answer the tool questions of their own conversations and of their "
                "teams: brings both rights below. An administrator answers everyone's."
            ),
            Permission.APPROVE_OWN: (
                "Answer the tool questions asked for themselves, in their own chats, "
                "trigger runs and MCP calls: a deliberate yes before an agent acts."
            ),
            Permission.APPROVE_TEAM: (
                "Answer the tool questions of everyone who shares a team with them, "
                "their own included. They see what those questions show."
            ),
            Permission.TRUSTED_RECIPIENT: (
                "ai-os may send this person a message on its own (a reminder, a "
                "trigger's result, something passed on) without asking first. "
                "Otherwise every such message needs an approval."
            ),
            Permission.MANAGE_AGENTS: (
                "Create and change agents (not the fixed ones). An agent gets "
                "connectors they may use themselves and ai-os's own tools, and is "
                "shared only with their own groups or everyone."
            ),
            Permission.MANAGE_SKILLS: "Create, change and delete skills.",
            Permission.MANAGE_WORKFLOWS: (
                "Create and change workflows, shared with their own groups or everyone. "
                "A run acts with the rights of whoever starts it."
            ),
            Permission.MANAGE_TRIGGERS: (
                "Create and change triggers of their own; a trigger runs as the person who made it."
            ),
            Permission.MANAGE_SHARED_MEMORIES: (
                "Write memories every user's turns see, and approve an agent's request "
                "to write one. Without it, memories are only their own."
            ),
            Permission.MANAGE_CONNECTORS: (
                "Add and change connectors, sign in their shared accounts, and set the "
                "variables and secrets they read (a secret is never shown back). A "
                "connector runs programs on the server and reads secrets: as powerful "
                "as administer."
            ),
            Permission.MANAGE_SYNC: (
                "Make a storage mirror a SharePoint, OneDrive or Drive folder and make "
                "its sync trigger, with anyone's sign-in: they bring that person's "
                "files into a shared storage. The person is told."
            ),
            Permission.VIEW_LOGS: "Read the Logs, Audit and Health pages.",
            Permission.VIEW_USAGE: (
                "See everyone's usage and costs on the Usage page. Without it, only their own."
            ),
            Permission.VIEW_GOALS: (
                "See everyone's goals on the Goals page. Without it, only their own and "
                "their teams'."
            ),
            Permission.MANAGE_GOALS: (
                "See, change and end everyone's goals. Without it, only their own and their teams'."
            ),
            Permission.MANAGE_KNOWLEDGE: (
                "Create and change knowledge collections from storages they may read "
                "themselves. Folders on the server and the knowledge settings need "
                "administer."
            ),
            Permission.MANAGE_TEAMS: (
                "Create and change teams and who is in them. A team gives no rights, "
                "but its members see the memories and conversations shared with it, "
                "so this can open those to anyone, themselves included."
            ),
            Permission.MANAGE_PEOPLE: (
                "Add, change and remove users and groups in Settings, and approve an "
                "agent's change to them. Never touches a guarded right (administer, "
                "manage_people, manage_connectors, manage_sync, approve, approve_team) "
                "or anyone holding one: that needs administer."
            ),
            Permission.ADMINISTER: (
                "Settings, the store, restart, and every user's triggers, memories and "
                "conversations, and every approval. Brings the rights shown ticked with "
                "it. Like every powerful right, it holds only while activated."
            ),
        }[self]

    @property
    def implied(self) -> frozenset["Permission"]:
        """The rights that come with this one: administer brings every right but
        `chat` and `trusted_recipient`, which say how ai-os treats someone rather
        than what they may control."""
        if self is Permission.ADMINISTER:
            return frozenset(
                {
                    Permission.VOICE,
                    Permission.MCP,
                    Permission.APPROVE,
                    Permission.MANAGE_AGENTS,
                    Permission.MANAGE_SKILLS,
                    Permission.MANAGE_CONNECTORS,
                    Permission.MANAGE_SYNC,
                    Permission.MANAGE_TRIGGERS,
                    Permission.MANAGE_WORKFLOWS,
                    Permission.MANAGE_SHARED_MEMORIES,
                    Permission.VIEW_LOGS,
                    Permission.VIEW_USAGE,
                    Permission.VIEW_GOALS,
                    Permission.MANAGE_GOALS,
                    Permission.MANAGE_KNOWLEDGE,
                    Permission.MANAGE_TEAMS,
                    Permission.MANAGE_PEOPLE,
                }
            )
        return frozenset()

    @property
    def powerful(self) -> bool:
        """Whether whoever holds it controls ai-os. A group's powerful rights hold
        only while its member has activated them (`RightActivations`), never for an
        agent, a trigger or a token; and a group with one is never filled
        automatically (new users, a sign-in provider's groups)."""
        return self in POWERFUL

    @property
    def guarded(self) -> bool:
        """Whether only an administrator gives it: the powerful rights, and those that
        show other people's questions (`approve`, `approve_team`). `manage_people`
        neither grants one nor changes anyone holding one."""
        return self in POWERFUL or self in {Permission.APPROVE, Permission.APPROVE_TEAM}

    @classmethod
    def _missing_(cls, value: object) -> "Permission | None":
        """Older names, as stored groups and older consoles still say them
        (`PermissionNamesMigration` rewrites the groups)."""
        return RENAMED.get(value) if isinstance(value, str) else None


POWERFUL: frozenset[Permission] = frozenset(
    {
        Permission.ADMINISTER,
        Permission.MANAGE_PEOPLE,
        Permission.MANAGE_CONNECTORS,
        Permission.MANAGE_SYNC,
    }
)
"""The rights that control ai-os, held only while activated."""


RENAMED: dict[str, Permission] = {
    "receive_unapproved": Permission.TRUSTED_RECIPIENT,
    "manage_users": Permission.MANAGE_PEOPLE,
    "manage_variables": Permission.MANAGE_CONNECTORS,
}
"""Rights that were renamed or merged, by their old name."""
