# ai-os: working on this repo

Read `README.md` for what ai-os is. This file holds the rules for changing it: how
work reaches `main`, the code conventions, and the security model.

## Structure

```
aios/            the service, Python. One folder per domain
web/             the web console, React and Vite. ai-os serves its build
runner/          aios-runner, the client that lets another computer run agents
builtin/         agents and skills that ship with every version
deploy/azure/    the Deploy to Azure template
docs/            guides that are too long for the README
examples/        examples to start from
tests/           pytest, laid out like aios/. Fakes are in tests/fakes/
```

Where to look inside `aios/`:

| Subject | Folders |
|---|---|
| Start-up and wiring | `__main__.py`, `bootstrap/` |
| Settings and the configuration repository | `config/`, `config_repo/` |
| Running an agent's turn | `engine/`, `admission/`, `conversations/`, `steering/`, `progress/` |
| What an agent can use | `tools/`, `connectors/`, `knowledge/`, `storages/`, `sandbox/`, `runners/` |
| Permission, rights and cost | `approvals/`, `users/`, `tokens/`, `budgets/`, `usage/`, `audit/` |
| Where messages come in and go out | `channels/` (one folder per channel), `messaging/` |
| Work that starts by itself | `triggers/`, `workflows/`, `goals/` |
| The console's API | `web/` |
| Persisted models | `entities/` |

Two pairs are easy to mix up: `storage/` is how ai-os keeps its own documents, while
`storages/` holds the file storages agents work with. `aios/web/` is the Python API,
while `web/` at the top is the console that calls it.

## Development workflow

`main` is protected on GitHub. Nobody pushes to it, not even an administrator: every
change reaches it through a pull request.

1. **Branch from an up-to-date `main`**, one branch per change:
   `git switch main && git pull && git switch -c <kind>/<short-name>`, with
   `<kind>` one of `feat`, `fix`, `docs`, `refactor`, `chore`
   (`feat/inbound-mail-telegram`).
2. **Commit on the branch** as often as useful and push it
   (`git push -u origin <branch>`). Pushing a branch publishes nothing: CI tests it,
   but images and releases come only from `main`.
   Before the pull request, the branch may be tried on an installation of one's own
   (see "Trying a branch before its pull request").
3. **Bump the version once per pull request**, on the branch, before it is merged
   (see "Versions" below), not on every push.
4. **Open the pull request against `main`**:
   `gh pr create --base main --title "Version X.Y.Z: <what changed>"`. The title is
   what lands on `main`, so it follows the existing history
   (`Version 2.37.0: owners choose where ai-os's notices go`).
5. **Ask before merging.** An agent never merges on its own: it asks whether the
   work is finished, and merges only on a yes. A green CI says the branch is sound,
   not that it is done.
6. **Merge when CI is green**: `test`, `azure-template`, `build` (both architectures,
   each on a native runner; amd64 scanned), `image` (on a pull request only that both
   built; nothing is pushed) and CodeQL. Merge with **squash**
   (`gh pr merge --squash`), so `main` keeps one commit per version.
7. **Delete the branch.** GitHub deletes the remote branch on merge; remove the local
   one too and go back to `main`:
   `git switch main && git pull && git branch -D <branch>` (`-D`, because a squash
   merge leaves the branch's own commits unmerged in git's eyes). A worktree made for
   the branch goes with it (`git worktree remove <path>`).
8. The push to `main` builds and pushes the image, then the `release` job tags
   `vX.Y.Z` and makes the GitHub release. Nothing else needs doing for a release; do
   not tag by hand.

When `main` moves while a pull request is open, rebase the branch on it
(`git pull --rebase origin main`), and if `main` now carries the same version, bump
again. Two pull requests must never release under one number: the second merge
would skip its release (`v$version is released already`) and its image would carry
the first one's version.

Dependabot's pull requests carry no version bump. Merging one updates `:latest` and
`:main` but makes no release; the next feature or fix releases it.

### Trying a branch before its pull request

An installation built from a clone of this repository (`docker compose up --build`)
builds whatever is checked out, so a branch can be tried on it before the pull
request is opened. Optional, and only on an installation one runs oneself:

1. **Back up first**: Settings → Backup, and note the configuration repository's
   head (`git -C <data>/config rev-parse HEAD`).
2. **Build from the branch itself**, never from a local merge into `main`: `main` is
   squash-merged on GitHub, so a local merge commit never matches `origin/main`
   (and has to go with `git reset --hard origin/main`), and merging two branches
   locally runs a combination CI never tested.
3. Try it, then push and open the pull request as above.
4. **After the merge, or when the branch is dropped, build from a clean `main`
   again** (`git switch main && git pull`): only then does the installation run a
   release.

What does not roll back with the code: data the branch wrote in a new shape
(restore the backup), and keys it added to `aios.yaml`. Config models are
`extra="forbid"`, so an older version refuses to start on a key it does not know:
revert that commit in `<data>/config` before building an older version. While
trying, the installation is live: real messages reach real people and triggers run.

### Versions

Semver: patch for a fix, minor for a feature, major for a breaking change. The
number lives in `pyproject.toml` and `web/package.json`; after changing both, run
`uv lock` and, in `web/`, `npm install --package-lock-only`, and commit all four
files together. The console and every backup show it.

### Before pushing

- `uv run pytest`, `uv run ruff check aios tests`, `uv run ruff format aios tests`.
- `cd web && npm ci && npm run build` when the console changed (typecheck and build).
- After a change to `deploy/azure/main.bicep`, run `deploy/azure/build.sh` and commit
  `azuredeploy.json` with it: the Deploy to Azure button loads the compiled file, and
  CI fails when the two differ.

### Working in this tree

- If the clone sits in a synced folder (Google Drive, Dropbox, iCloud), keep the venv
  and `node_modules` out of it: `export UV_PROJECT_ENVIRONMENT=~/.venvs/aios`, and
  build the web console from a copy (see `web/README.md`).
- `tests/fakes/world.py` builds the real core over in-memory storage with fakes at
  the edges; most tests start from it.
- An agent turn cannot be unit-tested without Claude. To try the real thing, run
  ai-os against a temp data dir with the web console in `auth: {mode: dev}` (see
  README).

## Code conventions (agreed, not optional)

- **One class per file**, file named after the class (`approval_service.py` holds
  `ApprovalService`). Enums, models, interfaces and exceptions too.
- **SOLID.** Classes take their dependencies through the constructor and depend on
  interfaces. Extending means adding a class plus a registration, not editing a
  working class.
- **Pydantic for every model**, never dataclasses. **`abc.ABC` only for behaviour
  contracts** that have swappable implementations.
- **Persisted models are entities** in `aios/entities/<subject>/`, including the value
  types and enums stored inside them. Transient models (requests, events, results,
  config) live in the domain folder that uses them.
- **Interfaces live in the domain that uses them** (`approvals/approval_presenter.py`).
  There is no global `interfaces/` folder. Platform code lives with its platform
  (`channels/slack/`), one folder per channel or sender type.
- **Dependency injection with `dependency-injector`**: one `DeclarativeContainer` per
  domain (`<domain>_container.py`), composed in `bootstrap/application_container.py`
  in dependency order. Business classes never touch a container.
- **Keep it simple.** Prefer the smallest design that works; no speculative layers.

## Security model (do not weaken by accident)

### The agent and its tools

- `allowed_tools` in `ClaudeOptionsFactory` stays **empty**. Anything listed there
  bypasses `can_use_tool`, and with it the approval policy. The SDK warns
  (`CanUseToolShadowedWarning`) when that happens; treat the warning as a bug.
  `skills="all"` is not used for the same reason.
- `strict_mcp_config=True` stays: otherwise the agent sees MCP connectors of whatever
  account runs it.
- Unknown tools are denied by `KnownToolsRule`. Built-in tools are opt-in via
  `agent.builtin_tools`, and never Bash: the process environment holds secrets.
- The file tools reach only `files.read_roots` / `files.write_roots`
  (`FileAccessRule` resolves symlinks and `..`, and refuses a search without a path).
  Never add `/data` or `/app` there. `FileRootGuard` refuses every root in
  `Settings.protected_dirs()`: the data dir, the configuration and storage roots
  (`AIOS_CONFIG_DIR`, `AIOS_STORAGES_DIR`, wherever they are), ai-os's code, the
  variable files and the CLI's home. A new root of ai-os's own goes there too.
- Each agent may use only the built-in tools, skills, connectors and connector tools
  it was granted (`AgentGrantRule`, fed by `AgentTracker` from the `SubagentStart`
  hook). A call whose agent cannot be named is denied. Agents are passed with
  `agents=`, never loaded from `.claude/agents`, so nothing slips past the catalog.

- A workbook an agent writes (`create_spreadsheet`) gets a formula only from a cell
  given as one, and only through `FormulaGuard` (nothing that fetches, calls or links
  out, no other file, no DDE); text starting with `=` is written as text. A workbook
  someone sends is read by `SpreadsheetReader` only (size checked unpacked,
  `defusedxml` in place), never opened any other way. Word and PowerPoint files go
  through `OfficeArchive` the same way (zip bomb check, `defusedxml`) and are read
  by `WordReader` and `SlidesReader`; a new document kind is one more
  `DocumentReader` in `DocumentReaders.standard`, nothing else.

- `run_python` runs scripts only in `PythonSandbox`: CPython built for WASI inside
  wasmtime, in ai-os's own process, never a subprocess, `exec` or Bash. Keep it so:
  a process of ai-os's user could read `/proc/<pid>/environ` and with it the
  secrets key. The script gets only its own folders (`/in`, `/job`, the standard
  library and packages read-only; `/out` and `/tmp` per run, removed after), a
  short fixed environment, no network (WASI has none), and is stopped on time and
  bytes written. Never preopen a folder of ai-os's, pass ai-os's environment, or
  add a host function to its linker. Connector data reaches it only through
  `ConnectorInputFetcher`, which decides every input with the approval policy as
  the agent's own call (grants, `deny`, `ask` put to the user) and reaches the
  connector through `ConnectorCatalog.server_config` for the turn's user. What it
  writes comes back only through `ScriptOutputs`: a workbook through
  `ScriptWorkbook` (`OfficeArchive`, no macros, external links or connections,
  every formula through `FormulaGuard`, written again and marked), markdown
  marked; nothing else.

### Approvals and permissions

- A granted connector tool is still subject to approvals; its write tools belong
  under `permissions` in aios.yaml as `ask` or `deny`.
- An agent's own `permissions` (`PermissionSettings`) override the global ones, never
  a global `deny` (tool) or `none` (collection), and are checked after its grants.
- The data tools (`DATA_TOOLS`) are every agent's. `DataAccessApprovalRule` decides
  per call from the agent's `data:<collection>` setting, and `CollectionAccessGuard`
  holds every call to the most any agent may get (`PermissionSettings.ceiling`).
- `allow` only skips the configurable questions (`ToolApprovalRule`, a code
  connector's manifest). The rules ai-os keeps itself (config changes, messages,
  webhooks, data access, a preflight's refusal) still decide, so `ToolApprovalRule`
  never returns allow. It comes last: the kept rules run before it (`KeptRule`), so
  an `ask` never replaces their refusal or their own approver; their yes still leaves
  the `ask`.
- Without `administer`, an agent's permissions only tighten (a tool to `ask` or
  `deny`, a collection to no more than the global setting), and tool settings change
  only on connectors the caller may grant (`AgentEditScope`).
- Rights come from `Authorizer` in three ways; pick deliberately:
  - `permissions_of` / `has`: **active** now, the powerful rights (`Permission.powerful`:
    administer, manage_people, manage_connectors, manage_sync) only while activated
    (`RightActivations`, `right-activations`). For what a person does: the console
    (`WebAuth`), answering an approval on any channel (`ApproverJudge`).
  - `eligible_of` / `has_eligible`: everything their groups give. For what was set up
    and lives on: audiences (`PermissionAudience`), a standing rule's author, the
    configurator's "could you approve this" (`ConfigChangeChecks`), who still could
    administer.
  - `standing_of` / `token_rights`: never a powerful right. Tokens, and so MCP's offer.
  Agents, triggers and workflows never get an activated right. Families
  (`PermissionFamilies`, prefix `<right>_`) are listed on purpose; a test refuses an
  unlisted one.
- Who may answer an approval is decided only by `ApproverJudge`. A tool question
  (`approve`) by its requester (`Approval.requester_id`) with `approve_own`, anyone
  sharing a team with them now with `approve_team`, or an active administrator;
  without a requester only an administrator. Any other right by holding it, or an
  `ApproverCheck`: a `ChangeApprover` per kind of change lets whoever could make that
  change themselves approve it (agents, skills, connectors, `data:triggers`). Answers,
  standing rules and "approve all" all go through it; never add a second check
  beside it. Every caller of `ApprovalService.request` passes the requester it
  already has; a visitor is never one.
- Who is in a team with an `approve_team` holder, and that holder's teams, change
  only with administer (`TeamGuard`); `guarded` rights (powerful, approve,
  approve_team) only by an administrator.
- A standing rule ("allow from now on", `AllowRule` in `approval-rules/`) is
  checked inside the policy by `LiftableRule`, which wraps only the configurable
  questions (`ToolApprovalRule`, `CodeConnectorApprovalRule`, `HostAccessRule`)
  and the kept rules whose category has an `allow` of its own (`RunAgentApprovalRule`,
  `RunWorkflowApprovalRule`, inside their `KeptRule`). It returns None, never ALLOW,
  so the rules after it still decide. Wrap nothing else: the questions ai-os always
  asks must never be skipped or offered. The wrapped singletons are shared by the
  main, MCP and workflow policies; keep it so.
- `AllowRules.covering` first checks the call's user is within the rule's reach
  (`AllowRule.covers`: person, team, everyone), then re-judges the rule's author
  against the very question for that person on every call
  (`ApproverJudge.may_approve`, eligible rights), so a rule reaches no further than
  its author could answer and stops when they lose the right, the team or are
  removed. Never in a visitor's chat. Removing one only asks again, so the person or
  team members it covers may remove it too; one for everyone only its author or an
  administrator. A rule is made only from the approval's own `call` (set by
  `LiftableRule`), never from what a request says (`AllowRuleWriter.refusal`).
  `approval-rules`, `approval-batches` and `right-activations` stay `AgentAccess.NONE`.
- "Approve all" answers each approval through `ApprovalService.answer`, so each is
  judged and audited on its own, and takes only plain tool questions (`Batchable`):
  never a configuration change, a skill proposal, an agent's own question or one
  asked with another right.
- A standing rule keeps digests of the arguments, never values
  (`ArgumentDigest`): the configuration repository keeps its history. Lists show
  others only the argument names. A question asked because something failed (a
  code connector's check) is `liftable=False`: no rule skips it.
- Every answer is in the audit trail (`ApprovalAudit`) as its answerer, wherever they
  answered (`AsAuthor`); a standing rule's commit is authored the same way.

### Configuration

- Configuration (agents, skills, connectors, triggers, webhooks) is the git
  repository `<data>/config` (`GitDocumentStore`). Never put a secret into it:
  connector configs carry `${VAR}`, and git history keeps whatever was committed.
  Runtime fields (`last_fired_at`) stay out of it, or every trigger run is a commit.
- The `agents`, `skills` and `connectors` collections are `AgentAccess.NONE` and
  deliberately not configurable (`ConfigurableCollections`), so no
  `data:<name>` permission opens them: an agent that could write them could grant
  itself anything. The only way in is the `config_*` tools, which
  `ConfigChangeApprovalRule` keeps to the fixed `ai-os-configurator` agent, whatever
  an agent was granted, and which ask an administrator before every save or delete.
  Never relax either half.
- `propose_skill` is the one other way an agent reaches skills, and it writes
  nothing: it stores a proposal (`skill-proposals`, `AgentAccess.NONE`, so no agent
  can approve its own) and a detached approval for `administer`. Only
  `SkillProposalApplier` writes, on that yes, as ai-os, and only if neither the skill
  nor the agents changed since. Keep `ProposalScreen` in front of every proposal
  (refuse, never strip), and the agent's name from its permit (`ToolContext.agent`),
  never from the tool's input.
- The audit trail (`<data>/audit.jsonl`, `AuditedDocumentStore`) records field names,
  and old and new values only where `AuditPolicy.show_values` is set. Never set that
  on a collection that can hold a secret (variables, tokens, remotes). Configuration
  in the git repository is not audited twice: `ConfigHistory` reads its commits into
  the same feed.

### Connectors and secrets

- A code connector (`<config>/code/<name>/`) runs in its own process through
  `CodeConnectorLauncher`, which drops every environment variable its manifest does
  not declare: never start one any other way, and never import its code into ai-os.
  Agents must never be able to write that folder. Code connectors belong to the
  installation; none is loaded from ai-os itself.
  `examples/code-connectors/hello-world` is the SDK example and the tests run
  against it, so keep it complete and working.
- A `per_user` connector carries only the turn user's own sign-in
  (`ConnectorTokens.for_turn`); without one it is left out of the turn, and the
  shared account is used only with `shared_fallback`. Never hand one user's token to
  another user's turn, and never send a token, or another user's sign-in, to the
  console. Tokens are encrypted at rest; only `ConnectorTokens` reads or writes them.
- Every connector save from the console or a `config_*` tool goes through
  `SecretExtractor`, so no literal secret reaches the configuration repository. Keep
  it in front of any new way of writing a connector.
- `${NAME}` in a connector or webhook never reads ai-os's own secrets (`RESERVED` in
  `variable_resolver.py`: the secrets key, the config remote's credentials, Claude's
  and the channels' tokens). `VariableResolver.value_of` is for ai-os itself,
  `shared_value_of` for whatever it hands on.
- The Store (`aios/store/`) installs only through the same paths as the console:
  agents and skills through their catalogs, connectors through `SecretExtractor`, and
  never over an item that exists unless the administrator asked to replace it
  (Update, or `store_updates.mode: update` for the scheduled check, `StoreUpdateWatch`
  through the same `StoreUpdater`). A code connector from a source, or a connector
  with a `command` (`StorePlan.runs_program`), is installed only with `trust_code`;
  keep that confirmation, it is a third-party program running on the server. The
  scheduled check gives it only with `include_code`, never by default.

### Runners

- A runner (`aios/runners/`, client in `runner/`) runs only the Claude CLI; the SDK
  client, `can_use_tool` and ai-os's tools stay here (`RemoteCliTransport`). Keep it
  that way: no decision is ever made on a runner.
- A turn there keeps its subagents only with `sandbox` access (they would share its
  scope) and loses every connector config (`RunnerHostRun.adapt`). The agent's own
  connectors run here and reach it only through `ConnectorRelay`, so no secret or
  sign-in leaves ai-os. It gets Bash only from `HostScope`, and its file paths are
  resolved on the runner before `HostAccessRule` checks them.
- The Claude credentials go only sealed to the runner's key (`CredentialSealer`).
- The CLI there is untrusted: an ai-os tool or relayed connector call from it runs
  only with the permit `can_use_tool` granted for that tool and input
  (`ToolPermits`), since the SDK would otherwise run whatever `mcp_message` it sends.
- Who may use a runner is its owner or, if shared, `available_to` (none:
  administrators). `runs_on` and `host_access` are for administrators only
  (`AgentEditScope`).
- A runner's settings are configuration (`runners/<name>.yaml`); its key is a
  runtime field kept in the data dir (`GitDocumentStore` `runtime_fields`), and the
  same name in a file is ignored. Its join token and its own token are `ApiTokens`
  (`RunnerJoin`), bound to the runner and ended when it is removed.
- A runner with `overflow` takes turns of agents without `runs_on` when ai-os has no
  slot after `agent.overflow_after_seconds` (`AdmittingAgentEngine`), for the users
  it is open to, always as `sandbox` with no shared folders and no Bash. A
  conversation's next turn tries the place of its last one first (`last_host`).
- A session's CLI transcript is kept in ai-os (`SessionFiles`, the CLI's own folder
  for `/app`): a turn on a runner takes it along and brings it back afterwards, so
  the next turn resumes it on any computer. One that cannot come back is dropped
  here, never resumed behind. A session that cannot be resumed starts anew from the
  recorded messages (`ConversationHistory`), which depends on no agent program.

### Users, groups and rights

- Who may chat, approve or be messaged is decided from users and their groups in
  code (`Authorizer`), never by a prompt. `administer` brings the managing rights
  (`Permission.implied`); each console area checks its own right, not `administer`.
- Who may use an agent or connector is `available_to`, decided by `Audience`
  (`PermissionAudience`): administrators always, no list means administrators only.
  Keep all three checks: the main agent, the subagents and connectors of a turn
  (`ClaudeOptionsFactory`, `AgentDefinitionsBuilder`), and per tool call
  (`AgentGrantRule`). The orchestrator is everyone's; what it may hand work to is
  not. Never let a missing list mean everyone. Lists name groups and teams only (and
  the built-in `everyone`), never single people; rights come only from groups.
- A team (`Team`, `User.team_ids`) gives no right: it is who shares memories and
  conversations, and only `manage_teams` manages it. A message to a team
  (`send_message`, `MessageRecipients`) goes to each member and is asked once unless
  every one of them has `trusted_recipient`. A trigger's run is shared only with a
  team its user is in (`TriggerRunner`), since it speaks with that user's rights.
- A right that manages something must not reach further than its holder. Without
  `administer`:
  - `manage_agents` goes through `AgentEditScope`: no fixed agents, only the
    built-in tools `agent.manager_builtin_tools` names (never Bash), of ai-os's own tools those the console ticks (`aios_tools`) one by one,
    only connectors available to the caller, only their own groups,
    their own teams or `everyone`. An agent available to the caller and not fixed is
    theirs to edit, prompt included (`may_edit`): what an administrator granted
    stays, and only what the edit adds or loosens is checked (`refusal`). A skill
    likewise, if every agent using it is. Deleting an agent, or a skill one uses,
    needs an agent they could have made themselves (`may_change`). Widening an agent's audience checks
    the whole agent as if new, and removing a permission counts like changing it.
    Restoring an agent's history stays with administrators, since it would skip
    that check.
  - `manage_triggers` covers only triggers whose `user_id` is the caller (a run acts
    with its user's rights).
  - `manage_workflows` changes or deletes only a workflow available to the caller
    whose agents and workflows are too (a run acts as whoever starts it), and a
    tested step's answer is its tester's own.
  - `manage_connectors` (which took over `manage_variables`) never sets the
    variables ai-os reads for itself (`SettingsVariables`: `RESERVED`, Claude, the
    channels, transcription, SSO secrets, every `AIOS_` name), which are for
    administrators like their settings pages.
  - `manage_people` never creates, changes or deletes a group that grants a
    powerful right, nor a user in one, before or after the change
    (`SettingsRoutes._may_change_*`); an agent's write touching either is asked of
    an administrator (`DataAccessApprovalRule`). A user's `team_ids` change only
    with `manage_teams`.
  - `manage_knowledge` handles only collections whose sources are all storages
    available to the caller (`KnowledgeRoutes._may_handle`); path sources and the
    knowledge settings stay with administrators.
  - Webhooks stay with administrators: a destination's headers can name any
    Variable, so managing them reveals every secret.
- Renaming a right: map the old name in `permission.RENAMED` (read by
  `Permission._missing_`) and let `PermissionNamesMigration` write groups back.
  - Memories are one's own; a team's are its members' (an agent's write to one is
    asked like a shared one); those shared with everyone need
    `manage_shared_memories`.
  - A conversation shared with a team (`Conversation.team_ids`) is read by its
    members; only a participant shares it, only with their own teams, and only a
    participant deletes it.
- Goals (`aios/goals/`): who sees and changes one is decided only by `GoalAccess`
  (owner, team members, maker; `view_goals`, `manage_goals`), for the console and the
  goal tools alike, and whom a new goal may belong to only by `GoalOwnerCheck`, which
  follows the rights of messaging them (`MessageRecipients`, `trusted_recipient`).
  In the console a goal that would be asked is given unasked only with `manage_goals`,
  or with `approve` to people sharing a team with the caller (`GoalRoutes._may_decide`).
  `goals` stays `AgentAccess.NONE`, so no data tool goes around either. Making a goal
  and ending one from a turn are asked (`GoalApprovalRule`); the turn's user may
  answer only questions naming them in `ApprovalChange.document["asked_of"]`, set by
  that rule from `ToolCall.user`, never from the tool's input
  (`GoalApproverCheck`). Every write goes through `GoalBook`. Follow-ups run only
  through the trigger loop's `FollowUpSource` as quiet trigger runs, so budgets, the
  quiet verdict and the records apply unchanged; never give them a scheduler of
  their own.
- Memory consolidation (`aios/consolidation/`) changes memories only through
  `ConsolidationApplier`, and only as `ConsolidationDecider` and
  `ConsolidationApprovers` allow: a user's own when they opted in
  (`User.memory_auto_apply`) or confirmed it themselves, a team's or everyone's
  only with `manage_shared_memories`. Its turn uses no tool
  (`ConsolidationRunRule`, first in the policy); keep it so, or its writes would
  skip the secret check (`SecretScanner`), the kept versions and the audit trail.
  A pass reads only what its user's turns may see (`ConsolidationInput`), with
  credentials redacted, and `memory-consolidations` and `memory-versions` stay
  `AgentAccess.NONE`.
- `manage_connectors` is as good as `administer` (a connector runs programs and reads
  secrets): keep it `powerful`.
- `create_users` (`NewUserMaker`, for SSO per provider and behind a login proxy
  through `NewUserPolicy`) needs `domains` (or, for SSO, a Microsoft tenant of one's
  own), never puts anyone in a group with a `Permission.powerful` right (administer,
  manage users, manage connectors), and never makes a second user for an address
  someone already has. `group_map` (`GroupSync`) touches only the groups the map
  names and never fills such a group either.

### Web console

- Single sign-on (`SsoLogin`) signs in only the user whose `web` address is the one
  in an ID token it checked itself (signature, issuer, audience, nonce), never by
  name or alias, and only after the state cookie matches. Keep Microsoft's `common`
  and `organizations` tenants refused and Google's `email_verified` required: there,
  an address is not checked by anyone ai-os trusts.
- The console has no default login: without `web.auth` ai-os stops at start
  (`LoginMissing`); a brand new data dir gets `logins: [password]` written
  (`ConfigRepoBootstrap`). Never fall back to `pick`. The own logins (`password`,
  `code`, `sso`) combine in `logins` (`ConsoleLogins`); `pick`, `dev` and the proxies
  never do. A session or embed token counts only while its own login is still
  offered and its stamp holds (`ConsoleLogins.holds`).
- The second step after a password (`password.second_factor`, default
  `totp_or_chat`) or, optionally, a single sign-on (`sso.second_factor`, default
  `none`; the callback hands the ticket to the login page) is `SecondStep`, one
  for both, and a ticket finishes only for the login it came from. It passes only
  with a code checked here: the app's
  (`WebTotps`, secret encrypted with the secrets key, each step once), a recovery code
  (hashed, used up) or a chat code (`SignInCodes`). A right password alone never
  clears the throttle while a second step is due; wrong codes count with wrong
  passwords. Replacing or removing one's own app needs a code from it
  (`TotpRoutes`); someone else's only goes with the rights that set their password.
- A passkey (`PasskeyLogin`, `WebPasskeys`) signs in only after WebAuthn checked
  the answer itself: the challenge ai-os made (random, once, minutes), the origin
  and host of `web.public_url`, user verification required, the stored public
  key and its counter, and the user handle (the user's id, never an address).
  Only public keys are stored. Adding one tells the user on their chat
  (`PasskeyRoutes`); removing one changes the stamp and ends passkey sessions.
- Console sessions (`WebSessions`) live on the server; the cookie holds a random
  token and only its SHA-256 is stored. Never store the token, and keep the places
  that end sessions: sign-out, a new password, a deleted user. Over https only the
  `__Host-` cookie counts (`WebSessions.token_of`), never the plain name a sibling
  host could set. The cookie is for the console's browsers only.
- Everything else that signs in (a program on `/api/`, a trigger's webhook, a runner,
  an embedded chat's frame) sends a bearer token from `ApiTokens`: one store, hashes only, one format
  (`TokenFormat`: `aios_<kind>_…` with a checksum). Read a token only for its own
  kind (`ApiTokens.read`), and check what it is bound to (`subject`, the user, a
  login's stamp) where it is taken (`TriggerWebhookTokens`, `RunnerJoin`,
  `EmbedAuth`). Whatever deletes a trigger, runner, embedded chat or user ends its
  tokens, so a new one of that name never inherits them. Never send a token or its
  hash to the console: only `ApiTokens.public_id`.
- An API token (`TokenKind.API`, decided in `WebAuth`) carries `Authorizer.token_rights`:
  never a `Permission.powerful` right, nor what only those imply. Keep it so, and keep
  a bearer header deciding alone (no fallback to the cookie), read-only tokens to GET,
  and token making and revoking (`TokenRoutes`) to the console's own sign-in
  (`WebCaller.token_id` is None).
- `/mcp` (`McpRoutes`, tools in `McpTools`) takes only an MCP token (`TokenKind.MCP`),
  never the console's cookie, so no page in a browser can drive it, and an MCP token
  opens nothing else. Its caller carries `token_rights` like an API token. A turn runs
  through `TurnAsker` as a web conversation of that user, so grants, approvals and
  budgets apply unchanged; never run a turn there any other way, and never let a tool
  reach a conversation the user may not read (`Conversation.readable_by`). It needs
  the `mcp` right on every request, and an MCP token is made only with it.
- A connector tool called directly over MCP (`McpConnectorTools`) is decided by its
  own policy, as an agent's call less the agent: `McpConnectorRule` (offered by one
  of the user's groups, `Group.mcp_tools` through `McpOffer`, connector on and
  available to the user) in place of the grants,
  then `DenyListRule`, `CodeConnectorApprovalRule` and `ToolApprovalRule`; an `ask`
  is put to the user (`ApprovalService.request`) and waited for. It reaches the
  connector only through `ConnectorCatalog.server_config` for that user, so a
  `per_user` connector carries only their own sign-in. ai-os's own tools are never
  offered there.
- Every response gets `SecurityHeaders` (CSP with `script-src 'self'`, no framing,
  HSTS over https). Keep the console free of inline scripts; a page that needs more
  (the API docs) sets its own CSP, never a looser global one.
  `style-src 'unsafe-inline'` is a deliberate exception (libraries add `<style>`
  elements at run time, see `security_headers.py`); never extend it to scripts.
- A member learns no more people than they share a team with: `/api/teams` gives
  member ids only to `manage_teams`, `/api/goals` offers other users as owners only
  within the caller's teams (all with `manage_goals`), and `/api/memories` names a
  memory's writer only to a teammate and lists other users only to an administrator.
- `RateLimiter` runs before auth (per address: login routes, webhooks) and after it
  (per user). A client address comes from a proxy header only via `ClientAddress`
  and `web.trusted_proxies`; never read those headers directly.

### Embedded chats (`aios/web/embed/`)

- `/embed/<id>/…` is decided by `EmbedAuth` from a bearer token only, never a cookie,
  and only for a token of `TokenKind.EMBED` made for that very embed
  (`ApiToken.subject`). Such a token is no console session at all, so it never opens
  the console. Every request checks `EmbedAccess` again (the embed's and the agent's
  `available_to`).
- A token comes only from `EmbedHandoffs`, confirmed by a signed-in console user who
  types the frame's code (never shown by the console); keep its secret, its code and
  its short life.
- Only `EmbedPageRoutes` loosens `frame-ancestors`, to the embed's
  `allowed_origins`; never widen the global CSP. `/embed/<id>/info` is the only route
  that answers CORS, only to the embed's own `allowed_origins` and never with
  credentials. It is open to anyone, so it never carries `allowed_origins`;
  the frame takes page metadata only from `window.parent`, which `frame-ancestors`
  already limits to those sites.
- The page's metadata goes through `EmbedContextReader` (declared fields, schema,
  size) and reaches the agent as data (`ContextPromptSection`).
- The orchestrator and the configurator are never an embed's agent (refused on save,
  whatever the console offers), and `embeds` stays `AgentAccess.NONE`.
- An anonymous embed's visitors are its `guest_user` (`GUEST_MODE` tokens, account
  `embed:<id>` from `GuestAccounts`), who may hold no right but chat and voice
  (`EmbedAccess.guest_problem`, checked on save and every request). A visitor sees
  only conversations whose `context.visitor` is their token, such turns get no
  memories, and `VisitorApprovalPolicy` refuses whatever would be asked (and
  `ask_human`). Keep all four.

### Knowledge collections (`aios/knowledge/`)

- Which agent may search which collection for whom is decided in code, in one place
  (`KnowledgeAccess`): the collection's own `agents` and `available_to` (none:
  administrators only), and in an embedded chat bound to collections only those.
  Keep all three checks: what a subagent sees and is told (`AgentDefinitionsBuilder`,
  `KnowledgePromptSection`), per call (`KnowledgeAccessApprovalRule`, which allows
  and never asks, so visitors work), and the tool's own check of the user and the
  embed (`KnowledgeSearchTool.run`, since a tool cannot tell its agent).
  `knowledge_search` is never granted as a tool (`KNOWLEDGE_TOOLS`).
- `knowledge` is `AgentAccess.NONE` and not configurable: an agent that could write
  a collection could grant itself documents.
- Passages reach the agent only through `DataFence`, under a label built by
  `CitationLabel`, which strips what could close or leave the label (line breaks,
  backticks, brackets, quotes): file and folder names are attacker-chosen too.
- A path source is refused like a file root (`FileRootGuard`: never the data dir,
  ai-os's code or a system folder) on save and on every run, and symbolic links in
  it are not followed. A storage source reads only inside the storage (`StorageLocator`).
- A collection reading storages is searched only for a user who may read each of them
  (`KnowledgeAccess._storages_readable`, on every search), and its `available_to` may
  not be wider than the storage's readers (checked on save): it must never show what a
  storage keeps from someone.
- The index is derived data: it stays out of backups (`LEFT_OUT_FILES`) and is made
  again; the storages' files are backed up. An external embedding service is used only when
  an administrator chose it: an OpenAI key in place never switches the provider.
- Re-ranking (`ClaudeReranker`) sends passages to Claude fenced as data and reads
  only passage numbers back (`RerankReply`), keeping every passage; keep it that
  way, so text in a document can reorder passages but never reach the agent as
  Claude's words. Its cost goes to the turn through `ServiceCharges`.

### Storages (`aios/storages/`)

- Who may do what in which storage is decided in one place (`StorageAccess`): people
  read with `available_to` and change with `writers` too (none: administrators
  only); an agent reaches as far as the storage's `agents` says, capped by the user it
  works for (`write` becomes `read` for a user who may not change the storage, `none`
  for one who may not read it), and nothing in an embedded chat. Keep the three
  checks: what a subagent sees and is told (`AgentDefinitionsBuilder`,
  `StoragePromptSection`), per call (`StorageAccessApprovalRule`: reads allow, `write`
  saves allow, `ask` saves ask, deletes always ask), and the tools' own check of the
  user and the embed (`StorageToolBase.storage_of`). The file tools are never granted as
  tools (`FILE_TOOLS`).
- `storages` is `AgentAccess.NONE` and not configurable: an agent that could write a
  storage could grant itself the files.
- Every path goes through `StoragePath` (safe segments, no `..`, no leading dot, at
  most eight folders) and `StorageLocator` (no symbolic link on the way, resolved
  inside the storage). Files are served with `nosniff`, HTML under the artifact
  sandbox (`HTML_CSP`), anything not a picture or text as an attachment; never SVG
  inline.
- What a file says reaches an agent only through `DataFence`, with the path cleaned
  of line breaks and backticks in the label.
- An artifact is copied into a storage only from a conversation the user may read
  (`ReadableArtifacts`), whether a person or an agent asks.
- What an agent saves is marked AI-generated in the file where the kind allows it
  (`StorageWriteContent`) and in its metadata (`StorageFileMeta.ai_generated`), which the
  download's `X-AI-Generated` carries.

### Storage sync (`aios/storages/sync/`)

- A sync reads with one user's own connector sign-in into a storage others read, so
  only `manage_sync` (powerful: only while activated) makes or changes a sync trigger,
  choosing whose sign-in (`TriggerRoutes._check_sync`, `_may_touch`), and that person
  is told when someone else chose them (`_tell_sync_user`). The run checks no right
  (`StorageSync`): the choice was made when it was set up.
- Only a connector that signs in with the service itself and does not ask only for
  scopes that cannot read its files qualifies (`ConnectorTokenSource.problem`: the
  `oauth.token_endpoint` host is the provider's, `SyncProvider.reads_with` the
  `scopes`; one naming no scopes is taken at its word, its service decides). The editors take the connector from the folder's address
  (`/api/storages/sync-check`), never from a list of every connector.
- The token goes only to the provider's own host (`ProviderHttp`, pinned to the base
  it was made with); next-page links elsewhere are refused, and a redirect (Graph's
  signed download address) is followed without the token. Keep it that way.
- A synced storage is read-only for people and agents (`StorageAccess.can_write`,
  `agent_access`, `refusal`); only `StorageSync` writes there, through `StorageFiles`,
  with `StorageAuthor.synced_from`, which keeps no versions. SharePoint permissions are
  not copied: the storage's `available_to` is the boundary.

### Steering (`aios/steering/`)

- A message sent during a turn goes into it only from the user that turn acts for
  (`SteeringInbox.offer`), so one person's words never run with another's rights
  or sign-ins. Only turns started by a person's message take messages
  (`TurnRequest.steerable`, set by `Gateway.handle` alone): never a trigger's, a
  workflow step's, an MCP `ask` or a continuation. Mail never steers
  (`InboundMessage.steers=False`).
- The text reaches the model only through `SteeringNote`, marked as the user's
  message, its tag stripped from the text. Keep both: an unmarked message, or one
  that can close its mark, reads like an instruction from elsewhere.
- A message is taken (`SteeringHook`) or withdrawn (`Gateway._converse`) exactly
  once, with no `await` between check and change. Never write it to the CLI with
  `client.query()` mid-turn: a message arriving as the turn ends would be answered
  in a turn ai-os never reads, or twice.

### Received mail (`aios/channels/mail/`)

- `/hooks/mail/resend` takes only a call Resend signed (`SvixSignature`, fresh, each
  delivery once), and the mail itself is fetched from Resend's API, never taken from
  that body.
- A sender counts only through `MailSenderCheck`: one From address, the receiving
  server's `authentication` passing `mail.require`, and a user with that `mail`
  account and the chat right. A header in the mail is never believed.
- Nothing is ever sent to a sender not taken, nor to automatic mail
  (`MailLoopGuard`); they are held (`MailHold`) or dropped.
- `MailRouter` decides by recipient and subject only, never the text, and only
  routes the run's user may use.
- What the sender wrote now is the request; the rest goes through `DataFence`
  (`MailTurnComposer`), and a stranger's own words too.
- Mail sets `InboundMessage.answers_approvals=False`: only `MailApprovalReplies` may
  answer an approval by mail, with all six of its checks (secret address, the
  approval mail's Message-ID, DKIM and DMARC, its recipient, exactly one answer,
  unused).
- The mail channel is not a `ThreadStarter`, so nothing opens a conversation by mail
  by itself. A PDF someone sent is an artifact marked `from_person`: served only as a
  download, never as AI made. Keep all of it.

### Telegram (`aios/channels/telegram/`)

- A sender is the numeric user id, never the @username (`TelegramUpdateReader`),
  which its owner can change.
- The bot token is in every Bot API URL, so nothing logs a URL or a raw aiohttp error
  from there: `TelegramBotApi.redact` first.
