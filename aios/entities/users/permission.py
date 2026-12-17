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
    """May answer approval requests."""

    RECEIVE_UNAPPROVED = "receive_unapproved"
    """May be sent a message without asking for approval first."""

    MANAGE_AGENTS = "manage_agents"
    """May create, change and delete agents other than the fixed ones, granting only
    connectors available to them and only to their own groups or everyone."""

    MANAGE_SKILLS = "manage_skills"
    """May create, change and delete skills."""

    MANAGE_CONNECTORS = "manage_connectors"
    """May add, change and delete connectors and sign in their shared accounts. A
    connector can run a program on the server and reads secrets, so this is as good
    as administering."""

    MANAGE_VARIABLES = "manage_variables"
    """May set variables and secrets (never read a secret back)."""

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

    VIEW_LOGS = "view_logs"
    """May read the logs, the audit trail and the health page."""

    MANAGE_USERS = "manage_users"
    """May approve changes to users and groups."""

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
                "Answer the approvals ai-os asks for, from anyone's conversation: a tool "
                "call or an agent's question waiting for a yes. Without anyone holding "
                "it, those wait."
            ),
            Permission.RECEIVE_UNAPPROVED: (
                "ai-os may send this person a message on its own (a reminder, a "
                "trigger's result, something passed on) without asking first. "
                "Otherwise every such message needs an approval."
            ),
            Permission.MANAGE_AGENTS: (
                "Create and change agents (not the fixed ones). An agent gets only "
                "connectors they may use themselves and is shared only with their own "
                "groups or everyone."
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
                "Add and change connectors and sign in their shared accounts. A "
                "connector runs programs on the server and reads secrets: as powerful "
                "as administer."
            ),
            Permission.MANAGE_VARIABLES: (
                "Set variables and secrets. A secret can be replaced, never read back."
            ),
            Permission.VIEW_LOGS: "Read the Logs, Audit and Health pages.",
            Permission.MANAGE_USERS: (
                "Approve an agent's change to users and groups, and reset the passwords "
                "of people without a powerful right. Editing them in Settings needs "
                "administer."
            ),
            Permission.ADMINISTER: (
                "Settings, the store, restart, and every user's triggers, memories and "
                "conversations. Brings the rights shown ticked with it."
            ),
        }[self]

    @property
    def implied(self) -> frozenset["Permission"]:
        """The rights that come with this one: administer brings voice and every
        managing right."""
        if self is Permission.ADMINISTER:
            return frozenset(
                {
                    Permission.VOICE,
                    Permission.MCP,
                    Permission.MANAGE_AGENTS,
                    Permission.MANAGE_SKILLS,
                    Permission.MANAGE_CONNECTORS,
                    Permission.MANAGE_VARIABLES,
                    Permission.MANAGE_TRIGGERS,
                    Permission.MANAGE_WORKFLOWS,
                    Permission.MANAGE_SHARED_MEMORIES,
                    Permission.VIEW_LOGS,
                }
            )
        return frozenset()

    @property
    def powerful(self) -> bool:
        """Whether whoever holds it controls ai-os, so that a group with it is never
        filled automatically (new users, a sign-in provider's groups)."""
        return self in {
            Permission.ADMINISTER,
            Permission.MANAGE_USERS,
            Permission.MANAGE_CONNECTORS,
        }
