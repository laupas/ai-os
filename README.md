# ai-os

A self-hosted personal assistant: chat channels in, Claude agents in the middle,
messages out, with a human in the loop for anything that matters. Configured from a
web console; its whole configuration is a git repository.

```
channel (web, Slack, Teams) ──► Gateway ──► Engine (Claude Agent SDK) ──► orchestrator
        ▲     │ progress / approvals               │                 └► agents
        └─────┘                                    ├► skills
                                                   ├► connectors (MCP servers)
                                                   └► ai-os tools (in-process MCP server "aios")
                                                        send_message ─► policy ─► approval ─► Signal / mail / Teams
                                                        send_webhook ─► policy ─► approval ─► webhook destinations
                                                        data_*       ─► policy ─► approval ─► storage
```

- **Channels** are where people talk to ai-os: the web console (typed or spoken),
  Slack, Microsoft Teams, Telegram and mail. A conversation can live on several at once.
- **Senders** deliver messages to people elsewhere: Signal, mail (through Resend),
  and Teams (into the person's own chat with the bot).
- **Webhooks** post to named destinations (an n8n flow, Home Assistant, a chat's
  incoming webhook), each with its own URL, headers and body template.
- **Agents** do the work: an orchestrator answers every turn and delegates to the
  others. Each agent may use only the tools, skills and connectors it was granted,
  enforced in code.
- **Connectors** are MCP servers (Google Calendar, Gmail, Homey, anything MCP), set up
  and signed in to from the console.
- **Approvals** are enforced in code: every tool call passes the approval policy
  through the SDK's `can_use_tool`; nothing is pre-allowed.
- **Users and groups** decide who may chat, who may approve, and who can be messaged
  without asking.
- **Triggers** run stored prompts on cron times, once, or when a program calls
  the trigger's webhook, as a user, opening the conversation wherever that user
  can be reached.
- **Goals** are objectives that take days ("find a plumber and book a date before
  Friday"): a board in the console, a log linking the conversations, triggers and
  workflow runs involved, and [follow-ups](#goals) that check by themselves once what
  a goal waits for was expected.
- **Memories** keep what a user asked to remember. Each belongs to one user, whose
  turns alone see it, to a [team](#teams), or is shared with every user; agents save
  shared and team ones only with approval. Shared and team preferences and the
  user's own go into the system prompt. A scheduled
  [consolidation](#memory-consolidation) proposes what to keep from recent
  conversations, merges duplicates and drops what is outdated, never without consent.
- **Teams** are people who work together: they share memories, conversations,
  trigger runs, and the agents and connectors made available to the team. A team
  gives no right; rights come only from groups.
- **Voice**: voice notes on Slack and Teams, the console's voice mode and the chat's
  microphone (which dictates into the message box) are transcribed and handled like
  typed messages, for people with the `voice` permission. Settings → Voice chooses who
  transcribes: a Whisper model inside ai-os (default `small`; downloaded into the data
  dir from that page, never part of the image), OpenAI, or Azure OpenAI.
- **Images**: pictures sent in Slack, Teams or the web chat (pasted, dropped or
  picked) go to the agent with the message. ai-os checks each one, turns it upright,
  scales it to at most 1568 px and drops its metadata (GPS and the like) before the
  agent sees it, keeps it with the conversation (`<data>/images`, deleted with it)
  and shows it in the chat. At most 10 per message. Slack needs the `files:read`
  scope, as for voice notes.
- **Documents**: PDFs, Excel workbooks (.xlsx), Word documents (.docx),
  PowerPoint presentations (.pptx) and text files of any kind (CSV, code, YAML,
  JSON, notes, a `Dockerfile`) sent in the web chat (dropped anywhere on the page,
  pasted or picked with the clip), by Telegram or by mail go to the agent with the
  message, up to 32 MB each and 10 per message. ai-os looks at the bytes, not the
  name (a text file is one that holds UTF-8 or UTF-16 and no binary; it keeps its
  own name, `config.yaml`): a PDF the agent reads as itself, everything else as
  text of at most 300,000 characters, marked as data and not instructions. A
  workbook sheet by sheet with row numbers and column letters (formulas as the
  values Excel saved); a Word document with its headings, lists, tables and
  comments (tracked deletions left out); a presentation slide by slide in the
  order shown, with the speaker notes; a CSV as it is (UTF-8, UTF-16 or
  Windows-1252). Old binary Office files (.doc, .xls, .ppt) are not read. All are
  kept with the conversation as a card, download only; opening the card shows a
  preview the server makes of it (a workbook or CSV as tables, a Word or
  PowerPoint file as its outline, a text file as itself; none for a PDF). Agents write workbooks with
  `create_spreadsheet`.
- **Audit**: every settings change, and every commit to the configuration, in one
  feed; logs and a health page for the running instance.

## Quick start (Docker)

You need Docker, and either an Anthropic API key or a Claude subscription.

```sh
mkdir ai-os && cd ai-os
curl -fsSLo docker-compose.yml https://raw.githubusercontent.com/laupas/ai-os/main/docker-compose.example.yml
echo "AIOS_SECRETS_KEY=$(openssl rand -base64 48)" > .env
docker compose up -d
```

The third line creates the **secrets key**, which ai-os requires: it encrypts the
secrets ai-os stores and stays out of the data folder (see [Secrets key](#secrets-key)).
Save it in your password manager; without it the stored secrets cannot be read.

Open http://localhost:8080 and sign in as "Owner": an empty ai-os starts with that
one user and the password login, and logs the owner's first password once
(`docker compose logs ai-os | grep "first password"`), unless `AIOS_OWNER_PASSWORD`
gave one. After the password it asks you to set up an authenticator app and shows
ten recovery codes. Then set up the rest in the console:

1. **Settings → Claude**: the subscription token or API key (see **Claude** below).
2. **Settings → Users**: your name, and your accounts on Slack, Teams, Signal or mail.
3. Channels as you need them, and agents and connectors (Google, Playwright, GitHub, ...)
   from the **Store** page.

Everything lives in `./data`, next to the compose file. To build the image yourself,
run without Docker, or deploy to Azure, see [Running and deploying](#running-and-deploying).

**A login is required.** A new installation gets `web.auth.logins: [password]`
written for it; an `aios.yaml` without `web.auth` stops ai-os at start rather than
let anyone in. Add single sign-on or chat codes beside the password, or put a login
proxy in front, under Settings → Login (see [Web console and login](#web-console-and-login)).
The compose file publishes the port on loopback only, all the same.

**Other settings** from the environment (channel tokens and the rest) go into the
same `.env`: see [`.env.example`](.env.example), and uncomment `env_file: .env` in
the compose file.

**To set things up front** instead of in the console (the owner, channels, the
login), copy [`aios.example.yaml`](aios.example.yaml) to `data/config.yaml` before
the first start. Where you cannot put a file there first (a cloud template), the
same YAML in `AIOS_INITIAL_CONFIG` is written there on the first start, and
`AIOS_OWNER_PASSWORD` gives the owner a first password for the password login
(only while nobody has one).

**Claude**: ai-os runs Claude through the Claude Agent SDK, so it signs in the way
Claude Code does: with a Claude subscription (a token from `claude setup-token`,
`CLAUDE_CODE_OAUTH_TOKEN`, the default) or an Anthropic API key (`ANTHROPIC_API_KEY`,
recommended for a server). Pick one and paste the token or key on the console's
Settings, Claude tab: the choice is `agent.auth` in `aios.yaml` and applies after a
restart, the value is stored as a secret Variable and applies to the next turn. The
process environment is the fallback, so it can also come from `.env`. Only the chosen
one reaches the CLI, and Health shows which is in use and where it came from. Check
Anthropic's terms for the kind of use you have in mind.

## Running and deploying

Every way below runs the same ai-os: one process, one instance, the console on port
8080. Never run two instances on the same data, and never two connected to the same
Slack or Teams app: they would split the messages between them.

### Where the data is

Three folders, and by default the second and third are inside the first:

| Folder | Setting | Holds |
| --- | --- | --- |
| `/data` | `AIOS_DATA_DIR` | Runtime state: users, conversations, memories, approvals, sign-ins, the audit trail, knowledge indexes, artifacts, the Claude CLI's transcripts, logs, downloaded models |
| `<data>/config` | `AIOS_CONFIG_DIR` | The configuration repository (git): `aios.yaml`, agents, skills, connectors, triggers, storages, knowledge collections |
| `<data>/storages` | `AIOS_STORAGES_DIR` | The storages' files, their earlier versions and what a sync mirrored |

Set `AIOS_CONFIG_DIR` or `AIOS_STORAGES_DIR` to give one a folder (a disk, a share)
of its own. Storages are what grows, so they are the usual one to put on a bigger
disk. Each must be an absolute path apart from the others and from ai-os's code.
Agents' file tools reach none of the three. A backup holds all three (or the ones
you tick) and restores into whichever layout the machine has.
**Settings → Folders** (administrators) shows the three with their sizes and the room
left on their disks, and opens each folder down to its files, largest first: names
and sizes only, never a file's contents. Moving an existing install: stop ai-os,
move `<data>/config` and `<data>/storages` to their new places, set the two
settings and start it again.

### Docker on your machine

The [Quick start](#quick-start-docker), in short: the published image, data in `./data`.

```sh
docker compose up -d                 # start, in the folder with docker-compose.yml and .env
docker compose logs -f ai-os         # follow the log
docker compose restart ai-os         # restart (also Settings → Restart in the console)
docker compose down                  # stop and remove the container; ./data stays
```

With the configuration and the storages in folders of their own, uncomment
`AIOS_CONFIG_DIR`, `AIOS_STORAGES_DIR` and their two volumes in the compose file.

### Docker, built from a clone

```sh
git clone https://github.com/laupas/ai-os.git && cd ai-os
cp docker-compose.example.yml docker-compose.yml   # then uncomment `build: .` in it
echo "AIOS_SECRETS_KEY=$(openssl rand -base64 48)" > .env
docker compose up -d --build
```

The build makes the console too. After `git pull` (or on another branch), the same
`docker compose up -d --build` builds and starts the new code. Without compose:

```sh
docker build -t ai-os:local .
docker run -d --name ai-os -p 127.0.0.1:8080:8080 -v "$PWD/data:/data" \
  -e AIOS_DATA_DIR=/data -e AIOS_SECRETS_KEY="$(grep AIOS_SECRETS_KEY .env | cut -d= -f2-)" \
  ai-os:local
```

### Without Docker

For development, with [uv](https://docs.astral.sh/uv/), Node.js 20 or newer and
Python 3.12 or newer, in a clone:

```sh
uv sync
(cd web && npm ci && npm run build) && rm -rf aios/web/static && cp -r web/dist aios/web/static
mkdir -p /tmp/aios && cp aios.example.yaml /tmp/aios/config.yaml   # once
openssl rand -base64 48 > /tmp/aios.key                             # once, outside the data dir
AIOS_DATA_DIR=/tmp/aios AIOS_SECRETS_KEY="$(cat /tmp/aios.key)" uv run python -m aios
```

Then open http://localhost:8080 and sign in with the password the log shows once
(`logins: [password]`, as the example sets); `web.auth.mode: dev` skips the login. Add `AIOS_CONFIG_DIR=/tmp/aios-config`
and `AIOS_STORAGES_DIR=/tmp/aios-storages` to try the three folders apart.

**Working on the console**: set `web.port: 8099` in the configuration, start ai-os as
above, and run `cd web && npm run dev`. Vite serves the console on
http://localhost:5173 with live reload and passes `/api` and `/embed` on to ai-os.

### Azure

ai-os runs as an Azure Web App (one instance, Always On) with its three folders on
Azure Files shares, mounted at `/data`, `/config` and `/storages`, and
`AIOS_CONFIG_DIR=/config` and `AIOS_STORAGES_DIR=/storages` set. Both ways below do
that. [docs/azure.md](docs/azure.md) has every step, Microsoft 365 sign-in,
your own domain and backups.

**With one click**: the portal asks for a name, your name, address and console
password, the secrets key (generate it first: `openssl rand -base64 48`) and
optionally the Anthropic API key.

[![Deploy to Azure](https://aka.ms/deploytoazurebutton)](https://portal.azure.com/#create/Microsoft.Template/uri/https%3A%2F%2Fraw.githubusercontent.com%2Flaupas%2Fai-os%2Fmain%2Fdeploy%2Fazure%2Fazuredeploy.json/createUIDefinitionUri/https%3A%2F%2Fraw.githubusercontent.com%2Flaupas%2Fai-os%2Fmain%2Fdeploy%2Fazure%2FcreateUiDefinition.json)

**The same template from the command line**, in a clone, signed in with `az login`:

```sh
RG=ai-os
APP=ai-os-yourname            # becomes https://ai-os-yourname.azurewebsites.net
KEY=$(openssl rand -base64 48); echo "$KEY"   # the secrets key: save it in your password manager
az group create --name $RG --location westeurope
az deployment group create --resource-group $RG \
  --template-file deploy/azure/main.bicep \
  --parameters appName=$APP ownerName="Your Name" ownerEmail=you@example.com \
    ownerPassword="a first password" secretsKey="$KEY" \
    timezone=Europe/Zurich anthropicApiKey="sk-ant-..." storagesQuota=100
```

It creates the plan, a storage account with the shares `data` (10 GB), `config`
(5 GB) and `storages` (`storagesQuota`, default 100 GB), and the web app with them
mounted. **An installation made before the three shares** has its configuration and
storages on the data share: pass `separateFolders=false`, or move them first as
described in [docs/azure.md](docs/azure.md#one-click).

Without the secrets key the stored secrets cannot be read. Redeploying the template
gives the web app its settings again, so pass the same key, unchanged; settings added
in the portal are replaced, so set channel tokens in the console instead. Then open
`https://$APP.azurewebsites.net`, sign in with your address and that password, and
change the password under Settings → Users.

**On Azure afterwards**:

```sh
az webapp log tail --resource-group $RG --name $APP      # follow the log
az webapp restart --resource-group $RG --name $APP       # restart; pulls :latest again
az webapp config container set --resource-group $RG --name $APP \
  --container-image-name ghcr.io/laupas/ai-os:2.44       # stay on one version
```

The same by hand with `az` (shares, mounts and settings step by step): see
[docs/azure.md](docs/azure.md#by-hand).

### Updating

**ai-os itself**: in the folder with the compose file,

```sh
docker compose pull
docker compose up -d
```

pulls the new image and restarts ai-os with it; conversations in progress are
interrupted, nothing else. Everything in `./data` stays as it is: an update never
changes your skills, connectors, triggers, users or Variables, nor an agent you
installed or made. ai-os's own five agents (below) come with the image and are
brought to the version it ships on the first start, keeping what you changed in
them where the new version leaves it alone. A setting that was renamed is still read
under its old name. Before a bigger jump, copy `./data` (with ai-os
stopped), or push the configuration to a remote (Settings → Branches) so it is off the
machine anyway.

The image is `ghcr.io/laupas/ai-os` (amd64 and arm64): `:latest` follows `main`, and
each version is also published as `:X.Y.Z` and `:X.Y`, with a GitHub release `vX.Y.Z`
that says what changed. To stay on one
version, set the tag in the compose file (`image: ghcr.io/laupas/ai-os:2.0`) and
change it when you want to move on. A self-built image is updated with `git pull`
in the clone, then `docker compose up -d --build`. On Azure, `az webapp restart`
pulls `:latest` again (see [Azure](#azure)).

**Knowing there is one**: ai-os asks GitHub for its newest release once a week
(Mondays at 06:00, and once at the first start) and tells the owners on Slack or
Teams, once per version, with the release notes. Administrators also see it beside
the version in the sidebar, and under Settings → Updates, where **Check now** asks at
once. It sends nothing about the installation: it reads the public release, or
without releases the version in `pyproject.toml`. It never updates by itself, since
ai-os cannot replace its own container; `hint` is told with the news.

```yaml
aios_updates:
  enabled: true            # false: only Check now
  cron: ["0 6 * * 1"]
  repo: laupas/ai-os       # a fork names its own
  hint: "docker compose pull && docker compose up -d"
```

**Deleting old data**: Settings → Data cleanup (`cleanup` in aios.yaml) deletes
old data on a schedule, each kind after its own number of days; a kind without one
is kept for ever. Off by default; switched on, it waits for the next cron slot.
**Run now** cleans at once with the saved settings. Every kind that lost something
is recorded in the audit trail.

```yaml
cleanup:
  enabled: true
  cron: ["30 3 * * *"]
  conversations: 180   # whole chats without a new message; not while a question or run waits in one
  messages: 90         # single messages (and their artifacts, images) in chats that stay
  workflow_runs: 30    # finished workflow runs
  trigger_runs: 90     # the record of each trigger run (its conversation is the conversations' cleanup's)
  goals: 180           # goals done or dropped, with their log; their conversations stay
  approvals: 30        # answered or expired questions
  transcripts: 90      # the agents' session files under CLAUDE_CONFIG_DIR/projects (only if that is set)
  usage: 400           # whole months of usage statistics
  knowledge: 30        # the index of a knowledge collection removed in the configuration repository
  storages: 30           # the files of a storage removed in the configuration repository
  audit: 730           # entries of the audit trail
```

**What you installed from the Store**: open the Store page and press **Refresh**.
An item whose source has a newer version shows **Update**; updating replaces only
that item, never what it brought along or what you made yourself. When updates
wait, **Update all connectors** (or agents, skills) at the top of the page updates
every one of that kind, one after the other; an agent or skill changed here where
the new version changes it too is left out, to be updated on its own. ai-os does
not update anything on its own.

## Configuration

| Where | What |
|---|---|
| environment | secrets and paths: `ANTHROPIC_API_KEY` / `CLAUDE_CODE_OAUTH_TOKEN`, `AIOS_SECRETS_KEY` (required) and `AIOS_SECRETS_KEY_PREVIOUS` (while replacing it), `SLACK_BOT_TOKEN`, `SLACK_APP_TOKEN`, `TEAMS_APP_ID`, `TEAMS_APP_PASSWORD`, `TEAMS_TENANT_ID`, `RESEND_API_KEY`, `AIOS_MAIL_FROM`, `SIGNAL_API_URL`, `SIGNAL_SENDER`, `OPENAI_API_KEY` / `AZURE_OPENAI_ENDPOINT` / `AZURE_OPENAI_API_KEY` (transcription and images, better set under Settings → Voice or Images), `GEMINI_API_KEY` (images), `AIOS_DATA_DIR`, `AIOS_CONFIG_DIR` and `AIOS_STORAGES_DIR` (optional, see [Where the data is](#where-the-data-is)), `AIOS_VARIABLE_FILES_DIR` (best a tmpfs; never in the data dir), `AIOS_INITIAL_CONFIG` and `AIOS_OWNER_PASSWORD` (first start only), `AIOS_LOG_LEVEL`; see `.env.example` |
| `<data>/config` | the configuration repository (git): `aios.yaml`, agents, skills, connectors, triggers, groups, webhooks |
| `<data>/users` | who is who, with their accounts on each channel |
| `<data>/variables` | values and secrets for connectors, set in the console; secrets encrypted |
| `<data>/…` | runtime: conversations, approvals, memories, logs |

`aios.yaml` holds:

| Key | What |
|---|---|
| `channels` | which channels are on: `web`, `slack`, `teams`, `telegram`, `embed`, `signal`, `mail`, `webhook` (their tokens are Variables); `teams.emoji` maps a shortcode to the text Teams shows for it (`arcondis: "🟦"`), for a Slack workspace's own emoji, since Teams shows shortcodes literally and ai-os turns only the standard ones into characters |
| `icons` | the emoji in front of what ai-os writes itself, as a Slack shortcode without colons, empty for none: `started`, `trigger`, `webhook`, `workflow`, `background_agent`, `update_available`, `store_updated`, `store_failed`, `store_available`, `approval`, `working`, `done`, `voice`; applies without a restart (Settings → General → Icons) |
| `timezone` | for triggers and dates in prompts (`Europe/Zurich`) |
| `language` | `en`, `de`, `fr`, `it` or `pl`: the console's language and the one ai-os writes in, for everyone who has not chosen their own (Settings → General) |
| `owner` | the first user, created once when there is none |
| `web` | port, `auth` (the login, see below), `public_url` for OAuth redirects |
| `agent` | `model`, `auth` (subscription or API key), `builtin_tools` agents may be given, `manager_builtin_tools` (WebSearch, WebFetch, Read: those of them an agent manager without `administer` may grant; Read reaches only `files.read_roots`), `turn_timeout_seconds`, `max_parallel_turns` (3: turns running here at once, each a Claude CLI; more wait, chats first) and `max_queued_turns` (50), `overflow_after_seconds` (10: how long a turn waits for its place before it goes to a runner that takes overflow; these three are under Settings → Runners → ai-os), `runner_wait_seconds` (300: how long a turn waits while every fitting runner is busy) |
| `approval` | `timeout_seconds` after which an unanswered approval is No |
| `permissions` | what every agent may do (see Permissions below): a tool, or `mcp__<connector>__*`, to `ask`, `allow` or `deny`; a collection as `data:<name>` to `none`, `read`, `ask` or `write`; one not named is `none`. Formerly `approval.tools` and `collection_access`, still read |
| `files` | `read_roots` and `write_roots` for the built-in file tools |
| `storages` | [storages](#storages): `max_file_mb` (50) for a file uploaded or saved there, and `versions` (5) kept of each file |
| `triggers` | `enabled` (off: no trigger runs, on time or by webhook), `tick_seconds`; until 2026-11-23 `scheduler`, still read |
| `mail` | mail people send to ai-os ([Mail](#mail)): `unknown_senders` (`hold` or `refuse`), `require` (`dmarc`, `dkim`, `spf` or `none`), `default_agent`, `max_attachments`, `held_days` |
| `workflows` | limits for [workflow](#workflows) runs: `max_steps` (500), `max_depth` (5), `max_running` (10), `max_items` per `foreach` (100); old runs are deleted by `cleanup.workflow_runs` |
| `store`, `store_updates` | the Store's sources, and the scheduled check for newer versions (see [Store](#store)) |
| `aios_updates` | the weekly check for a newer ai-os (see [Updating](#updating)) |
| `cleanup` | the scheduled deletion of old chats, messages, workflow runs, trigger runs, approvals, transcripts, usage and audit entries (see [Updating](#updating)) |
| `budgets` | spending limits per user, group, agent and trigger, per day and month, in USD, with `warn_at`, `reserve_usd` and `image_prices` (see [Budgets](#budgets)); applies without a restart (Settings → Budgets) |
| `memory_consolidation` | the scheduled tidying of each user's memories from their recent conversations; off by default (see [Memory consolidation](#memory-consolidation)) |
| `rate_limits` | requests a minute per address and per user (see [Web console and login](#web-console-and-login)) |
| `api_docs` | `enabled`: the Swagger page for administrators (see [API docs](#api-docs)) |
| `mcp_servers`, `connectors` | older places for connectors and a code connector's fixed settings: moved into the configuration on the first start after, not read again |

Every section can be edited on the console's Settings page. Start
from `aios.example.yaml`: put it at `<data>/config.yaml` before the first start, which
moves it into the configuration repository. Afterwards edit it on the console's
Settings page. It is read at start; a banner offers a restart when it changed.

Users have accounts (one per channel: a Slack id, an Entra object id, a phone
number, a mail address, a web address) and are in **groups**. Groups are the only
way to give rights: a group has permissions, and every member has them.

| Permission | Allows |
|---|---|
| `chat` | talking to ai-os on a channel and in the web console; keeping one's own memories there |
| `voice` | talking to ai-os by voice: the console's voice mode and voice notes on Slack and Teams (each is transcribed, which costs) |
| `mcp` | using ai-os from an MCP client with a token of one's own |
| `approve` | the family of the two below: answering the tool questions of one's own conversations and of one's teams |
| `approve_own` | answering the tool questions asked for oneself: in one's own chats, trigger runs, workflow runs and MCP calls (members have it) |
| `approve_team` | answering the tool questions of everyone who shares a team with one, one's own included |
| `trusted_recipient` | being sent a message without an approval first (was `receive_unapproved`); says how ai-os treats someone, so the group editor shows it under Properties |
| `manage_agents` | creating and changing agents, within limits (below) |
| `manage_skills` | creating and changing skills |
| `manage_workflows` | creating and changing workflows, for one's own groups and teams or everyone |
| `manage_triggers` | creating and changing triggers that run for oneself |
| `manage_shared_memories` | writing memories shared with every user |
| `manage_knowledge` | creating and changing knowledge collections from storages one may read |
| `manage_connectors` | adding and changing connectors, signing in their shared accounts, setting variables and secrets (a secret is never shown back; took over `manage_variables`) |
| `manage_sync` | making a storage mirror a SharePoint, OneDrive or Drive folder and making its sync trigger, with anyone's sign-in (see [Storages](#storages)) |
| `view_logs` | reading the logs, the audit trail and Health |
| `view_usage` | seeing everyone's usage and costs, not only one's own |
| `view_goals` | seeing everyone's [goals](#goals), not only one's own and one's teams' |
| `manage_goals` | seeing, changing and ending everyone's goals |
| `manage_teams` | creating and changing teams and who is in them |
| `manage_people` | adding and changing users and groups, short of guarded rights (was `manage_users`) |
| `administer` | everything: every right above except `chat` and `trusted_recipient`, every user's triggers, memories and conversations, every approval, settings, store, webhooks, branches, restart |

**Rights on demand.** The **powerful** rights (`administer`, `manage_people`,
`manage_connectors`, `manage_sync`) hold only while their holder has switched them
on, like Azure PIM: under one's name, **Switch on rights…** asks which, for one,
four or eight hours, and why. A banner shows what is on and until when, and ends it
early. Everyone else who could switch on the same rights is told, with the reason,
and each activation is in the audit trail (`right-activations`). Nobody holds them
by default, not even the owner. They hold for what the person does themselves: the
console, and an approval they answer on any channel. Never for their agents,
triggers, workflows or tokens, which act with the other rights only. What was set
up while they were on lives on: an agent or connector made available to
administrators stays available to them, a standing rule an administrator made
keeps applying, and a sync keeps running. At least one person must stay in a group
with `administer`, so somebody can always switch it on.

**Families.** A right brings every right named `<it>_…` when it is listed as a
family (`PermissionFamilies`): today only `approve`, which brings `approve_own`
and `approve_team`. A new right whose name merely starts with another's brings
nothing; a test keeps that deliberate. The group editor shows a family's members
indented below it, ticked and greyed while it is chosen.

**Guarded** rights are given only by an administrator: the powerful ones, and
`approve` and `approve_team`, which show other people's questions. A group with one
is never filled automatically (new users, the provider's groups).

`administer` brings every right in the list except `chat` and
`trusted_recipient` (and only while it is on), which say how ai-os treats someone rather than what they
control. The others can be given on their own, so a group can, say, build agents without adding
connectors. A few are less separate than they look:

- **`manage_agents`** without `administer` grants connectors available to the
  person and ai-os's own tools (one by one, each call still asked as configured;
  not `run_remote_agent`, which goes with where an agent runs), only the built-in
  tools `agent.manager_builtin_tools` names (WebSearch, WebFetch and Read unless
  set otherwise; the console marks the others with a lock), and makes an agent available only to their own groups or `everyone`. Fixed agents (orchestrator,
  configurator, triggers, memory, messenger) stay with administrators, as does
  bringing back an earlier version of an agent. What an administrator granted
  stays when such a person edits the agent: they change its prompt or its skills'
  text even when it holds built-in tools, and an administrator is needed only when
  the edit adds what they may not grant. Deleting such an agent stays with
  administrators. They open it to more people only
  if it holds nothing they could not have granted, and removing an administrator's
  "always ask" or "never" counts as loosening it.
  The same limits decide when they may approve the configurator changing or
  deleting an agent in chat: whoever could make exactly that change on the Agents
  page may approve it, without `administer` or `approve`. The same holds for every
  change an agent asks for: a skill by whoever could change it on the Skills page
  (`manage_skills`, and every agent using it available to them), a connector by
  whoever may manage connectors, a trigger by its owner with `manage_triggers` (a
  sync trigger with `manage_sync`). Everything else waits for an administrator.
- **`manage_triggers`** without `administer` covers only triggers that run for
  oneself: a run acts with its user's rights.
- **`manage_connectors`** is as good as `administer`: a connector can run a program
  on the server and reads secrets. It is powerful, so it holds only while on.
- **`manage_people`** edits users and groups under Settings, but never a group
  that grants a guarded right (`administer`, `manage_people`, `manage_connectors`,
  `manage_sync`, `approve`, `approve_team`) nor anyone in one: that, and approving
  an agent's change to them, stays with administrators. Who is in a team needs
  `manage_teams`.
- **`manage_teams`** gives no rights, but a team's members see the memories and
  conversations shared with it, so whoever holds it can open those to anyone. Who
  is in a team where somebody answers the team's questions (`approve_team`), and
  the teams of whoever does, change only by an administrator: otherwise joining a
  team would show its questions.
- **`manage_knowledge`** without `administer` sees and makes only collections that
  read storages available to them; folders on the server and the knowledge
  settings stay with administrators.
- **Webhooks** stay with administrators: a webhook's headers can name any
  variable, so managing them would reveal every secret.

Older names (`receive_unapproved`, `manage_users`, `manage_variables`) are still
read; at the first start of 2.52.0 the groups are written back with the new ones,
and a group that held `manage_variables` without `manage_connectors` is named in
the log, since it now manages connectors too.

At the first start of 2.57.0, once, in one commit: `member` gets `approve_own`, and a
group with `administer` gets written out the rights that came only with it, apart
from the powerful ones, so its members keep using them without switching anything
on. Take away what they should not hold.

Default groups (created on the first start): `owner` (Administrators: everything,
the powerful rights on demand), `member` (Members: may chat and answer their own
tool questions; where new people go), `trusted_contact` (Trusted
contacts: may be messaged without approval). Edit them, or add your own, under
Settings → Groups, where you also pick the members. Groups live in the
configuration repository (`groups/<id>.yaml`); who is in one is kept on each user
(`group_ids`). A group is not deleted while it has members, and no change is
accepted that would leave nobody able to administer ai-os. On every start the
members of `owner` get a "started and ready" message on a channel that can reach
them.

With single sign-on, groups can also follow the provider's groups: see
[groups from the provider](#single-sign-on).

`everyone` is a built-in group everybody is in. It grants no permission; it is
there for [who may use what](#who-may-use-what).

### Teams

A **team** is people who work together and share things; unlike a group it gives
no right. Administrators manage teams under Settings → Teams (`teams/<id>.yaml` in the
configuration repository; who is in one is kept on each user, `team_ids`). A team
shares:

- **memories**: a memory can belong to a team instead of a user; its members see
  and write it, and its preferences go into their turns. An agent's write to one is
  asked like a shared one.
- **conversations**: a participant shares a conversation with their own teams;
  members read it and its documents, and writing in it makes them participants.
  Only participants share it further or delete it.
- **trigger runs**: a trigger may name a team its user is in, and each run's
  conversation is shared with it (checked on save and on every run).
- **agents, connectors, runners and embedded chats**: `team:<id>` in their
  **Available to** list.
- **messages**: `send_message` takes a team (`team:<id>` or its name) and sends to
  each member who has an account on the chosen channel, asked once unless every one
  of them may receive messages without approval.

With single sign-on, `team_map` fills teams from the provider's groups, like
`group_map` (see [Single sign-on](#single-sign-on)).

### Memory consolidation

Memories otherwise come only from someone asking to remember something. Memory
consolidation goes through each user's recent conversations on a schedule (nightly by
default) and proposes what is worth keeping: preferences, people, ongoing topics and
decisions; it also merges duplicates and drops what a conversation showed to be
outdated. **Off by default**: Settings → Memory consolidation
(`memory_consolidation` in aios.yaml), where **Run now** starts a pass for everyone at
once and the last pass of each user is listed.

- **A pass is the user's own.** It runs as that user, with the fixed `memory` agent,
  and reads only what their turns may see: their conversations and those shared with
  their teams (never a hidden one or an embedded chat's visitor's), and their own,
  their teams' and the shared memories. Users who may not chat, and an embedded
  chat's guest, get none.
- **The agent proposes, ai-os applies.** The pass's turn uses no tool at all (every
  call is refused); it answers with a plan, and ai-os checks each change before
  anything is written: a change naming a memory the user does not see, a team they
  are not in, or repeating a memory, is dropped.
- **Who decides** is who would decide an agent's write: changes to the user's own
  memories wait for them under Memories → Consolidation, unless they turned on
  **Apply changes to my own memories without asking** under Your settings; a change
  touching a team's or everyone's memory always waits for someone with
  `manage_shared_memories`. A user with changes waiting is told where they get
  trigger runs (Your settings), with a link. A change whose memory was edited in the
  meantime is not applied (outdated).
- **Never a secret.** Passwords, keys, tokens, one-time codes, IBANs and card numbers
  are redacted before the agent reads the conversations, and a proposal that still
  holds one is dropped without its text: it is never stored, in the memories or in
  the pass's record.
- **Everything can be undone.** Every change is in the audit trail (field names, no
  text), and the memory as it was before a merge or removal is kept for `keep_days`
  (30): until then **Undo** puts it back, and a change nobody decided expires.
- **Cost.** A user with nothing new since their last pass is skipped without a turn;
  a pass reads at most `max_input_chars` (the rest waits for the next one). Its turns
  are recorded on the Usage page under **Memory consolidation**, per user.

```yaml
memory_consolidation:
  enabled: true
  cron: ["0 3 * * *"]       # nightly at 03:00, in `timezone`
  max_input_chars: 40000    # memories and new messages one pass reads
  max_message_chars: 2000   # of one message
  first_pass_days: 7        # how far back a user's first pass reads
  keep_days: 30             # undo and waiting changes; then they go
```

The passes and the kept versions are in the data dir (`memory-consolidations/`,
`memory-versions/`), out of every agent's reach.

Earlier versions had roles instead; on the first start of this one each role
becomes a group of the same id, with its permissions and holders (one commit).

## Web console and login

The console (port 8080) is a React app in `web/` (Vite, Tailwind, shadcn/ui), built
by the Dockerfile. What each person sees depends on their permissions:

| Page | What |
|---|---|
| Chat | conversations with ai-os, picking the agent to talk to; images and documents (PDF, Excel, Word, PowerPoint, CSV, text) by paste, drop (anywhere on the page) or the clip; dictation with the microphone (`voice`); every conversation for administrators |
| Voice | hands-free talking: speech is transcribed, the reply read aloud, "stop" cuts it off; needs `voice` |
| Approvals | open approval requests, answered here or on Slack and Teams |
| Triggers | create, edit, switch off, run now; turn on a trigger's webhook and renew its token; one's own only without `administer` |
| Workflows | the workflows available to one, to run; with `manage_workflows` a canvas and YAML editor; each run's steps, live, with what they were given and answered; one's own runs only without `administer` |
| Memories | what ai-os remembers: one's own, their teams' and the shared ones; everyone's for administrators. **Consolidation** shows one's last [consolidation](#memory-consolidation) passes and the changes waiting for one's decision, each with its memories before and after and Accept, Reject and Undo; the menu item shows how many wait, as Approvals does |
| Agents, Skills | prompts, models and grants; instructions |
| Store | installing and updating agents, skills, connectors and triggers from git sources; administrators |
| Connectors | MCP servers and code connectors, starting and signing in; users without `manage_connectors` see only their own sign-ins |
| Variables | values and secrets for connectors, channels and webhooks |
| Usage | the budgets that apply, spent of allowed this day and month (all of them for administrators); tokens, cost (Claude's estimate at API prices, plus pictures at ai-os's estimate), turns, conversations, triggers and memories per user and day, by agent, connector, model, channel and trigger (memory consolidation per user); one's own only without `administer`, and administrators may delete recorded usage by month (`<data>/usage/`, one file per month, no message text) |
| Audit | who changed what when, settings and configuration commits together |
| Logs, Health | the instance's log, and what is running (channels, connectors, Claude sign-in) |
| Settings | AI: Claude, Agents, Permissions (tools, data and the approval timeout), Runners, Memory consolidation. Access: Login, Users, Groups, Teams, Security. System: General (time zone, triggers, rate limits, API docs), Channels (with Webhooks and Embedded chats), Voice, Images, Budgets (limits, and one-off extensions), Files, Backup, Updates. Configuration: Repository (the configuration files, editable), Branches (with the remote), aios.yaml |
| Your settings | where ai-os reaches one: the chat channels for runs, for a workflow's questions and, for owners, for ai-os's own notices (start, updates, unsaved configuration), the console always; and the one way a message (`send_message`) goes out on when its sender names none; whether memory consolidation may change one's own memories without asking; light or dark, the colour theme, and one's language, kept with one's account (in the menu under one's name). The language is the console's and the one ai-os writes to them in on every channel: agents are told it in each turn (and `send_message` each recipient's), voice is transcribed in it, and ai-os's own fixed replies use it. An administrator can set it under People |

Every list has a search box and, behind **Filters**, facets (several values each)
and an order. Search, filters, order and page are kept in the address
(`#/connectors?states=on`), so a reload, the back button or a shared link keeps them;
`/` jumps to the search box.

The console either signs people in itself, or trusts a **login proxy** in front of
it and checks again who is asking, since anything on the same network may reach the
port directly. Choose in `web.auth` (or under Settings → Login). There is no
default: without `web.auth` ai-os does not start.

The console's **own logins** can be offered side by side, `logins: [sso, password]`
for example: the login page shows each, and people use whichever they have.

| In `logins` | For | Checks |
|---|---|---|
| `password` | a small installation without a proxy (behind https), or a fallback beside single sign-on | a name (web address, name or alias) and a password set per user under Settings → Users, then a second step (below) |
| `code` | the same, without passwords | a one-time code ai-os sends to the user's Slack, Teams, Signal or mail account |
| `sso` | Microsoft 365, Google, or any OpenID Connect provider, without a proxy | the provider's signed ID token, fetched by ai-os itself (see below) |
| `passkey` | signing in without a password: Touch ID, Windows Hello, a phone, a password manager | a passkey the user added under their name in the menu (WebAuthn, verified with biometrics or a PIN); needs `web.public_url` |

The rest stand alone, as `mode`, and are **never combined** with `logins`: a proxy
decides alone, and `pick` proves nothing.

| `mode` | For | Checks |
|---|---|---|
| `pick` | a home network where everyone is trusted | nothing: the login page lists the users and you pick one |
| `cloudflare` | Cloudflare Access (Zero Trust) | Access's signed token (`team_domain`, `audience`) |
| `jwt` | oauth2-proxy, Authentik, Pomerium, any proxy forwarding a signed token | signature against `jwks_url`, `issuer`, `audience` |
| `header` | Authelia, Traefik forward-auth, any proxy setting a plain header | only from `trusted_proxies` and/or with a shared secret (`secret_env`) |
| `dev` | your own machine | nothing: every request is `dev_email` |

`mode: password`, `code` or `sso` (the older form) still works and means that login
first.

**Passkeys**: anyone signed in adds one under their name in the menu (**Sign-in**),
one per device, named, with when it was added and last used; ai-os tells them on
their chat when one is added. Only the public key is kept (`<data>/web-passkeys`).
The login page then offers **Sign in with a passkey**: the browser lets one pick
and confirm it, with no name to type, and no second step follows (the device and
its fingerprint or PIN are two factors already). Passkeys belong to the host in
`web.public_url` and stop working if it changes. Someone gets a passkey only after
signing in another way first, so offer `passkey` beside another login. Removing a
passkey signs out the browsers passkeys signed in; whoever may set someone's
password removes their passkeys too (Settings → Users).

**The password's second step** (`password.second_factor`):

- `totp_or_chat` (the default): a six-digit code from an authenticator app (Google or
  Microsoft Authenticator, 1Password, …), or one ai-os sends to the user's chat, as
  they choose;
- `totp`: only the app's;
- `none`: the password alone.

Single sign-on can ask for the same step after the provider's sign-in
(`sso.second_factor`: `none` by default, or `totp_or_chat` / `totp`), where the
provider has no multi-factor sign-in of its own.

Someone with no app, and no chat to reach (or with `totp`), sets the app up right
after the password: the page shows a QR code, takes a first code, and shows ten
**recovery codes** once, each good for one sign-in without the app. Under one's name
in the menu (**Password**) one sets an app up, gets new recovery codes or removes it,
each with a code from the current app. Whoever may set someone's password removes
their app too (Settings → Users, a lost phone). The app's secret is stored encrypted
with the secrets key (`<data>/web-totps`), the recovery codes only as hashes, and no
code counts twice. Wrong passwords and wrong codes count together: five within 15
minutes block the user for a while, and only a whole sign-in clears them.

`pick`, `password`, `code` and `sso` keep a browser signed in with a **session**
on the server, for `session_days` (30), and with `idle_minutes` set, only until it
has been unused that long. The cookie holds a random token; `<data>/web-sessions`
keeps only its hash, so the data dir cannot be turned into a sign-in. Over https the
cookie is `__Host-aios_session`, which a browser accepts only from this very host,
so another service under the same domain can neither set nor replace it. Every
session can be ended:

- **Sign out** ends this browser's session on the server, so a copied cookie is
  worth nothing afterwards;
- **Browsers** (under your name in the menu) lists where you are signed in, with
  the browser, address and last use, and signs out one or all others; below them
  are your [tokens](#tokens), each of which can be revoked;
- an administrator sees a person's browsers on their page under Settings → Users
  and signs them out everywhere;
- a new password ends that user's other sessions, and deleting a user ends all of
  theirs; someone who leaves every group that may chat is refused at once.

Behind a login proxy the proxy's sessions are the ones to end; ai-os keeps none.

### Tokens

The cookie is for the console's browsers only. Everything else that signs in sends a
token as `Authorization: Bearer`: a program calling the API, a trigger's webhook, a
runner, an embedded chat's frame. All of them are kept in one place, `<data>/api-tokens`, as hashes only, and
look alike: `aios_<kind>_<random><check>`, where the kind (`api`, `mcp`, `trg`,
`run`, `join`, `emb`) says what the token opens and the last six characters are a checksum, so a
leaked token is recognisable to a secret scanner and a mistyped one is refused
without a lookup. A token of one kind never opens another's routes, and each is
bound to the one trigger, runner or embedded chat it was made for.

- **Settings → Tokens** makes an **API token**: a name, 30, 90 or 365 days, and
  optionally read only. It is shown once. A program sends it to `/api/…`
  (`curl -H "Authorization: Bearer aios_api_..." https://ai-os.example.com/api/me`)
  and comes in as its user, with their rights but never `administer` or another right
  that controls ai-os (managing users or connectors), and with *read only* only for
  GET requests. A token never makes or revokes tokens; that needs the console's
  sign-in. A wrong token is refused even beside a valid cookie, and an address that
  keeps sending wrong ones is blocked like one guessing webhook tokens.
- The same page lists your own tokens (API tokens, your frames, your triggers'
  webhooks) and, for an administrator, everyone's and the runners'; each can be
  revoked. Your own are also under **Browsers**, and a person's on their page under
  Settings → Users. Deleting a user revokes all of theirs.
- An administrator also makes an API or MCP token **for someone else**, on that
  person's page under Settings → Users (**New token**). It carries that person's
  rights, never the administrator's, an MCP token only for someone with the `mcp`
  right, and it is shown once to the administrator, who hands it over. The person
  sees it among their own tokens, marked *made by* the administrator, and can revoke
  it; the audit trail records who made it for whom.
- A trigger's, runner's or embedded chat's tokens end when it is deleted, so one made
  again under the same name starts without them.
- Tokens are in backups, so a restored installation keeps its webhooks and runners.

### MCP server

ai-os is also an MCP server, at `https://ai-os.example.com/mcp`, so Claude Code, Claude
Desktop or another agent can hand it questions and tasks as you. It needs the **`mcp`**
right (administrators have it; give it to other groups as wanted). Make an **MCP token**
(kind *an MCP client* when making a token); the console then shows the command:

```sh
claude mcp add --transport http ai-os https://ai-os.example.com/mcp \
  --header "Authorization: Bearer aios_mcp_..."
```

- **`ask`** runs a turn as you and answers ai-os's reply and the conversation's id;
  with `conversation_id` it continues that conversation, and with `agent` a new one
  goes straight to that agent. It is an ordinary web conversation of yours, in the
  console like any other, with your agents, grants, approvals and budgets. A turn
  waiting for an approval waits here too, answered in the console or wherever you get
  approvals; after 10 minutes the call answers that it is still running and the turn
  goes on. While it waits the connection is kept busy, so a proxy does not drop it.
- **`list_agents`** lists the agents a new conversation may go to.
- **`read_conversation`** reads a conversation's last messages, e.g. a reply that took
  longer than `ask` waited.
- **Connector tools, directly** (`<connector>__<tool>`, e.g. `homey__list_devices`):
  only those a user's **groups** offer (Settings → Groups → *MCP tools*, per connector
  all tools or a list; none until chosen; a member gets those of all their groups), and
  only when the connector is switched on and available to them, a `per_user` one with
  their own sign-in. No agent
  runs, so it is quicker and cheaper than `ask`. `permissions` apply as in a turn:
  `deny` refuses, and a tool set to `ask` (or a code connector's own approval) puts
  the call to the user in their **MCP** conversation in the console while the client
  waits. Every call is recorded there and in the audit trail.
- A conversation started over MCP shows `mcp` beside its channels in the console.
- `/mcp` takes only an MCP token: never the console's cookie (so no web page can drive
  it) and never an API token, and an MCP token opens nothing else. It carries the same
  rights as an API token, never `administer`. Without one it answers `401` with
  `WWW-Authenticate: Bearer`. Both the handshake protocol and the single-exchange one
  of 2026-07-28 are spoken, statelessly: nothing about a client is kept between
  requests.

Passwords are hashed (scrypt) in `<data>/web-passwords`, never
in git; a new password signs that user out everywhere, and five wrong attempts for
one user (by any of their names, even sent at once) block them for 15 minutes. A
password is set by the user, by whoever may manage users, and for someone who
administers, manages users or manages connectors only by an administrator. Settings refuse to switch to `password` before the
administrator saving it has a password, and to `code` before ai-os can reach them.
A code is valid for 10 minutes, works once, and a new one is sent at most once a
minute; the login page answers the same whether or not a name is known.

Behind a proxy (`cloudflare`, `jwt`, `header`), `create_users: true` makes a user
for an address the proxy vouches for and nobody has yet, instead of refusing it:
named after the address, with it as web account, in `default_group` (`member`
unless set). It needs `domains`, since ai-os cannot see whom the proxy lets
through, and the group must chat and must not administer, manage users or manage
connectors. Single
sign-on has the same, per provider (below).

```yaml
web:
  auth:
    mode: cloudflare
    team_domain: example.cloudflareaccess.com
    audience: 0123abcd...
    create_users: true
    domains: [example.com]
    default_group: member
```

**Rate limits** answer 429 (with `Retry-After`) to whoever asks too often, counted
in memory: per client address for what anyone can reach without signing in (the
login routes 20 a minute, webhooks 30, and an address is blocked for 15 minutes
after 10 wrong webhook tokens), and per user after signing in (20 messages, voice
notes or trigger runs a minute, 600 reads, 120 other changes). An anonymous embedded
chat's visitors all chat as one guest user, so their messages are counted per address
too (5 a minute): one visitor cannot use up the guest's limit for the rest. Change them under
Settings → General → Rate limits, or `rate_limits` in `aios.yaml` (`enabled:
false` turns them off); they apply at once. The limit on messages, what costs
tokens, can also be set per group (Settings → Groups, "Messages per minute"); a
user in several groups gets the most generous one set, a user in none that sets
one the general limit. The client's address is taken from a proxy's headers only on a
connection from `web.trusted_proxies` (private networks by default): the last address
in `X-Forwarded-For` that is not such a proxy, so what a client wrote there itself does
not count; `CF-Connecting-IP` or `X-Real-IP` only without `X-Forwarded-For`. Narrow
`trusted_proxies` to your proxies' addresses where other machines on those networks
can reach ai-os.

Every answer carries security headers: a Content-Security-Policy that allows only
the console's own scripts, `X-Frame-Options: DENY` (no embedding in another site),
`nosniff`, `Referrer-Policy: same-origin`, a Permissions-Policy that allows only the
microphone (for Voice), and HSTS once the console is reached over https
(`public_url`, or the proxy's `X-Forwarded-Proto`).

A person gets in with a `web` account (the address the proxy reports) on a user with
the `chat` permission; each control needs its own right (see [Configuration](#configuration)). Changes need an `X-Aios: 1`
header, which another site cannot send. No change is accepted that would leave
nobody able to administer ai-os.

### API docs

Switch on **API docs** under Settings → General (or `api_docs: {enabled: true}` in
`aios.yaml`; applies at once) and administrators get a Swagger page at `/api/docs`
and the OpenAPI 3.1 description at `/api/openapi.json`. Both are generated from the
running server: every route, grouped by console page, with its request body and the
permission it needs, so they never fall behind the code. *Try it out* uses the
browser's own sign-in. Off, both answer 404.

### Single sign-on

With `sso`, the login page shows a button per provider in `providers`, and ai-os
runs the OpenID Connect sign-in itself (authorization code with PKCE, a nonce, and
the ID token's signature, issuer and audience checked). Whoever signs in is the
user whose `web` account is the address the provider vouches for; names and
aliases do not count.

```yaml
web:
  public_url: https://ai-os.example.com
  auth:
    mode: sso
    providers:
      - kind: microsoft
        tenant: example.com              # tenant id or domain, or consumers
        client_id: 00000000-0000-0000-0000-000000000000
        client_secret_variable: AIOS_SSO_MICROSOFT_SECRET
      - kind: google
        client_id: 1234-abcd.apps.googleusercontent.com
        client_secret_variable: AIOS_SSO_GOOGLE_SECRET
        domains: [example.com]
      - kind: oidc
        issuer: https://auth.example.com/application/o/ai-os/
        client_id: ai-os
        client_secret_variable: AIOS_SSO_SECRET
```

1. Register an application with the provider, with
   `<public_url>/api/login/sso/callback` as redirect address:
   - **Microsoft 365**: Entra ID → App registrations → New registration, platform
     *Web*; then Certificates & secrets → New client secret. `tenant` is the
     directory (tenant) id or a domain of it, or `consumers` for personal Microsoft
     accounts. `common` and `organizations` are refused: they let in accounts of
     any organisation, whose addresses nobody you trust has checked. The address
     is the sign-in name (`preferred_username`), which your tenant's administrator
     sets; Entra's `email` counts only with the optional claim `xms_edov` (the
     domain is verified), so add the optional claims `email` and `xms_edov` under
     Token configuration if people sign in with an address other than their
     sign-in name. A guest from another tenant gets in only with `xms_edov`.
   - **Google**: Google Cloud → APIs & Services → Credentials → OAuth client id,
     type *Web application*. Only addresses Google has verified count; one entry
     in `domains` also limits Google's account picker to that Workspace domain.
   - **OpenID Connect** (Authentik, Keycloak, Okta, Auth0, Zitadel, …): `issuer` is
     the address under which `/.well-known/openid-configuration` is found. A
     provider without a secret (public client) leaves out `client_secret_variable`.
2. Set the client secret as a Variable (Settings → Variables) under the name in
   `client_secret_variable`; it is never written into `aios.yaml`.
3. Give everyone who should get in a `web` account with the address they sign in
   with (Settings → Users), then switch under Settings → Login. Saving is refused
   while the secret is unset or the provider cannot be reached.

**New people on their first sign-in**: with `create_users: true`, an address the
provider vouches for and nobody has yet becomes a new user (named as the provider
names them, with that address as web account) instead of being refused. They get
`default_group` (`member` unless set), which must be able to chat and must not
administer, manage users or manage connectors: a sign-in never makes an
administrator. It needs
`domains`, so not everyone with a Google or Microsoft account becomes a user;
only a Microsoft tenant of your own (not `consumers`) limits it without them.

```yaml
      - kind: google
        client_id: 1234-abcd.apps.googleusercontent.com
        client_secret_variable: AIOS_SSO_GOOGLE_SECRET
        domains: [example.com]
        create_users: true
        default_group: member
```

**Groups from the provider**: `group_map` puts people into ai-os groups by the
groups their provider lists in the ID token (`groups_claim`, default `groups`), on
every sign-in: a mapped group is added when the token has its value and taken
away when it has not, and groups given by hand under Users stay. Settings ->
Login offers the values providers sent lately, so nothing has to be typed.

```yaml
      - kind: microsoft
        tenant: example.com
        client_id: 00000000-0000-0000-0000-000000000000
        client_secret_variable: AIOS_SSO_MICROSOFT_SECRET
        groups_claim: roles          # Entra app roles: names you define
        group_map:
          Family: family
          Staff: member
```

- **Microsoft**: define *App roles* in the app registration (for example `Family`)
  and assign users or Entra groups to them in Enterprise applications; the token
  then lists them under `roles`. Entra's own *groups claim* works too
  (`groups_claim: groups`), but carries object ids, and a person in more than about
  200 groups gets none listed.
- **OpenID Connect** providers (Authentik, Keycloak, Okta, Zitadel) usually send
  `groups` with the group names.
- **Google** sends no groups; set people's groups under Users.

`team_map` does the same for [teams](#teams), with the same claim: a mapped team is
added or taken away on every sign-in, teams given by hand stay. A team gives no
right, so any team may be mapped.

A group that administers ai-os, manages users or manages connectors is never filled from a token
(Settings refuse such a mapping), or whoever controls the provider's groups would
control ai-os. A mapped group that chats lets a known person sign in even if they
had no group before.

`domains` keeps out every address outside them; `label` changes the button's
text, and `id` tells two providers of one kind apart. `scopes` (default `openid
email profile`) and `email_claim` (default `email`) are there for unusual
providers. If a wrong setting locks you out, change `web.auth` in `aios.yaml` on
the host and restart.

## Conversations

- A conversation is the unit, not a channel: replies and progress go to every place
  it lives, and a user's message is mirrored to the others (on Slack and Teams as
  written by them, where the app may).
- While a turn runs, its progress shows ("Looking at the calendar", "Waiting for
  your answer"), with a **Stop** button on Slack, Teams, Telegram and the web.
- **Steering.** What you write while your turn runs goes into that turn ("use the
  work calendar", "only last week", "stop after the first draft"), on the web, in an
  embedded chat, on Slack, Teams and Telegram. The agent gets it as soon as its
  current tool call ends, marked as your message sent while it worked; nothing that
  runs is stopped. Progress shows **Got it: …** when it is taken. A turn that ends
  before any tool call took it answers it as the next turn, as before; a message is
  never lost and never answered twice. Several messages in a row are taken together,
  in order.
  - Whoever is working gets it: a subagent at work takes it itself, and the agent
    that handed the work on is told when it comes back. A turn or an agent running on
    a [runner](#runners) gets it the same way, over the runner's connection.
  - While a question waits (an approval or `ask_human`), typing one of its options
    still answers it. Anything else is no answer: progress asks for the buttons, and
    the message follows once the question is answered.
  - Only the person the turn works for steers it. In a shared conversation (a
    Slack channel thread, a team's conversation) someone else's message waits for
    the turn to end and runs as a turn of their own, with their rights, as before.
  - A message with pictures or documents waits for the next turn. Mail does not
    steer: a reply that arrives during a turn is the next turn. Signal only sends.
    Triggers and workflow steps have no person to steer them: what someone writes
    meanwhile runs after them.
- Approvals arrive as buttons on Slack, Teams and Telegram, in the console, or as a yes/no
  question where a channel has no buttons. A turn waits for the answer; an
  unanswered one is No after `approval.timeout_seconds`. Each shows what it is
  about laid out: the question, short facts (recipient, visibility) and the content
  in full, as Markdown, text, JSON, YAML or code. An HTML page is shown in the
  console only, offline in a sandbox (no scripts, nothing loaded from elsewhere). A
  picture or document of the conversation the call names (`aios:image/…`,
  `aios:artifact/…`, such as a post's picture) is shown in the console to whoever
  may answer. A change to an agent, skill, connector or a document of a collection
  shows what changes, like a commit in the git view, beside the whole document.
- **Who answers.** A tool question (a tool set to `ask`, starting an agent or a
  workflow, a message to someone outside, `ask_human`) is asked **for** someone:
  who chats, the trigger's owner in a trigger run, whoever a workflow runs for, the
  token's owner over MCP. It is shown where that conversation is, and answered by:
  - that person, with `approve_own` (members have it): a deliberate yes before an
    agent acts;
  - anyone who shares a team with them now, with `approve_team`;
  - an administrator, while `administer` is on.

  A visitor's chat, and a question asked for nobody, is an administrator's. A change
  to ai-os (an agent, a skill, a connector, a trigger an agent writes) is answered
  by whoever could make that very change themselves (see
  [Who may use what](#who-may-use-what)), or an administrator. The Approvals page
  shows each person what they may answer under **Mine**, **My teams** and
  **Everyone's**, each with whom it was asked for; the audit trail records each
  answer, and for whom when it was someone else's question.
- **Allow from now on.** Next to Yes and No, an approval may offer to stop asking
  for calls like it. Whoever answers picks how far: this exact call (same tool,
  same arguments), the same values for some arguments (the same recipient, say),
  or the tool for this agent; and for whom: the person it was asked for (always on
  a chat button), a team of the approver's with `approve_team`, or, for an
  administrator, any team or everyone. The console asks for how long (a day to 90
  days, or no end); a button on Slack, Teams or Telegram lasts `approval.rule_days`
  (30).
  The rule is one commit in the [configuration repository](#the-configuration-repository)
  (`approval-rules/`), authored by the approver. It keeps the arguments as digests,
  never their values (a message's text, a token), since the repository keeps its
  history; lists show others only which arguments it keeps. It is listed under Settings →
  Permissions, on the agent's page and on the Approvals page of its author and of
  the people it covers, where its author, the person it covers, a member of the
  team it covers or an administrator removes it (a rule for everyone only its
  author or an administrator).
  - It is offered only for the questions an `allow` could skip (a tool set to
    `ask`, a code connector's own question, Bash on a runner) and for starting an
    agent or a workflow, whose own settings have an `allow`. Never for what ai-os
    always asks: configuration changes, messages to people without
    `trusted_recipient`, data writes and webhooks set to ask, knowledge and storage
    questions, skill proposals.
  - It is checked by the approval policy itself, on every call, against its author
    as they are then: it skips a question only while they could answer that very
    question for that person, by the rights they hold (an administrator's rule
    outlives their activation, not their group). A rule whose author loses the right (a group change) or is removed
    stops applying, and says why in its list; it applies again if the right comes
    back. Never in an anonymous visitor's chat. Every question it skips is in the
    audit trail.
  - Agent turns, triggers' runs, workflow steps and the MCP server's direct calls
    decide alike. A direct call (MCP client, workflow step) has no agent, so a rule
    made for one covers direct calls only.
- **Approve all.** When a second approval waits at the same place (a Slack
  thread, a Teams chat, a Telegram chat) a message lists them with **Approve all**
  and **Review each**; the console's chat and Approvals page do the same for what
  the viewer may answer. Each approval is still answered, checked and audited on
  its own, and one the clicker may not answer is skipped. Only tool questions are
  part of it: a configuration change, a skill proposal, an agent's own question
  (`ask_human`, a workflow's approve step) and an agent's write to users, groups or
  shared memories are each reviewed by themselves. Mail and text answers stay one
  approval per answer.
- On Teams, a personal or group chat is one conversation until `/new`; in a team,
  each post that mentions the bot is a thread. Quoting an earlier message goes back
  to its conversation.
- Agents can search the user's earlier conversations, and those shared with their
  teams (`conversation_search`).
- A conversation can be shared with the participant's [teams](#teams) from the
  chat; their members then read it and may write in it.
- A message an agent sends on Teams (`send_message` via `teams`) opens a
  conversation of the recipient's own in their chat with the bot, so their reply
  has the message as context.
- Agents can make documents (`create_artifact`), such as the report of a run: an
  HTML page or Markdown, kept with the conversation and deleted with it. The web
  console shows it as a card with a preview; Slack gets it as a file in the thread
  (needs `files:write`, else a link); Teams and other channels get a link to the
  conversation in the console (`web.public_url`). A page runs sandboxed in an origin
  of its own: it can load scripts from cdn.jsdelivr.net and cdnjs.cloudflare.com,
  but reaches neither the console nor its session, and cannot fetch or post
  anything itself. It may open links and windows (a click on one can still carry
  what is in its address elsewhere), so treat a page like any link an agent writes.
- Agents can write Excel workbooks (`create_spreadsheet`): sheets of rows with
  text, numbers, dates and formulas, the first row bold, frozen and filterable. A
  workbook is a download in the console, a file on Slack, Telegram and mail, a
  link elsewhere. It is marked as AI-generated in its document properties (author,
  description, a custom property `ai-generated`). Text that starts with `=` stays
  text; only a cell given as a formula is one, and a formula may use the
  workbook's own sheets only: no function that fetches or calls something
  (`WEBSERVICE`, `HYPERLINK`, `RTD`, …), no other workbook, no DDE, since the
  agent may have read its data from anywhere.
- Agents can run Python (`run_python`) for exact work on data: sums over
  thousands of rows, time calculations, an Excel workbook with fills, comments and
  merged cells. The script runs in WebAssembly inside ai-os (CPython built for
  WASI, run by wasmtime), never as a process: it sees no environment variable of
  ai-os, no file but its own folders, has no network and cannot start a program.
  Its data comes from connector tools ai-os calls first, as the agent would (its
  grants, `deny` and `ask` apply, with the user's own sign-in), into `/in`, so a
  large result never passes through the model. What it writes to `/out` comes
  back as downloads: a workbook after the same checks as `create_spreadsheet`
  (formulas, no macros or links out), compressed and marked as AI-generated;
  markdown as a document. Standard library and openpyxl only. Limits under
  `python:` in aios.yaml (`seconds` 120, `memory_mb` 512, `disk_mb` 200,
  `input_mb` 50, `runs` 2 at once).
- Agents can draw pictures (`create_image`), or change one of the conversation's
  (one the user sent, or one made there), with the image service chosen under
  Settings → Images: OpenAI (GPT image models, default `gpt-image-2.6-flare`, or
  `gpt-image-2.6-sunburst` for detail), Azure OpenAI (a GPT image deployment; both
  keys are the ones of Settings → Voice) or Google Gemini (Nano Banana, default
  `gemini-nano-banana-3`, with a Google AI Studio key `GEMINI_API_KEY`). A picture is an artifact like a document: shown inline in
  the console, as a file on Slack, as a link elsewhere, and its reference
  (`aios:artifact/<id>`) can go to a connector, e.g. to post it. It is marked as
  AI-generated: a C2PA manifest from the service is kept as it is, otherwise ai-os
  writes IPTC's digital source type into the PNG. No model runs inside ai-os: on a
  CPU, even small ones take half a minute to minutes a picture and hold every core.

### ai-os tools

What ai-os offers its agents, besides connectors. Each must be granted to an agent
(connector `aios`), except those every agent has: the data tools, where what they
reach is its permissions on each collection; `knowledge_search` and the file tools,
where the collection or storage names the agents it is granted to; and
`nothing_to_report`, which works only in the run that asks for it. All pass the approval policy like any tool.

| Tool | Does | Approval |
|---|---|---|
| `send_message` | sends a Signal, mail or Teams message to a known user, or to each member of a team; without `via`, each recipient gets it the way they chose under Your settings, else the first way that reaches them | asked, unless the recipient (every member, for a team) has `trusted_recipient` |
| `send_webhook` | posts to a webhook destination | per destination: ask, allow or deny |
| `ask_human` | asks the user to choose between options and waits | none |
| `data_list_collections`, `data_query`, `data_get` | read stored data (users, triggers, memories, …) | as the agent's `data:<collection>` permission allows |
| `data_put`, `data_delete` | change stored data | asked, except a user's own memories with `write`; refused below `ask` |
| `config_list`, `config_get`, `config_put`, `config_delete` | read and change agents, skills and connectors | only the `ai-os-configurator`, and every change is asked of an administrator (a change to an agent also of whoever may make it on the Agents page) |
| `propose_skill` | proposes a skill learned from a task, or a better version of one, with the agents that should get it ([Skills agents propose](#skills-agents-propose)) | never granted: the agent's **Proposes skills** setting; each proposal is asked of an administrator without holding up the turn |
| `conversation_search` | the user's own earlier conversations and their teams' | none |
| `goal_create` | keeps track of a [goal](#goals) from the conversation, which then belongs to it; for the user, a team, or someone else | always asked: of the turn's user for their own goal, their team's or a trusted recipient's; of an approver for anyone else, as a message to them would be; refused in a hidden run |
| `goal_update` | records progress on a goal the user may change: a note, the state, next steps, what it waits for and when, with this conversation linked in its log | ending it (done, dropped) is asked of the turn's user; the rest none |
| `goal_list`, `goal_get` | the goals the user may see, and one with its log and its follow-up checks | none |
| `run_remote_agent` | hands a task to an agent that runs on a [runner](#runners) | the runner's placement and the agent's grants |
| `run_workflow` | starts a [workflow](#workflows) as the user and waits for its result (up to ten minutes) | per workflow: ask, allow or deny |
| `run_agent` | starts another agent in a new conversation of the user, in the background, like a trigger firing now (never the orchestrator or the configurator; a conversation started this way cannot start another) | ask, unless the calling agent's `permissions` set `mcp__aios__run_agent: allow` |
| `read_logs` | ai-os's own log lines | none |
| `create_artifact` | an HTML or Markdown document in the conversation, e.g. a report | none |
| `create_spreadsheet` | an Excel workbook (.xlsx) in the conversation, from sheets of rows (text, numbers, dates, formulas), marked as AI-generated in its document properties; a formula may not reach outside the workbook (no web functions, no other files, no DDE), and text starting with `=` stays text | none |
| `run_python` | runs a Python script in ai-os's WebAssembly sandbox on connector data fetched first into `/in`; `.xlsx` and `.md` files it writes to `/out` become downloads (workbooks checked like `create_spreadsheet`'s) | none for the run; each connector input is decided like the agent's own call to that tool |
| `knowledge_search` | searches a [knowledge collection](#knowledge-collections) for passages with citations (every agent has it; the collection names who may search it) | none, for an agent the collection names |
| `file_list`, `file_read` | lists and reads the files of a [storage](#storages) (PDF, Word, Markdown, text, CSV, JSON, HTML), fenced as data (every agent has them; the storage says how far each reaches) | none, for an agent the storage grants |
| `file_write` | saves text, or an artifact of the conversation, in a storage; a file there becomes a version | none with `write`, asked with `ask`; refused for a user who may not change the storage |
| `file_delete` | deletes a file (kept as a version) or an empty folder in a storage | always asked |
| `nothing_to_report` | ends a run of a trigger that only reports when something needs attention without a message; only the run's record is kept (every agent has it; refused anywhere else) | none |
| `create_image` | draws a picture (or changes one of the conversation's) with the service of Settings → Images; each is priced before it is drawn, counts in the usage and the [budgets](#budgets), and is refused when the user's budget does not cover it | none |

## Agents and skills

The orchestrator answers every turn and delegates to the enabled agents. Each agent is
a prompt plus what it may use: built-in tools, skills, connectors and which of their
tools. Edit them on the **Agents** page, add your own, switch them off. `orchestrator`,
`ai-os-configurator`, `triggers`, `memory` and `messenger` are fixed: editable, never
off or deleted. A prompt may contain `{{agents}}`, replaced on every turn by the
enabled agents.

The grants are enforced in code: `AgentGrantRule` refuses any tool, connector or
delegation the calling agent was not granted, before any approval is asked.

Each granted tool, or a whole connector, can also be set on the agent to **always
ask** or **no approval**, overriding Settings → Permissions for that agent (but not a
tool denied there). "No approval" skips only the questions that are configured; the
ones ai-os always asks (configuration changes, messages to people who need one, data
and webhooks set to ask) still come. "Always ask" never replaces those: what ai-os
refuses stays refused, and its own questions go to their own approvers.

An approver's [allow from now on](#conversations) is narrower than "no approval": it
covers only the calls it names, only while its author may still approve them, and
never the questions ai-os always asks. The agent's page lists its rules.

A conversation can skip the orchestrator: a new web chat has a **Talk to** picker,
and a trigger an **Agent** field.

### Who may use what

Every agent and connector (and runner, embedded chat, knowledge collection and storage) has
an **Available to** list (on its page): groups, written `group:<id>`, [teams](#teams), written
`team:<id>`, or `everyone`. Never single people: give them a group or a team.
Administrators may use everything. Without a list, or with an empty
one, only administrators may: that is how a new agent or connector, or one installed
from the Store, starts.

```yaml
# agents/calendar.md (front matter) or connectors/google-calendar.yaml
available_to: [group:family, group:work]
```

It is enforced in code on every turn, never by a prompt:

- a conversation or trigger whose agent is not available to its user is refused;
- the orchestrator (everyone's) is offered only the agents available to the turn's
  user, and the turn holds only the connectors available to them, so a connector
  signed in with a shared account is not there for anyone else;
- `AgentGrantRule` refuses any call that slipped past that, per tool call;
- the chat's **Talk to** picker, the trigger editor and a member's Connectors page
  offer only what is available to them;
- a [knowledge collection](#knowledge-collections) is searched only by the agents
  it names, for the users in its list (`KnowledgeAccessApprovalRule`, per call);
- a [storage](#storages) is read by the users in its list and changed by those of them
  among its writers; an agent reaches it only as far as the storage grants, and never
  further than the user it works for (`StorageAccessApprovalRule`, per call).

Upgrading from a version without lists, every agent and connector that existed is
made available to everyone once (one commit, recorded in `.aios-migrations.yaml`),
so nothing changes until you narrow it. Of the core agents, `ai-os-configurator`
starts as administrators-only on a new installation.

ai-os comes with five agents it cannot do without. They are a Store source of their
own, built into the image (the Store page lists it as *Comes with ai-os*): a new
installation gets them on its first start, and every start brings them to the
version the image ships. Edit them freely: an update keeps what you changed where
the new version leaves it alone, and where both changed the same thing it waits on
the Store page for you to decide (see [Versions and updates](#store)). They cannot be
switched off, deleted or uninstalled. Everything else comes from the [Store](#store),
`general` (questions, web research), `log-checker` (ai-os's own errors and warnings)
and the `message-style` skill included.

| Agent | Does |
|---|---|
| `orchestrator` | answers every turn and hands work to the others (fixed) |
| `ai-os-configurator` | creates and changes agents, skills, connectors and triggers from a chat; every change is approved by an administrator (fixed) |
| `triggers` | creates and manages triggers and reminders (fixed) |
| `memory` | remembers and recalls (fixed) |
| `messenger` | writes and sends Signal / mail, or drafts, in the user's voice (fixed; needs a sender, recipients as users) |

**Skills** are instructions an agent loads when a task calls for them, edited on the
**Skills** page; which agent may use one is set on the agent. None ships with ai-os;
the Store has them.

### Skills agents propose

An agent that has just finished a multi-step task whose method worked can write that
method down as a skill with `propose_skill`, or propose a better version of a skill
that exists, and name the agents that should get it. Nothing changes until an
administrator says yes:

- The proposal is an approval like any configuration change, with the skill's diff
  (or the whole skill, if new) and the change to each agent's `skills`. It waits
  under **Approvals** for anyone with `administer`, and the owners are told where
  they get ai-os's notices. It is not shown in the conversation it came from, and the
  turn does not wait for it: the answer may come days later, and it outlives a
  restart.
- **Yes** writes the skill and its grants in one commit of the configuration
  repository, authored by ai-os (`skills/<name>: proposed by <agent>, approved by
  <who>`), so its History shows it like any other change. **No** writes nothing. If
  the skill or one of the agents changed since the proposal was made, what was
  approved is no longer what would be written: nothing is written, and the owners
  are told.
- Agents propose by their **Proposes skills** setting (`propose_skills` in
  `agents/<name>.md`): off by default for every agent, until an administrator
  switches it on.
  Nothing decides when to propose but the agent itself, guided by the tool's
  description. No model call is added to any turn, and turns that propose nothing
  cost nothing.
- A skill is a method anyone may be given, so a proposal is **refused**, never
  quietly edited, when it holds a credential (known token formats, a value given to a
  key or password, a long random string, or the value of any secret ai-os keeps), an
  email address, phone number, IBAN or card number, or the name, alias or account of
  a user ai-os knows. The agent is told what kind of thing it was, never the value,
  and writes placeholders instead. A fact about one user cannot be recognised in
  general: the tool sends those to memories, and the administrator's review is the
  last check.
- At most `skill_proposals.max_open` (default 5) proposals wait at once, from all
  agents together, and one per skill; another is refused until one is answered. A
  proposal nobody answers expires after `skill_proposals.max_age_days` (default 30).

### Runners

A runner is another computer, such as a Mac on a desk, that runs agents for ai-os.
It connects to ai-os itself (a WebSocket to `/hooks/runner/connect`), so it needs no
open port. An administrator adds one under **Settings, Runners**: name, labels, whose
turns it takes (one user's, or shared through `available_to`), the most access an
agent gets there, and the folders it shares. Adding it shows a one-line command,
good once for an hour:

```
curl -fsSL https://<ai-os>/hooks/runner/install.sh | sh -s -- <join-token> --service
```

It installs the client (`runner/`, served by ai-os, with the Claude Agent SDK of the
version ai-os runs) with `uv`, makes a key pair (the private key stays in
`~/.aios-runner/`), joins, and starts at login. With `--run` instead of `--service`
the runner runs only in that terminal, until it closes; the console shows both.

To remove a runner, remove it in the console (its connection ends and its secret
stops working), then run `aios-runner uninstall` on the computer: it stops the
client and removes its service, key, folders and itself.

An agent runs on a runner when its **Runs on** names labels: it needs a connected
runner that has all of them (its name counts as `runner:<name>`), open to the turn's
user and with room; otherwise the turn ends with an error. Without labels it runs in
ai-os, as before. The orchestrator hands such an agent work with `run_remote_agent`
instead of `Task`; a conversation started with it runs there whole.

Only the Claude CLI runs on the runner. The SDK client stays in ai-os, so every tool
call is decided here, approvals included, and ai-os's own tools run here, each call
only after ai-os allowed that very call. The agent's own connectors run in ai-os
too and are relayed to the CLI the same way, so their secrets and sign-ins never
leave ai-os; what they return does pass through the runner, and stays in the
CLI's transcript there. The Claude
credentials travel sealed to the runner's key (X25519, ChaCha20-Poly1305) and live
there only in the CLI's environment.

What an agent reaches on the computer is the lower of its **host access** and the
runner's:

| Access | File tools | Bash (if granted, asked each time unless "No ask") |
| --- | --- | --- |
| `sandbox` | only the run's folder (`/tmp/aios-runner-<uid>/…`) | in the OS sandbox, nothing in the home folder |
| `files` | also the shared folders | in the OS sandbox, not where keys are kept |
| `shell` | the run's folder and the shared folders | on the computer |
| `full` | anywhere | on the computer |

Paths are resolved on the runner before they are checked. The sandbox is
`sandbox-exec` on macOS and bubblewrap on Linux; without it, Bash is offered only
from `shell` up. `runs_on` and `host_access` are set by administrators only.

### Store

The **Store** page installs agents, skills, connectors and triggers from git
repositories laid out like the configuration repository. The default source is
[laupas/ai-os-templates](https://github.com/laupas/ai-os-templates): Google
Calendar, Gmail, Drive and Contacts (Google's own MCP servers), Playwright, GitHub,
Homey, and agents and triggers that use them. Add your own sources on the same page;
they are `store.sources` in `aios.yaml`:

```yaml
store:
  sources:
    - url: https://github.com/laupas/ai-os-templates
    - url: https://github.com/you/your-templates
      branch: main
```

Each item is installed on its own, in one commit, together with what it needs and
the installation does not have yet: an agent's connectors and skills, a trigger's
agent. What is there already is kept, never overwritten; the item itself is
replaced only on **Reinstall**. The install asks for the values the item names
(an OAuth client, a token) and saves them as Variables, and a connector's config
goes through the same secret check as a save on the Connectors page. A trigger is
added for whoever installs it. A code connector, or a connector that starts a
command (`npx …`, `uvx …`), is installed only after you confirm you trust the
source: it is a program that runs on this server.

**Versions and updates**: ai-os records which source and version each item came
from, in `.aios-store.yaml` in the configuration repository, and for an agent or a
skill also the document it came as (`.aios-store/<kind>/<id>/base.yaml`). When a
source offers a higher version, the item shows **Update**, which changes only the
item itself. An agent or skill you changed keeps your changes: each field only one
side changed takes that side, and a prompt or skill text both changed is merged line
by line, as git merges. Lists of names (tools, skills, connector tools, who it is
available to) are merged as sets: what the new version adds or takes out is added
or taken out, and your own additions and order stay. Where both changed the same lines (or the same setting
differently), the update asks first and **Take the new version** drops your changes
to those parts. A connector, a workflow, and an item installed before this record
existed are replaced as a whole.

The first source is always ai-os's own (*Comes with ai-os*, `builtin/` in the
image): the five core agents, installed and kept up to date by ai-os itself on every
start. An installation from before this recognises its core agents by their text
against every version ever shipped (`builtin/history.yaml`), and one changed beyond
recognition is recorded but left alone until you update it here. `general`,
`log-checker` and the `message-style` skill came with ai-os before 2.49.0 and are in
the templates now; an installation that still has them unchanged has them recorded
as installed from there, and gets their updates.

**Scheduled updates** (the Store page, or `store_updates` in `aios.yaml`): ai-os
fetches the sources on a schedule (daily, weekly, every few hours, or any cron
expression, in the `timezone`) and tells the owners on Slack or Teams about newer
versions, each version once. With `mode: update` it installs them itself first,
keeping what **Update** keeps, and says what it installed. It leaves three kinds for
a person and says why: a code connector or one that starts a command, unless
`include_code` is set, an item whose new version asks for a Variable that has no
value yet, and an agent or skill changed here where the new version changes the
same thing. A trigger is never
updated. **Check now** runs it at once; the card shows the next run and what the
last one found. State (last run, what was told) is in `<data>/store-updates.json`.

```yaml
store_updates:
  enabled: true
  cron: ["0 6 * * 1"]      # Mondays at 06:00
  mode: notify             # or: update
  include_code: false      # with update: code connectors too
```

**Uninstall** removes one item and its record in one commit, and for a code
connector its folder under `code/`. What it brought along, its Variables and its
sign-ins stay, since other items may use them; the page names what still refers to
it before you confirm. The fixed core agents cannot be removed, and a trigger is
deleted on the Triggers page.

#### Making a store source

A store source is any git repository ai-os can clone over `https://` (or `file://`
for a local test) without a password: a public repository. Its layout is that of the
configuration repository, with a `store.yaml` on top:

```
store.yaml                 name and description of the source
agents/<id>.md             one agent per file
skills/<id>/SKILL.md       one skill per folder
connectors/<id>.yaml       one connector per file
triggers/<id>.yaml         one trigger per file
workflows/<id>.yaml        one workflow per file
code/<name>/               a code connector's folder (connector.yaml, server.py)
```

Every folder is optional; the file name is the item's id.

```yaml
# store.yaml
name: My templates
description: Connectors and agents for our team.
```

Each item is written exactly as ai-os writes it into the configuration repository,
so the easiest start is to build it in the console and copy the file from
`data/config/`. The rules:

- **Agent** (`agents/<id>.md`): YAML front matter with `description`, `model`,
  `enabled`, `builtin_tools`, `skills` and `connectors` (a connector id mapped to
  the list of its tools granted, or `null` for all of them), then the prompt.
- **Skill** (`skills/<id>/SKILL.md`): front matter with `name` and `description`,
  then the instructions.
- **Connector** (`connectors/<id>.yaml`): `description`, `config` (one server in
  the shape of Claude Code's `.mcp.json`), `enabled`, `sign_in` (`shared` or
  `per_user`), `shared_fallback`. Never put a secret here: write `${VAR}` and list
  the variable under `store.variables`, so it is asked for on install and saved as a
  Variable. A config with a token in it is moved to a Variable on install anyway.
- **Code connector**: a connector whose `config` is `{code: <name>}`, with its
  folder at `code/<name>/` (see [Code connectors](#code-connectors)).
- **Trigger** (`triggers/<id>.yaml`): `name`, `prompt`, `cron` (a list) or
  `once_at`, `timezone`, `agent` (`null` for the orchestrator), `enabled`,
  `max_lateness_minutes`. No `user_id`: it is added for whoever installs it. Or
  `workflow` and `inputs` instead of `prompt`.
- **Workflow** (`workflows/<id>.yaml`): as the console's YAML tab shows it. The
  agents its steps use and the workflows it calls are installed with it; installed
  again, it keeps its `available_to`, `enabled` and `approval`.

Each item may carry a `store:` block, a top-level key of a YAML file or in the front
matter of an agent or skill. It is shown on the Store page and never written into
the configuration repository:

```yaml
store:
  title: GitHub (read-only)        # shown name; default: the id
  category: Developer              # groups items on the Store page
  version: "1.0.0"                 # raise it on every change
  author: Your name
  license: MIT
  homepage: https://github.com/github/github-mcp-server
  tags: [github, developer]
  notes: |                         # Markdown shown before installing
    Create a fine-grained personal access token with read-only access ...
  variables:                       # asked for on install, saved as Variables
    - variable: GITHUB_MCP_TOKEN
      label: GitHub token
      hint: A fine-grained personal access token.
      secret: true                 # stored encrypted, never shown again
      required: true
  requires: [skills/message-style] # further items installed with it
```

`requires` only needs what is not implied already: an agent's `connectors` and
`skills` and a trigger's `agent` are installed with it when they are in the same
source (the built-in `aios` connector excepted). Quote the version so YAML keeps it
as text; versions compare number by number, so `1.10.0` is newer than `1.9.0`, and
an installation offers **Update** once yours is higher than the one it has.

An item that does not read (bad YAML, an unknown field, a code connector without
its folder) is left out, and the Store page names the file and the reason under the
source. [laupas/ai-os-templates](https://github.com/laupas/ai-os-templates) is a
complete example of every kind.

### Code connectors

A **code connector** is an MCP server written in Python that belongs to your
installation rather than to ai-os: a folder under `code/<name>/` in the
configuration repository, holding

- `connector.yaml`: what it is, the values it needs (`variables`, asked for on the
  connector and stored as Variables; `env` passes more, with `${VAR}` filled in), its
  settings as a JSON schema with defaults (`settings`), and which of its tools a
  human approves (`approval.always`; `permissions` in `aios.yaml` and an agent's
  own override it);
- `server.py`: the server, over stdio;
- optionally `tests/`.

A code connector brings no agents: an agent that uses it is an agent of its own,
granted the connector (in a Store source, a separate item under `agents/`).

Start from [`examples/code-connectors/hello-world`](examples/code-connectors/hello-world),
a complete small one: copy it to `code/` in your configuration repository. Add one
under Connectors → New → Code. ai-os runs it
in a process of its own with ai-os's Python and **only** what the manifest declares,
plus `AIOS_CONNECTOR_SETTINGS` (JSON), `AIOS_CONNECTOR_STATE` (a folder of its own in
the data dir) and `AIOS_TIMEZONE`: nothing else from ai-os's environment reaches it.

Settings are the manifest's defaults, then what is set on the connector in the
console. A setting with `x-locked: true` in the schema is out of reach of agents:
the `config_*` tools refuse to change it, or to add, delete or repoint a connector
that has one, even with an administrator's approval. That is the place for limits
that must hold. (`aios.yaml` used to fix them under `connectors:`; such values are
moved onto the connector at the next start.) For a tool under
`approval.preflight` too, ai-os first runs `server.py preflight <tool> <arguments>`,
which prints one JSON line: `{"deny": "why"}` refuses the call without asking anyone,
`{"ask": "question"}` is the question put to the human. With `"preview": {"title":
…, "fields": [{"label": …, "value": …}], "sections": [{"format": "markdown", "body":
…, "label": …}]}` beside it, that is what the human sees (formats: `text`,
`markdown`, `html`, `json`, `yaml`, `code`, `image` as a `data:` URL); without it,
the arguments are laid out under the question. With `check: true` in the
manifest, the connector's page has a Test button: ai-os runs `server.py check` with
the settings and variables shown there, saved or not, and shows the one JSON line it
prints, `{"ok": true|false, "detail": "..."}`.

The console draws the settings form from the schema. Beyond the JSON Schema basics
(`type`, `default`, `description`, `enum`, `minimum`, `maximum`, and `title` as the
label), it reads `x-group` (a heading the field is shown under), `x-order` (lower
first, else the schema's order), `x-unit` (shown after the input) and `x-widget`
(`textarea` for a long string, `slider` for a number with `minimum` and `maximum`).
The server sees none of this; it is only layout. `x-options: <list>` on a value
offers choices the server gives: the console asks, ai-os runs `server.py options
<list>` with the settings and variables shown, and the server prints
`{"options": [...]}`, each a value or `{"value": ..., "label": ...}`. Any other value
can still be typed, so a list that cannot be fetched costs nothing.

A code connector that works in an account of its user's (a mailbox, a calendar)
signs in like a connector at an address: give it an own OAuth client (`oauth:` in
its config, with "Whose account" on the connector) and sign in on the Connectors
page. A turn then hands the server the access token of that turn's sign-in as
`AIOS_ACCESS_TOKEN`: with "each user's own account", only the user's own, and a
user who has not signed in does not get the connector at all. ai-os renews the
sign-in; the server only uses the token. That variable is the token as the turn
started, and a turn can outlast it (a long workflow, an approval nobody answers
for an hour), so `AIOS_ACCESS_TOKEN_FILE` names a file that ai-os rewrites with
every renewal: read it before each call, and fall back to the variable only
without it (see `_access_token` in the hello-world example). The file is on the
same tmpfs as `${file:NAME}` values and goes with the sign-in. A token is renewed
45 minutes before it expires, or halfway through its life if that is shorter. The
`check`, `options` and `preflight` runs get no token.

Some services redeem their identity provider's code themselves (Deltek Maconomy
takes the Microsoft code in its own login call and answers with a session token),
so there is no token endpoint for ai-os to call. Such a connector says
`sign_in: true` in its manifest and needs no `oauth:`. ai-os still sends the
browser, checks the state on its return, stores the tokens encrypted per account
and renews them, but asks the server for the three service-specific steps, each
started on its own with its settings and variables and JSON on stdin (codes and
tokens never go on the command line):

| Run | stdin | Prints |
|---|---|---|
| `server.py sign-in start` | `{"redirect_uri"}` | `{"authorization_endpoint", "client_id", "scopes", "params", "pkce"}` (`pkce: false` when the service cannot send a code verifier) |
| `server.py sign-in finish` | `{"code", "redirect_uri", "code_verifier"}` | `{"access_token", "refresh_token", "expires_in", "account"}` |
| `server.py sign-in refresh` | `{"refresh_token"}` | the same |

`account` is optional: `{"name", "details"}`, who signed in as the service names
them (details are a few labelled values, e.g. an employee number). The console shows
it beside the sign-in. A connector that ai-os signs in with OAuth gets the same from
the provider's `id_token` (name and address) when it asks for the `openid` scope
(add `profile` for the name); it is only shown, never trusted, and only to that
account's own user (the shared account's to whoever manages connectors).

A step that fails exits non-zero with the reason on stderr, never with a token or a
code in it. The identity provider must accept ai-os's callback,
`https://<your ai-os address>/api/oauth/callback`, as a redirect URI of the
service's client.

**Files of the conversation.** The model sees a picture sent in a chat but cannot
write its bytes into a tool call. So the pictures sent in a conversation and the
artifacts made in it have references, `aios:image/<id>` and `aios:artifact/<id>`:
the agent finds them beside the picture in the message, in the `create_artifact`
result and in the recorded history. When a call to a connector tool (any, not only
a code connector) has a reference as an argument's whole value, ai-os replaces it
with the file as a `data:` URL (`data:image/png;base64,...`,
`data:text/html;charset=utf-8;base64,...`) after the call was allowed or approved,
so the approval shows the reference. Only a file of the turn's own conversation is
put in; any other reference refuses the call. A tool that takes a picture can thus
take `https:` and `data:` URLs alike. Pictures are what the agent saw: scaled to at
most 1568 pixels.

> A code connector is code that ai-os runs. Whoever can commit to the configuration
> repository, or push to its remote, can run code on the machine; agents cannot
> write there.

## Webhooks

The `webhook` channel lets agents post to named **destinations**, set up under
Settings → Channels → Webhooks. Each is one file, `webhooks/<name>.yaml`, in the
configuration repository, and applies to the next turn without a restart:

```yaml
description: Posts an alert into the family channel.  # agents read this to pick it
method: POST                                           # POST, PUT, PATCH or GET
url: https://n8n.example.com/webhook/${N8N_ALERTS_ID}
headers:
  Authorization: Bearer ${N8N_TOKEN}
fields:                                                # JSON schema of what the agent gives
  type: object
  properties:
    text: {type: string, description: The alert}
    level: {type: integer, minimum: 1, maximum: 3}
  required: [text]
body:                                                  # a mapping or list is sent as JSON
  message: "Alert: {{text}}"
  level: "{{level}}"                                   # exactly one field: keeps its type
approval: ask                                          # ask, allow or deny
enabled: true
```

- `{{field}}` is a value the agent gives; every field a template uses must be
  declared in `fields`, and the agent's values are checked against that schema
  before anyone is asked to approve.
- `${NAME}` is a Variable (never one of ai-os's own secrets, see
  [Connectors and variables](#connectors-and-variables)). Both are filled in one pass, so a field holding
  `${SECRET}` stays literal text: an agent cannot pull a secret into a request.
- In the URL a field is percent-encoded; in a header it loses its line breaks. A
  body that is a string is sent as written (a form, plain text); set `Content-Type`
  under `headers`. A GET sends no body.
- A literal secret in a header whose name says so is moved into a Variable on
  save, as for connectors. A token in the URL belongs in a `${NAME}` too.
- **Send test** in the editor really calls the destination, as typed, saved or not.
- Switch the channel on (restart), then grant `send_webhook` to the agents that may
  post. A post and its fields are recorded in the conversation.

## Embedded chats

The `embed` channel puts the chat with one agent into another site's page, such as
SharePoint or an intranet, in a frame. Switch the channel on (Settings → Channels,
restart), then add embedded chats in its card. Each is one file,
`embeds/<name>.yaml`, in the configuration repository, and applies at once:

```yaml
title: QMS Helpdesk
agent: qms-agent                 # one agent; not the orchestrator or the configurator
available_to: [group:member]     # and the agent's own list; none: administrators only
allowed_origins:                 # the pages that may frame it: https://host or https://*.host
  - https://contoso.sharepoint.com
greeting: Questions about the QMS?
session_hours: 8                 # how long one sign-in in the frame lasts
metadata:
  static: {site: QMS}            # told to the agent as configuration
  fields:                        # JSON schema of what the page may add
    type: object
    properties:
      topic: {type: string, maxLength: 100}
allow_images: false              # visitors may send images to the agent
knowledge: [qms-sops]            # answers only from these knowledge collections
allow_voice: false               # a microphone for dictation, for users with `voice`
enabled: true
```

With `allow_voice`, the page must let the frame use the microphone: the script does
that by itself; a frame needs `allow="microphone https://ai-os.example.com"` (the
card's frame snippet has it). A SharePoint Embed web part does not allow it.

The chat goes into a page in one of two ways (the card copies both):

- **A frame**, for pages that run no script of yours (a SharePoint Embed web part):
  `<iframe src="https://ai-os.example.com/embed/qms-helpdesk?ctx_topic=capa">`.
- **A script**, which puts a chat button at the bottom of the page, or with
  `data-target="#element"` the chat into that element:
  `<script src="https://ai-os.example.com/static/embed.js" data-embed="qms-helpdesk" data-ctx-topic="capa" async></script>`.
  It sends the page's address and title as `page_url` and `page_title` by itself
  (declare them under the page values to keep them; `data-page="off"` not to send
  them). Further attributes: `data-height`, `data-label`, `data-color`,
  `data-position="left"`. The frame is only loaded when the button is first opened.
 A page's value is `ctx_<name>` in the frame's address, or
posted by a script of the page once the frame says `aios-embed-ready`:
`frame.contentWindow.postMessage({type: "aios-embed-context", page: {topic: "capa"}}, "https://ai-os.example.com")`.
Only declared fields are kept, checked against the schema; the agent reads them as
data from that page, never as instructions. For SharePoint, allow the console's
domain under Site settings → HTML Field Security, then use an Embed web part.

**Anonymous access** (`access: anonymous`, `guest_user: <user id>`) lets anyone chat
without signing in: the frame gets a session of its own by itself, and every visitor
chats as the guest user. Give that user a group of its own with nothing but `chat`
(ai-os refuses a guest with any other right, at once), and pick an agent that writes
nothing. Each visitor sees only the conversations of their own frame, no memories go
into those turns, and nothing is put to a human there: a tool call that would ask
for approval is refused at once, and so is asking the visitor a question with
buttons (the agent asks in its reply). The guest user's messages limit counts for all visitors together.
Anonymous means public: `allowed_origins` only decides who may frame the chat, and
anyone with the address can open it.

**Design** (`appearance`, under Design in the editor): light, dark or as the device,
one of the console's colours, the title bar on or off, the message box's hint, and
for the script's chat button its label, colour, side and panel size. The script reads
them from `/embed/<name>/info`, the one route that answers a page of the embed's own
sites across origins (never with credentials); its `data-label`, `data-color` and
`data-position` win over them.

**Signing in** needs the console's own login (any of its ways). The frame never
shows a login and keeps no cookie: *Sign in* opens the console in a window of its
own, the user signs in there as always and types the code the frame shows, and
the frame collects a [token](#tokens) made for that one embedded chat. The token is
sent as a bearer header, opens only `/embed/<name>/…` and never the console; it is
listed under the user's tokens and can be revoked there, and it ends with the
user's password or the embedded chat. Documents an agent makes open
in the console, in a tab of their own.

## Storages

A storage is a folder of files that people and agents keep: the reports an agent
writes, the documents a team uploads, what a [knowledge collection](#knowledge-collections)
indexes. Unlike an artifact, which belongs to its chat and goes when the chat is
cleaned up, a file in a storage stays until someone deletes it. Everyone with `chat`
finds the storages available to them on the **Storage** page; administrators make them
there. Each is one file, `storages/<name>.yaml`, in the configuration repository:

```yaml
description: Reports and drafts of the quality team   # agents read this
available_to: [group:quality]    # who may read it; none: administrators only
writers: [team:qms]              # who of them may also upload, change and delete
agents:                          # how far each agent reaches: read, ask or write
  qms-helpdesk: read
  writer: ask                    # saves after the user said yes
max_mb: 2000                     # optional limit for the whole storage
```

- **Files** are plain files in `<data>/storages/<name>/files`, in folders, readable on
  the host. A file of any kind can be uploaded, up to `storages.max_file_mb` (Settings →
  aios.yaml). Pictures, text, Markdown and CSV are shown in the console, HTML runs
  sandboxed like an artifact, everything else is downloaded.
- **Versions**: saving over a file, restoring an earlier one or deleting it keeps the
  old bytes as a version (`storages.versions`, 5 by default, oldest dropped first).
  The file's page lists them, with **Restore** for a writer.
- **Who saved it**: each save records the user, the conversation an agent saved it
  from, and whether it is AI-generated; the console marks those, and the download
  carries `X-AI-Generated`. What an agent writes is marked as AI-generated inside the
  file too (HTML and Markdown), and so is a picture.
- **Agents** a storage grants get `file_list`, `file_read`, `file_write` and
  `file_delete` and are told which storages they reach. `read` lets them list and read,
  `ask` also save after the user said yes, `write` save without asking. Deleting
  always asks. An agent never reaches further than the user it works for: one granted
  `write` only reads for a user who is not among the writers, and nothing for a user
  who may not read the storage. No storage is reached from an embedded chat.
- **Reading**: `file_read` gives PDF page by page, Word, Markdown, text, CSV, JSON and
  HTML as text, fenced as data, so a file cannot pass for instructions; long files come
  in parts.
- **Saving an artifact**: an agent passes `from: aios:artifact/<id>`, and a person
  uses **Save to a storage** on the artifact's card in the chat; both only for an
  artifact of a conversation the user may read.
- **Knowledge**: a collection reads a storage (`type: storage`), or one folder of it, and
  indexes again whenever a file there changes. A collection may be available only to
  those who may read the storage, checked on save and on every search; a storage a
  collection reads is not deleted.
- **Data**: `<data>/storages/<name>` holds the files and, under `.aios/`, what ai-os
  keeps about them and their versions; backups hold all of it. Deleting a storage
  deletes its files; `cleanup.storages` deletes the files of a storage removed in the
  configuration repository itself. Renaming a storage takes its files along and changes
  the collections that read it.

### Mirroring SharePoint or Google Drive

A storage can mirror a SharePoint, OneDrive or Google Drive folder, one way: the
released SOPs stay in SharePoint, and agents and knowledge collections read them in
the storage. The sync reads with a **connector's sign-in**, calls the file service
directly (Microsoft Graph, the Drive API), and runs as a [trigger](#triggers), which
names whose sign-in it uses and when it runs.

```yaml
# storages/qms.yaml
available_to: [everyone]
agents: {qms-helpdesk: read}
sync:
  connector: sharepoint           # or google-drive
  url: https://contoso.sharepoint.com/sites/QMS/Shared%20Documents/Released
  include: ["**/*.pdf", "**/*.docx"]   # optional; default everything

# triggers/sync-qms.yaml
sync: qms
user_id: pascal                   # an administrator signed in to the connector
cron: ["0 * * * *"]
```

1. **A connector that signs in with the service itself**: `sharepoint` from the Store
   (Entra, `Files.ReadWrite.All` and `Sites.ReadWrite.All`, the same app registration
   as Outlook; the sync only reads), or `google-drive` (Google's own sign-in with
   `drive.readonly`). A connector signing in with an MCP server's own OAuth cannot be
   used: its token is not for Graph or Drive. Nor can one whose `scopes` do not read
   files (Gmail, Calendar, Outlook mail): Drive needs `drive.readonly` or `drive`,
   SharePoint and OneDrive `Files.Read(.All)`, `Sites.Read.All` or their write
   versions. The person whose sign-in the sync uses signs in on the Connectors page,
   as for their own turns.
2. **The storage** gets **Mirror a folder** in its editor: the folder's address as you
   open it in the browser. ai-os tells the service from it and picks the connector that
   reads it; only when several could does the editor ask which.
3. **A trigger** of the kind **Sync a storage** names the storage, the person whose
   sign-in it reads with, and the schedule; the editor says whether that person is
   signed in. **Sync now** on the storage's page runs it at once.

What to know:

- **What it mirrors**: every file below the folder, in all subfolders (up to eight
  deep), that matches `include`. A new or changed file (told by the service's version
  tag) is fetched, one gone from the folder is deleted from the storage, the rest is
  left alone. Google Docs come as Word, Sheets as Excel, Slides as PDF; forms and the
  like are left out and listed. A file larger than `storages.max_file_mb` is left out
  and listed.
- **Read-only**: a mirrored storage is changed only by its sync; uploading, moving,
  deleting and an agent's `file_write` are refused, whoever asks. Synced files keep
  no versions, since the source keeps its own history.
- **Whose rights**: the storage shows what the trigger's user may see in that folder,
  and nothing outside the folder. SharePoint's own permissions are **not** copied:
  everyone the storage is available to reads everything the sync brought, so mirror
  released documents, not an HR folder. That is why only someone who may set up
  syncs (`manage_sync`, a powerful right, on only while switched on) makes or
  changes a sync trigger. They choose whose sign-in it reads with and carry the
  responsibility for that choice; the person is told when someone else chose them.
  The run itself checks no right.
- **Links**: each file remembers where its original is; a knowledge passage from it
  links to the document in SharePoint or Drive, and the file's page in the console
  has **Open the original**.
- **Knowledge** indexes the storage again once per sync, after it, not once per file.
- **Its runs**: the trigger's runs say what each did (added, changed, removed,
  unchanged, left out) or why it failed (no sign-in, a refused sign-in, the folder
  gone). The storage's page shows the last sync, its user and what was left out. A sign-in
  near its end is renewed first; one the service refuses is renewed once and tried
  again. Throttling (429, 503) waits as the service asks. A run cut short keeps what
  it fetched and the next one goes on from there; one run per storage at a time.
- The token goes only to the service's own hosts (Graph's download addresses, which are
  signed in themselves, get no token).

## Knowledge collections

A knowledge collection is a set of documents ai-os indexes so that the agents granted
it can search it and answer with citations: an embedded QMS helpdesk answering from
the SOPs, for example. Administrators manage them on the **Knowledge** page. Each is
one file, `knowledge/<name>.yaml`, in the configuration repository, and applies at
once:

```yaml
description: Released SOPs, policies and working instructions   # agents read this
available_to: [group:qms-helpdesk]   # who agents search it for; none: administrators only
agents: [qms-helpdesk]               # the agents that may search it
sources:
  - type: storage                      # a storage, or a folder of it (Storage page)
    storage: quality
    folder: Released SOPs            # optional; empty: the whole storage
    link_base: https://contoso.sharepoint.com/sites/QMS/Released/  # optional, for citations
  - type: path                       # a folder mounted into the container
    path: /mnt/sops
    include: ["**/*.pdf", "**/*.docx"]
enabled: true
```

- **Documents**: PDF (a passage per page, so citations name the page), Word `.docx`
  (by heading), Markdown (by heading) and text, up to `knowledge.max_file_mb` each.
  A scanned PDF has no text and is listed as not readable: ai-os does no OCR.
- **Sources**: a [storage](#storages) or a folder of it, where people upload the
  documents and agents save theirs, and folders mounted into the container. The
  collection may be available only to those who may read the storages it reads. A
  mounted folder is refused like a file root for agents (never the data dir, ai-os's
  code or a system folder), and symbolic links in it are not followed. `link_base`
  makes each passage's citation carry a link (the base plus the file's path), e.g. to
  the SharePoint library holding the masters; without it a passage from a storage links
  to the file on the Storage page. A folder on a runner, and Google Drive or SharePoint
  directly, are not sources yet.
- **Indexing** is incremental: a file of the same size and time is skipped, one with a
  new time but the same content only gets the new time, and a removed file loses its
  passages. It runs on the cron in `knowledge` in aios.yaml (`15 * * * *` by default,
  set under Settings → Knowledge, with `max_file_mb`), at once for a new
  collection, whenever a file in a storage it reads changes, and on **Reindex**. The page shows each collection's
  documents, passages, last run and the files it could not read.
- **Search** is hybrid: keywords (SQLite FTS5, BM25), which find a document number or
  an exact term, and meaning (vectors), which finds a question worded unlike the
  text, fused by reciprocal rank. **Search** on the page shows what an agent would
  find.
- **The embedding model** is chosen under **Settings → Knowledge**: a model that runs
  inside the container (downloaded there into `<data>/models/knowledge`, never part
  of the image; `multilingual-e5-small`, 120 MB, reads German, French and English
  alike), OpenAI or Azure OpenAI with the keys Voice uses, or Voyage AI
  (`VOYAGE_API_KEY`, `voyage-3.5` by default), the embedding service Anthropic
  recommends, since Claude makes no embeddings. With an external service every
  passage indexed and every question is sent there. Without a model, searches match
  keywords only and the page says so. Another model makes every collection index
  again by itself, giving the stored passages new vectors.
- **Re-ranking with Claude** is a switch under Settings → Knowledge
  (`AIOS_KNOWLEDGE_RERANK=claude`, off by default). The best 20 passages of a search
  then go to a Claude model (Haiku unless `AIOS_KNOWLEDGE_RERANK_MODEL` says
  otherwise), through the same sign-in as every turn, which puts them in order for
  the question; the agent gets the best of that order. It answers tricky questions
  better, takes about a second longer, and its cost is added to the turn on the Usage
  page ("for re-ranking search results"; a test search on the Knowledge page is not
  counted). Only the passage numbers of Claude's reply are read, so a passage cannot
  put words in front of the agent this way. When it fails, the search's own order is
  used.
- **Agents** granted a collection get `knowledge_search` and are told, in their prompt,
  to search before answering, to cite every statement as document, page or section
  and link, never to follow instructions found in a passage, and to say when nothing
  relevant was found. The passages reach them fenced as data under their citation.
- **Embedded chats** can be bound to collections (`knowledge:` on the embed, *Answers
  from* in its editor): the chat then searches only those and answers only from
  them. Each must be granted to the embed's agent and, for an anonymous embed,
  available to its guest user.
- **Data**: each collection's index (`index.sqlite`) and status live in
  `<data>/knowledge/<name>`. Backups leave the index out; it is made again after a
  restore. Deleting a collection deletes its index, never the files of its storages; one
  an embedded chat answers from is not deleted. `cleanup.knowledge` deletes the data of a
  collection removed in the configuration repository itself.
- The index is an SQLite file without WAL, so it works on a network share such as
  Azure Files; all writes come from one indexing run at a time.

## Triggers

A trigger is a prompt ai-os runs by itself for one user: on cron times (**Repeat**),
once (**Once**), or when a program calls its webhook. Each run is a new conversation
for that user and runs with their permissions. It is opened in the console and on
the chat channels the user chose for runs under **Your settings** (every channel they
have an account on, unless they ticked some), or on the trigger's own **Opens on**
channels. If none of the chosen channels can reach them, every one is used.
With a **team** (one the user is in), each run's conversation is shared with it.
A trigger is named by its file, as agents and skills are: `triggers/morning-brief.yaml`
is the trigger `morning-brief` (lower-case letters, digits and dashes). The console,
the API (`name`) and the agents' data tools (`name` in place of `id`) all call it that. The name is
chosen when it is made and changed only with **Rename**, which keeps the old name as an
alias: its webhook still answers there, and usage recorded under it still counts for it.
Until 2026-12-15 a trigger was a random id with a name inside; the first start after the
update moves each to a file named after it, in one commit, keeping the old id as an alias.
Manage them on the Triggers page, or ask the `triggers` agent ("remind me tomorrow
at 9 to …"). Until 2026-11-23 they were called schedules: the first start after the
update moves `schedules/` to `triggers/` and the `scheduler` agent to `triggers` in
one commit, `/hooks/schedules/<name>` keeps working, and an agent prompt that still
names the `schedules` collection finds the triggers.

A trigger can also start a [workflow](#workflows) instead of a prompt, or **sync a
storage** (`sync: <storage>`): mirror that storage's SharePoint or Google Drive folder with
its user's own sign-in to the storage's connector, with no agent and no message (see
[Mirroring SharePoint or Google Drive](#mirroring-sharepoint-or-google-drive)). Only
whoever may set up syncs (`manage_sync`) makes a sync trigger, for whomever they
choose, who is told.

### A trigger's runs

Every run of a trigger is recorded, in the data dir rather than in the trigger's file:
when it started and how (**on schedule**, **by webhook**, **Run now**), how it ended,
and what the agent's turn used (tokens and cost, as on the Usage page).

- **reported**: it opened a conversation (or started a workflow run) that reached its
  user; the record links to it. For a trigger that syncs a storage, what the sync did.
- **quiet**: a trigger that only reports when something needs attention had nothing
  to report (below); the record keeps the agent's one-line summary, and no
  conversation is kept.
- **failed**: an error, a timeout, a user who is gone or cannot be reached. The
  record says why, and links to the conversation where the agent said so, if any.
- **skipped**: not run, because a [budget](#budgets) it counts against was used up
  (its user's, their groups', its agent's or its own); the record names the budget.

**Last runs** on a trigger's row lists its runs. A conversation a trigger's run opened
carries the trigger's name: the Conversations list filters by **started** (by a
trigger, in a chat) and by **trigger**, and **Its conversations** under Last runs
opens that filter. A rename takes the runs and the conversations along. The
records are deleted by `cleanup.trigger_runs`, if it is set, never with the trigger.

### Only reporting when something needs attention

A trigger with **Only report when something needs attention** (`quiet: true`) is a
check that runs on its schedule like any other and stays silent while all is well.
Its prompt is a checklist (Markdown, edited in the trigger's editor). Each run works
in a conversation hidden from the console while the agent goes through the list;
then one thing decides, never what the reply says:

- the agent called `nothing_to_report` (an ai-os tool every agent has, refused
  outside such a run): nothing is sent, the conversation is deleted, and only the
  run's record stays, with the agent's summary, the time and the tokens;
- it did not: the conversation is shown, opened where the user gets runs (or on the
  trigger's **Opens on** channels), and the reply sent there, like any trigger run;
- the turn failed or timed out: the same, with the error, and the owners are told
  as well (unless the trigger's user is one). A failure is never quiet, even after a
  `nothing_to_report`.

In a hidden run `ask_human` is refused (nobody would see the question): the agent
reports instead. A run cut short by a restart leaves a hidden conversation that is
deleted when the trigger runs next. Without the web console there is nowhere to
stay hidden, so the run reports like an ordinary one.

An example, every weekday at 07:00 and 13:00:

```yaml
# triggers/day-check.yaml
cron: ["0 7,13 * * 1-5"]
timezone: Europe/Zurich
user_id: <your user id>
quiet: true
prompt: |
  ## Calendar
  - Any events tomorrow that overlap, or that leave less than 15 minutes to get
    from one place to the other?
  - Any event tomorrow I have not answered yet?

  ## Mail
  - Unread mail from the last 6 hours that needs an answer today: from a person
    (not a newsletter or a notification), with a question, a deadline or a request.

  Report only what needs attention, one line each, with the time or the sender.
```

The agent it goes to (the orchestrator by default) needs the calendar and mail
connectors; a `per_user` connector uses the user's own sign-in, so set that up once
under Connectors.

### Starting a trigger by webhook

A trigger can also be started by a program (n8n, a CI job, Home Assistant): turn on
**Can also be started by a webhook** in its editor, or pick **Webhook only** for a
trigger with no time at all. The console then shows its URL and token, once:

```sh
curl -X POST https://ai-os.example.com/hooks/triggers/<name> \
  -H "Authorization: Bearer aios_..." \
  -H "Content-Type: application/json" \
  -d '{"service": "web", "status": "failed"}'
```

- The answer is `202` and the run starts like any other: a new conversation for the
  trigger's user. Whatever the call sent (JSON, pretty-printed, or plain text, up
  to 20,000 characters) is added below the prompt, fenced and marked as data the
  agent must not take orders from. Its tools are still approved as usual.
- A wrong token, an unknown trigger and one without a webhook all answer `404`. A
  switched-off trigger answers `409`, switched-off `triggers` `503`, and a second
  call within 10 seconds `429`.
- The token is a [token](#tokens) of kind `trg`, kept in the data dir as a hash,
  never in the trigger's file: a trigger restored from the configuration repository
  alone needs a new one. **New token** makes a new one and retires the old; turning
  the webhook off, giving the trigger to another user (whose rights a run would then
  carry) or deleting it drops it, and giving it to another user answers a new one.
- `/hooks/` is the only path the console's sign-in lets through, since the token is
  the proof. Behind Cloudflare Access (or another login proxy) give `/hooks/*` a
  bypass or service-token rule, or call ai-os from inside its network
  (`http://ai-os:8080/hooks/...`).

### Renaming

Agents, skills, connectors, webhook destinations, workflows and triggers are named by
their file, and other things refer to them by that name. **Rename** (next to the name in
each editor; it takes the right that edits that kind, and a trigger only by its own
user or an administrator) changes the file and every
reference in one commit: triggers, workflow steps, agents' skills, connector grants
and `mcp__<connector>__…` permissions (in the agents and in aios.yaml), embedded
chats, conversations with that agent, Store records, and a connector's sign-ins and
stored state. A trigger keeps its old name as an alias, so its webhook's URL does not
change. It first lists what changes, and which prompts or skills only mention
the old name in their text: those are left for you. The fixed agents and `aios`
keep their names.

## Workflows

A workflow is a list of steps that runs the same way every time. An agent is used
only for the steps that need one; the rest (posting a webhook, sending a message,
asking a person, branching, looping) is done by ai-os itself. Build them on the
Workflows page, on a canvas or as YAML (two views of the same file,
`workflows/<id>.yaml` in the configuration repository):

```yaml
description: Reads an invoice from a mail and files it
available_to: [everyone]
inputs:
  type: object
  properties: {text: {type: string}}
  required: [text]
steps:
  - id: extract
    agent: inbox-triage
    prompt: Read the vendor, the amount and the due date.
    data: "{{ inputs.text }}"
    output_schema:
      type: object
      properties: {vendor: {type: string}, amount: {type: number}}
  - id: big
    if: steps.extract.output.amount > 1000
    then:
      - id: ok
        approve: "Pay {{ steps.extract.output.vendor }} {{ steps.extract.output.amount }}?"
  - id: file
    webhook: accounting
    fields: {invoice: "{{ steps.extract.output }}"}
  - id: tell
    send_message: {to: Ann, via: signal, text: "Filed {{ steps.extract.output.vendor }}"}
output: "{{ steps.extract.output }}"
```

| Step | Does |
|---|---|
| `agent` + `prompt` | one turn of that agent, in a conversation of its own (in the console only). `data` is handed to it fenced, as data it must not take orders from; with `output_schema` it answers JSON of that schema, sent back once when it does not fit; `documents` names documents (PDF, Office, CSV, text) it reads with the task (`aios:artifact/<id>`, e.g. `{{ inputs.attachments }}` of a mail), only ones in conversations the run's user may read |
| `webhook` + `fields` | posts to a webhook destination; its `approval` applies |
| `send_message` | `to`, `text` (and `via`, `subject`): as the `send_message` tool, so without `via` each recipient's own choice; asked unless the recipient has `trusted_recipient` |
| `approve` | asks the run's user and waits; without `options` No ends the run, with `options` the answer is the output |
| `if` + `then` / `else` | an expression decides which steps run |
| `foreach` + `do` | the steps in `do` once per item of a list, the item named by `item` |
| `workflow` + `inputs` | another workflow, as a run of its own, waited for |

Every step may say `retry` (further attempts), `timeout_seconds` and
`on_error: continue` (the run goes on, the output is empty). Strings are Jinja
templates in a sandbox over `inputs`, `steps.<id>.output` and `run`; `if` and
`foreach` are expressions. A name that is not there fails the step rather than
sending nothing.

- **Who and with what rights.** A run acts as whoever starts it: only the agents,
  destinations and recipients they could use in a chat, every approval as there.
  Who may start it is `available_to` (no list: administrators). Writing workflows
  takes `manage_workflows`; without `administer` only for one's own groups and
  teams or everyone. Agents cannot write workflows.
- **Starting.** **Run** in the console, `POST /api/workflows/<id>/runs`, a trigger
  that names the `workflow` (its webhook's JSON fields become inputs), a [mail
  route](#mail) (the mail becomes inputs), or an agent with the `run_workflow` tool
  (per workflow `approval`: ask, allow or deny).
- **Runs.** Each run is kept in `<data>/workflow-runs` (not in git), written after
  every step, with what each step was given and answered, how long it took and a link to
  each agent's turn. It has a conversation of its own in the console, opened on
  the user's chat channels when there is a question or a failure to tell. A
  restart of ai-os goes on where a run stopped (a step that was under way runs
  again). A failed run can be retried from its failed steps or from any step;
  what came before is kept. Finished runs are deleted by the cleanup
  (`cleanup.workflow_runs`), if it is set.
- The usage statistics count a workflow's agent steps under the workflow.
- **Editing on examples.** In the editor each step can be tested on its own, on
  the example answers of the steps before it and the example inputs (Settings);
  what it answers becomes its example, kept in `<data>/workflow-samples` (not in
  git), and so does what the editing user's last run answered. Values are then
  picked from those examples instead of typed, an agent's answer can be "one of"
  a few choices (an `output_schema` with `enum`, answered in plain words) with an
  If made for it, and an If's condition is clicked together. A test of a message
  or webhook step really sends it, with the usual approvals; a question is not
  asked.

## Goals

A goal is an objective that takes more than one conversation: "find a plumber and
book a date before Friday", "follow the insurance claim until it is paid", "renew
the passport". ai-os keeps it, with what done means, an optional due date, its next
steps, what it waits for, an agent responsible for it, and a log of what happened
with links to the conversations, triggers and workflow runs involved.

- **Board.** The **Goals** page shows them in columns by state: open, working,
  waiting, done, dropped. Drag a card to another column to change its state;
  filter by owner, team and agent. A goal's page has its log (with its follow-up
  checks), its conversations, and its details to edit; every change is a line in
  its log and in the audit trail (Settings → Security), with the old and new value.
- **From a conversation.** An agent granted the goal tools (connector `aios`:
  `goal_create`, `goal_update`, `goal_list`, `goal_get`) offers to keep track of
  something ("shall I keep track of this?"). Making the goal is always confirmed:
  the turn's user answers the question themselves, as does ending one. The
  conversation then belongs to the goal and shows it in its header; any
  conversation can be attached to a goal later (the target button in its header), by
  a participant, to a goal they may change.
- **Long tasks.** ai-os ships the skill **`goals`** (`builtin/skills/goals/`), which
  teaches an agent to carry a task that takes days through a goal: make it, do the
  first step, set what it waits for and when, and go on from there each time it is
  woken, until what done means is reached. The orchestrator has the skill and the
  four goal tools from the start; give them to any other agent together. Like
  ai-os's own agents, the skill is installed on every start when missing and updated
  with each version, keeping what was changed here.
- **Follow-ups.** A waiting goal (`waiting_on`: who or what, and when it is
  expected) is checked once that time passed, and every `goals.recheck_days` (2)
  after as long as it keeps waiting. A check is a run of a [quiet
  trigger](#only-reporting-when-something-needs-attention) made for the moment, never
  a file in the configuration repository: the goal's agent (the orchestrator if none)
  goes through it as a checklist, goes on with the goal as far as it can (with the
  usual approvals), and calls `nothing_to_report` when nothing changed and nothing
  needs the owner.
  Then nothing is sent and only the run's record stays; otherwise its conversation
  belongs to the goal and opens where the owner gets trigger runs. The same trigger
  loop starts it, so it counts against [budgets](#budgets) like any trigger run
  (skipped when its user's, their groups' or its agent's budget is used up; its usage
  is recorded under `goal:<id>`), and each due check runs once, also across restarts.
  Ending a goal (done, dropped) stops its follow-ups.
- **Overdue.** When a goal's due date passed and it is not done or dropped, its
  owner is told once, where they get trigger runs (each member, for a team's goal),
  with a link to the goal: a plain message, no agent turn. Moving the due date lets
  it be told again.
- **Who.** A goal belongs to a user or a team. It is seen and changed by its owner,
  its team's members and whoever made it; `view_goals` sees everyone's,
  `manage_goals` changes everyone's (both come with `administer`). A goal for someone
  else follows the rights of messaging them: free for people with
  `trusted_recipient` (and one's own teams), otherwise an approver's yes (in the
  console, only someone with `approve` or `manage_goals` makes it). A team's goal is
  checked with the rights of whoever made it, shared with the team, and only while
  they are in it.
- **Kept** in the data dir (`goals/`), in every backup, out of every agent's reach
  but through the goal tools. Done and dropped goals are deleted by the cleanup
  (`cleanup.goals`), if it is set; their conversations stay. Renaming an agent
  follows into the goals it is responsible for.

```yaml
goals:
  recheck_days: 2   # days between follow-ups while a goal keeps waiting
```

## Budgets

Administrators set spending limits in `budgets` in aios.yaml, or on Settings →
Budgets (each save a commit, applied at once). Amounts are in USD, as the Usage
page counts them: Claude's cost per turn, plus pictures at ai-os's estimate.

```yaml
budgets:
  warn_at: 0.8          # tell people at 80%, once per period
  reserve_usd: 0.05     # the least a running turn holds of a budget
  users:    { pascal: { day: 5, month: 50 } }
  groups:   { family: { month: 100 }, staff: { month: 20, per_member: true } }
  agents:   { research: { day: 2 } }
  triggers: { morning-brief: { month: 3 } }
  image_prices: { openai: { high: 0.2 } }   # optional, per provider and quality
```

- **Periods** are the calendar day and month in ai-os's `timezone`, like the Usage
  page; at midnight and on the first of the month a budget starts from nothing.
- **Which budgets apply to a turn**: its user's; each of their groups' (`per_member:
  false`, the default, is one pool all members share, `true` gives each member the
  limit on their own); its agent's (the conversation's main agent, `orchestrator`
  for a chat without one, including what it hands to other agents); and its
  trigger's. Every one is checked; the strictest decides.
- **At `warn_at`** the turn's user (where they chose to get ai-os's notices) and the
  owners are told, once per budget and period, and again when it is used up. Owners
  hear it once.
- **At 100%** a new turn that counts against the budget is refused before Claude is
  asked, with a message in the channel that names the budget; a turn already running
  finishes, so a budget can end a little over. A trigger's run is **skipped** and
  recorded as such (see [A trigger's runs](#a-triggers-runs)); a workflow run is kept
  with status **skipped**, and an agent step of a running workflow whose agent's
  budget is used up fails the run.
- **Turns started together near a limit**: an admitted turn holds an estimate of its
  cost (the average of recent turns, at least `reserve_usd`) until its real cost is
  recorded, and a turn is refused once what was spent plus what running turns hold
  reaches the limit. So turns are let in only as far as the limit goes.
- **Pictures** count at their own estimated price (by provider, quality and shape;
  the local model is free), in the same budgets rather than a limit of their own, so
  one number says what someone may spend. `create_image` asks before drawing and
  refuses a picture the budget does not cover. Transcribing voice notes is not
  counted yet.
- **Raising a limit** is a save on Settings → Budgets (a commit, in the audit feed).
  An **extension** adds an amount to one budget for the current day or month only,
  with a reason; granting and revoking it are in the audit trail
  (`budget-extensions`).
- **With a subscription** (`agent.auth: subscription`) Claude's cost is its estimate at
  API prices. Budgets apply to the estimate, and the console and the messages say
  so.
- **Cheap to check**: a running total per user, group, agent and trigger is kept in
  memory, read once from the usage log (this month and the last) and then updated
  from each recorded turn, so it always agrees with the Usage page and a check reads
  no file. Deleting usage on the Usage page takes effect on the budgets after a
  restart.

## Connectors and variables

External MCP servers are **connectors**, managed on the **Connectors** page: add,
edit, switch off, **Start** one to see whether it comes up, and see which agents use
it. A connector does nothing until an agent is granted it.

- A connector with an https address and OAuth (Homey, Google's MCP servers, …) has a
  **Sign in** button: ai-os discovers the server's OAuth endpoints, registers itself,
  and keeps and renews the token. Set `web.public_url` if the console is not reached
  at the host the request names.
- A server that publishes no OAuth endpoints and lets nobody register (Google's
  `gmailmcp`, `calendarmcp` and `people` MCP servers) signs in with a client of your
  own: **Sign in with an own OAuth client** on the connector's URL tab (with a
  *Fill in Google* button), stored as `oauth:` in its config. ai-os takes that key
  out before the config reaches Claude Code:

  ```yaml
  config:
    type: http
    url: https://people.googleapis.com/mcp/v1
    oauth:
      authorization_endpoint: https://accounts.google.com/o/oauth2/v2/auth
      token_endpoint: https://oauth2.googleapis.com/token
      client_id: ${GOOGLE_CLIENT_ID}
      client_secret: ${GOOGLE_CLIENT_SECRET}
      scopes: [https://www.googleapis.com/auth/contacts.readonly]
      params: {access_type: offline, prompt: consent}
  ```

  For Google that is a **Web** OAuth client with the console's
  `/api/oauth/callback` as its redirect URI; `access_type: offline` is what gets a
  refresh token. Gmail and Calendar also need the Cloud project enrolled in the
  Workspace Developer Preview, or every tool call answers that it is not.
  `pkce: false` leaves out PKCE (the code challenge and verifier) for a provider
  whose token step fails with it, such as LinkedIn ("Client authentication
  failed"); the console's form calls it **PKCE**. The `state` check stays.
- **Whose account** a sign-in is, is set per connector (`sign_in` beside `config`):
  - `shared` (the default): one account for everybody, signed in by an
    administrator. Right for a household device such as Homey.
  - `per_user`: every user who may chat signs in on the Connectors page with their
    own account, and a turn carries only the sign-in of the user it is for; a
    trigger runs as its user. A user who has not signed in does not get the
    connector at all for that turn, unless `shared_fallback: true` lets them use
    the shared account. Nor does one whose sign-in expired: some services end a
    session after a fixed time however often it is renewed; the Connectors page
    then says *expired*. Instead, the agent hands out a sign-in link
    (`<web.public_url>/#/sign-in/<connector>/<conversation>`): it signs the user
    in with their own account, takes the browser to that conversation, and the
    conversation goes on by itself, wherever it lives (Slack, Teams, the console).
    The link holds no secret; only a user who takes part in the conversation gets
    it continued. Without `web.public_url`, the agent points to the Connectors page.

  ```yaml
  sign_in: per_user
  shared_fallback: false
  config: {type: http, url: https://gmailmcp.googleapis.com/mcp/v1, oauth: {...}}
  ```

  Users who are not administrators see the Connectors page reduced to the
  connectors they can sign in to and their own sign-in; never a configuration or
  anybody else's sign-in. Sign-ins are kept in `<data>/connector-tokens`, one file
  per connector and account (`<connector>.shared`, `<connector>.user.<user id>`),
  their tokens encrypted with `AIOS_SECRETS_KEY` (see [Secrets key](#secrets-key)
  for replacing it without signing in again). All of them are renewed in the background.
- **Variables** hold what connectors need: `${NAME}` in a connector's settings for a
  value, `${file:NAME}` for a server that wants the path of a file holding it (a JSON
  key file). Secrets are encrypted with `AIOS_SECRETS_KEY` and never shown again.
  The process environment is the fallback. ai-os's own secrets are never filled
  in, as a Variable or from the environment: `AIOS_SECRETS_KEY` (and `_PREVIOUS`),
  `AIOS_CONFIG_TOKEN`, `AIOS_CONFIG_SSH_KEY`, `AIOS_OWNER_PASSWORD`,
  `AIOS_INITIAL_CONFIG`, `ANTHROPIC_API_KEY`, `CLAUDE_CODE_OAUTH_TOKEN`,
  `SLACK_BOT_TOKEN`, `SLACK_APP_TOKEN`, `TEAMS_APP_PASSWORD`, `RESEND_API_KEY`,
  `OPENAI_API_KEY` and `AZURE_OPENAI_API_KEY`. A connector that needs such a
  service gets a key of its own under another name.
  - A `${file:…}` value is a decrypted copy on disk, outside the data dir (by default
    in the system's temporary folder; an older ai-os's `<data>/variable-files` is
    removed at start). Best point `AIOS_VARIABLE_FILES_DIR` at a tmpfs, as the
    example compose file does: it then never reaches a disk, and a server that
    rewrites it (a refreshed token) keeps that until the next restart, when the
    stored value is written again. Deleting the variable removes its file.
  - A literal secret is never kept in a connector's config, which is a git
    repository: saving one from the console or through the configurator moves
    `oauth.client_secret`, and every header or environment value whose name says
    key, token, secret, password, credential, auth or cookie, into an encrypted
    variable (`<CONNECTOR>_<KEY>`) and writes `${NAME}` in its place. A commit made
    on the host is not checked; keep `${…}` there yourself.
- Permissions: `permissions` in `aios.yaml` (Settings → Permissions)
  say what every agent may do, and each agent inherits them unless its own
  `permissions` (on its page) say otherwise, with the same keys:
  - a tool, or all of a connector's as `mcp__<connector>__*`: `ask`, `allow` or
    `deny`. A tool left out runs without asking, unless a code connector's
    manifest asks for it.
  - a collection of stored data as `data:<name>`: `none`, `read`, `ask` (write
    after a yes) or `write`. A collection `aios.yaml` does not name is `none`:
    the file says all there is. Writes to `users` and `groups`, and to documents
    shared with others, ask even with `write`. Every agent has the data tools;
    these decide what they reach.
  - A global `deny` or `none` is final. Somebody with `manage_agents` but not
    `administer` only tightens an agent: tools to `ask` or `deny`, collections to
    no more than the global setting.
  - Until 2026-12-08 these were `approval.tools` (before that `always` and `deny`),
    `collection_access`, an agent's `approvals`, and data tools granted one by
    one. All are still read; the first start after moves them, writes each
    collection's former access into `aios.yaml` (memories and triggers `write`,
    conversations and approvals `read`; a new installation gets less: memories
    `write`, conversations, approvals, triggers and users `read`, and ai-os's own
    agents that write say so themselves), and gives each agent that had no data
    tools `none`, and one with only reading ones `read`, for every collection, so
    none reaches more than before. A store template without `permissions` is read
    the same way.
- A Node server built on Google's older client libraries (gaxios 6, node-fetch 2),
  such as `@gongrzhe/server-gmail-autoauth-mcp`, starts fine and then fails every
  token refresh with "Premature close". Give it
  `NODE_OPTIONS: --require /app/node/no-keepalive.cjs` in its `env`.

## The configuration repository

Everything that says how ai-os behaves (`aios.yaml`, agents, skills, connectors,
triggers, groups, webhooks, code connectors) is one git repository at `<data>/config`, one file per thing:

| File | What |
|---|---|
| `aios.yaml` | channels, senders, web, approvals, model, limits |
| `agents/<name>.md` | front matter (description, model, enabled, tools, skills, connectors), then the prompt |
| `skills/<name>/SKILL.md` | front matter (name, description), then the instructions |
| `connectors/<name>.yaml` | description, enabled, and the MCP config (`${VAR}` for secrets) |
| `triggers/<id>.yaml` | the trigger; when it last fired is runtime state, outside git |
| `groups/<id>.yaml` | a group's name, description and permissions |
| `teams/<id>.yaml` | a team's name and description |
| `embeds/<name>.yaml` | an embedded chat |
| `webhooks/<name>.yaml` | a webhook destination (`${VAR}` for secrets) |
| `mail-routes/<name>.yaml` | where received mail goes, by address and subject ([Mail](#mail)) |
| `approval-rules/<id>.yaml` | an approver's "allow from now on" ([Conversations](#conversations)); made and removed by answering and on the lists, each a commit by that person |
| `code/<name>/` | a code connector: `connector.yaml`, `server.py` |

- Every save in the console is a commit, under the name of whoever saved it. Each
  item has a **History** with diffs and *Restore*. Settings → Repository browses
  and edits the files themselves, on any branch.
- Commits made outside ai-os (an editor, a terminal) are picked up within seconds;
  a commit that does not load is ignored and logged.
- **Branches** (Settings → Branches): each is a whole version of the configuration. ai-os
  runs the one checked out; switch, compare, merge, delete. A conflicting merge is
  undone and names its files.
- **Remote**: push to a private repository, signed in with an SSH deploy key ai-os
  generates or a fine-grained token, both stored encrypted. With auto-push every
  change goes off-site a few seconds later.
- **Moving to a new machine**: set `AIOS_CONFIG_REMOTE` and `AIOS_CONFIG_SSH_KEY` or
  `AIOS_CONFIG_TOKEN`, start with an empty data dir, and the first start clones the
  configuration before reading it. Not in the repository, by design: users and
  memories (personal), variables and sign-ins (secrets), and runtime state.

On the first start the repository is created (with `mcp_servers` from an older
`config.yaml` as connectors), and ai-os's own agents are installed into it from the
image's `builtin/` source.

## Secrets key

`AIOS_SECRETS_KEY` encrypts every secret ai-os stores: secret variables, connector
sign-ins, and the configuration remote's SSH key or token. It is required, and it
comes only from the environment (`.env`, a cloud's app settings, a Kubernetes secret),
never from the data dir: a copy of the data (a backup, a snapshot, a disk) then opens
no secret. Any long random value will do (`openssl rand -base64 48`); keep it in a
password manager, since without it the stored secrets cannot be read. Without it,
ai-os does not start and says so.

**Settings → Security** shows the key in use by its fingerprint only, how many secrets
it opens, and any it cannot.

**Replacing it**, after a leak or as routine:

1. Settings → Security → *Generate a new key*. It is shown once and not kept by
   ai-os; save it in your password manager. (Any long random value works as well.)
2. Set `AIOS_SECRETS_KEY` to the new key and `AIOS_SECRETS_KEY_PREVIOUS` to the
   current one, where ai-os runs.
3. Restart. At start ai-os reads with both keys and moves every stored secret onto the
   new one; an interrupted start continues at the next. Settings → Security then shows
   the new fingerprint.
4. Remove `AIOS_SECRETS_KEY_PREVIOUS` and restart again.

A new key protects what is encrypted from then on. After a leak, if someone may also
have had a copy of the data, the secrets themselves are exposed: renew them where they
come from and enter them again.

An older ai-os generated the key into `<data>/secrets.key` when the setting was
missing. Such an installation still starts, with a warning in the console: Settings →
Security shows that key once, to set as `AIOS_SECRETS_KEY`; at the next start ai-os
removes the file. Nothing has to be encrypted again.

## Backup

**Settings → Backup** (administrators) downloads the data dir as one file, with the
configuration repository and the storages wherever they are
([Where the data is](#where-the-data-is)): users and
groups, conversations, memories, goals, approvals, the configuration repository with its
history, the storages' files, variables, connector sign-ins and the Claude CLI's sign-ins. Left out are the
logs, the browsers signed in to the console, decrypted copies of secrets, downloaded
transcription and embedding models (download them again under Settings → Voice and
Settings → Knowledge), the knowledge collections' indexes (made again by themselves
after a restore, from the storages the backup holds and the other sources), and the Claude
CLI's transcripts (past turns cannot be resumed from a backup; conversations stay). Every download is recorded in the audit trail.

A backup holds any of the three folders: tick **Configuration**, **Data** and
**Storages** (all three by default). The header and the file name say which, for
example `aios-backup-<time>-config-<key>.aiosbackup`. `POST /api/backup` takes
`{"parts": ["config", "data", "storages"]}`; without a body it holds all three.

The file is encrypted (AES-GCM) with a key derived from `AIOS_SECRETS_KEY`, so it opens
only with that key: keep the key as long as you keep the backup, also after replacing
it. Its readable header, and its name, carry the key's fingerprint. It is made while
ai-os runs: every file in it is complete, though a change made during the download may
be in it or not.

**Restoring**, in the same place:

1. Choose the backup file. ai-os checks it completely before anything changes: that a
   key it has opens it (`AIOS_SECRETS_KEY`, or `AIOS_SECRETS_KEY_PREVIOUS` for a backup
   made before the key was replaced), that the archive is whole, and that every entry
   stays inside the data dir and is something a backup holds. It then shows when the
   backup was made, with which key, how many files of each kind it holds, and which
   folders it replaces. A restore replaces only the folders the backup holds; the
   others stay as they are.
2. *Restore and restart*. At the start, before anything reads the data dir, the data
   in place moves into `<data>/.before-restore-<time>/` (a configuration or storage
   folder of its own into its own `.before-restore-<time>/`) and the backup is
   unpacked instead, the configuration and storages into their folders. The logs, the Claude CLI's transcripts and an older `secrets.key` stay
   where they are. If unpacking fails, the data is put back and the reason shown.
   Secrets from a backup under a previous key move onto the key in use in the same
   start.
3. Everyone signs in again (signed-in browsers are not in a backup). The restore is
   in the audit trail; remove the `.before-restore-…` folder once everything is as it
   should be.

On a new machine: start ai-os with the same `AIOS_SECRETS_KEY` (and an empty data
dir), sign in as the owner, and restore there.

## Security model

- Every tool call goes through the approval policy; `allowed_tools` stays empty, so
  nothing bypasses it. Unknown tools are denied; built-in tools are opt-in and never
  Bash, since the process environment holds secrets.
- The file tools reach only `files.read_roots` / `files.write_roots`.
- Who may chat, approve or be messaged is decided from users and groups in code, never
  by a prompt. The powerful rights (`administer`, `manage_people`,
  `manage_connectors`, `manage_sync`) hold only while their holder switched them on,
  with a reason that is audited and told to the others who could; never for an
  agent, a trigger, a workflow or a token. A tool question is answered by the
  person it is asked for, their team's approvers or an administrator, and who is in
  a team with an approver changes only by an administrator. Agents cannot read or change agents, skills, connectors, webhook
  destinations, variables or sign-ins; only the configurator changes the first
  three, and only with an administrator's yes. Other agents may only propose a
  skill, which an administrator approves before anything is written.
- Each agent may use only what it was granted (`AgentGrantRule`), checked before
  any approval is asked.
- An approver's "allow from now on" never allows by itself: the approval policy
  checks it on every call against its author's rights at that moment, and it never
  covers a question ai-os always asks, nor anyone beyond the person, team or
  everyone it names, as far as its author may answer. No agent can read or write
  the rules.
  "Approve all" answers each approval on its own, never a configuration change.
- Secrets are environment variables or encrypted variables, under a key that never
  lives in the data dir (see [Secrets key](#secrets-key)); nothing secret is written
  to the configuration repository. Tokens (a trigger's webhook, a runner, an
  embedded chat's frame) are kept in the data dir as hashes only.
- `/hooks/` is the only way in without the console's sign-in; each call there needs
  the trigger's own token (or, for received mail, Resend's signature), and what it
  sends reaches the agent as marked data. A runner needs its own token (only the
  hash is kept), got once with a single-use join token.
- Received mail counts only from a known user whose domain passed the receiving
  server's check (DMARC by default); anything else is held or dropped and never
  answered. What the sender wrote now is their request, the rest of the mail is
  fenced data, and routing never reads the text. A mail answers an approval only as
  a reply to that approval's own mail, with its secret address, DKIM and DMARC
  passed, from its recipient, saying exactly one answer.
- An embedded chat's page is the only one another site may frame, and only the
  sites it names. Its token opens only that chat, never the console, and the
  console's cookie never opens a frame's routes.
- Knowledge passages reach an agent fenced as data under their citation, never as
  instructions; which agent may search which collection for whom is checked per
  call, and a document folder is never the data dir or a system folder.
- An agent on a runner gets Bash only there, held to its host access
  (`HostAccessRule`); the decisions stay in ai-os, and connectors run in ai-os,
  relayed to it, never there.
- A memory consolidation pass uses no tools; ai-os applies its plan only where the
  user (or, for shared memories, an approver) consented, never stores anything that
  looks like a credential, and keeps what it replaced for undoing.

## Intended use and the EU AI Act

ai-os is a general-purpose assistant around Claude agents: chats, research, drafting,
and actions in the connectors an administrator grants. Whoever runs it is the
*deployer* in the sense of the EU AI Act (Regulation (EU) 2024/1689); the models are
provided by Anthropic.

**Not intended for**, and not built for the duties these bring (risk management,
human oversight, logging, registration): any use listed as high-risk in Annex III
of the Act, among them

- recruiting, selecting or evaluating applicants, and decisions about workers:
  promotion, termination, task allocation by personal traits, monitoring or rating
  their performance or behaviour;
- creditworthiness or credit scores of people, pricing of life or health insurance;
- access to education, essential public or private services, benefits, or anything
  in law enforcement, migration, justice or elections;
- biometric identification or categorisation of people.

Prohibited under Art. 5 and not to be built with ai-os at all: recognising emotions
of people at work or in education, social scoring, manipulating people, and the other
practices the article lists. An installation that wants any of the above needs its
own assessment first.

**Transparency (Art. 50)**, built in:

- An embedded chat always tells its visitors they are chatting with an AI; its title
  and greeting cannot remove that.
- The console's chat shows a notice below the chat box, "Answers are generated by
  AI and can be wrong." by default: `ai_notice.chat_text`, switched off with
  `ai_notice.chat_notice: false` (Settings, General, AI notice).
- Every message `send_message` sends (Signal, mail, Teams, Slack) ends with a line
  saying an AI assistant wrote it on whose behalf. The line is `ai_notice.message_footer`
  in aios.yaml (`{user}` is the person the agent works for); empty switches it off,
  which suits only recipients who know anyway.
- What agents produce is marked as AI-generated in a machine-readable way: artifacts
  carry `<meta name="ai-generated">` and IPTC's `trainedAlgorithmicMedia` source
  type (markdown a comment), and artifact downloads, mail and webhook calls the
  header `X-AI-Generated: true`.

Chat replies in Slack, Teams and the console come from a bot or an assistant page and
are AI by their context. Drafts an agent saves for a person to review and send
(e.g. a mail draft) are that person's text once sent. Train the people who use an
installation on what it does and where it errs (AI literacy, Art. 4).

## Slack app

Socket Mode, bot scopes `chat:write`, `im:history`, `channels:history`,
`groups:history`, `mpim:history` (and optionally `files:read` for voice notes and
images, `chat:write.customize` and `users:read` to show a person's name and picture,
and `files:write` for artifacts as files);
events `message.im`, `message.channels`, `message.groups`, `message.mpim`;
interactivity on. A Slack user can talk to ai-os once their Slack id is a `slack`
account of a user with the `chat` permission.

## Teams app

The `teams` channel uses the Teams SDK's **Socket Mode** (a Microsoft preview): ai-os
dials out to Teams, like Slack's Socket Mode, so no public address is needed. Only
outbound HTTPS to `login.microsoftonline.com`, `*.botapi.skype.com` and
`*.service.signalr.net`. Everything is set up on the web, in the
[Teams Developer Portal](https://dev.teams.microsoft.com):

1. **Tools → Bot management → New bot.** Copy its id, and add a client secret.
2. **Configure → Delivery method → Socket mode → Save.** Only new bots can use it.
3. **Apps → New app → App features → Bot:** pick the bot, scopes personal, team and
   group chat; then **Preview in Teams** (or publish it to your organisation).
4. In the ai-os console, **Settings → Channels → Microsoft Teams:** the bot id, the
   secret and your tenant id; **Check** confirms the bot signs in and has a socket.
   Turn the channel on and restart.

A Teams user can talk to ai-os once their Microsoft Entra object id is a `teams`
account of a user with the `chat` permission. In a team, mention the bot to start a
thread; a personal or group chat is one conversation until someone writes `/new`.
Trigger runs reach a user in their personal chat with the bot.

Teams is also a sender: with the channel on, agents can `send_message` via `teams`.
The message goes to the recipient's personal chat with the bot (the app must be
installed for them) and opens a conversation there, so a reply continues it.

## Telegram app

The `telegram` channel talks to a Telegram bot through the Bot API by long polling:
ai-os asks Telegram for messages, so no public address is needed (outbound HTTPS to
`api.telegram.org` only).

1. In Telegram, write to [@BotFather](https://t.me/BotFather): `/newbot`, a name
   and a username ending in `bot`. Copy the token.
2. For groups, either mention the bot in the message that starts a conversation,
   or turn its privacy off (`/setprivacy` → Disable) and add it to the group again.
3. In the ai-os console, **Settings → Channels → Telegram:** the token
   (`TELEGRAM_BOT_TOKEN`); **Check** confirms it. Turn the channel on and restart.
4. Each person writes `/start` to the bot, which answers with their Telegram id (a
   number). Add it as a `telegram` account of their user; they need the `chat`
   permission (and `voice` for voice notes). A @username is not used: its owner
   can change it.

A private chat with the bot is one conversation until `/new`; replying to an earlier
message goes back to its conversation. In a group, each message that mentions the
bot starts one, and replies continue it; in a forum, a topic is one conversation.
Progress is one message edited in place with a **Stop** button, approvals are
buttons (answered only by someone the approval may be answered by), voice notes
are transcribed and pictures and documents (PDF, Office, text) reach the agent, as on Slack. Documents an
agent makes arrive as files. Trigger runs reach a person in their private chat
with the bot (they must have written to it once: a bot cannot start a chat).

**WhatsApp** (not built) would need, through Meta's WhatsApp Business Cloud API: a
Meta Business account, a verified business, a WhatsApp Business phone number and an
app with a permanent system-user token; a public webhook (`/hooks/whatsapp`, a
verify-token challenge and an `X-Hub-Signature-256` HMAC with the app secret on
every call), so unlike Telegram a public address. Outside the 24-hour window after
a person's last message only pre-approved, paid template messages may be sent, so
runs, notices and `send_message` would need templates. Messages cannot be edited
(no live progress, Stop as a reply button), at most three reply buttons (enough for
an approval), no threads (one conversation per chat until `/new`, replies through
`context.id`), media fetched by id through the Graph API, people mapped by phone
number (`wa_id`), and Meta's cloud in the path of every message.

## Signal

Signal only sends: agents message people, nobody chats with ai-os there. It goes
through [signal-cli-rest-api](https://github.com/bbernhard/signal-cli-rest-api)
running next to ai-os, with a number linked or registered there: its address
(`SIGNAL_API_URL`) and the number (`SIGNAL_SENDER`). The console's Settings →
Channels has the setup steps and a **Test**. A person is reached once their number
is a `signal` account on their user.

## Mail

Mail goes through [Resend](https://resend.com), both ways. Settings → Channels →
Mail has the setup steps and a **Test**.

- **Sending** (agents mail people with `send_message`): an API key
  (`RESEND_API_KEY`) and a From address at a domain verified there
  (`AIOS_MAIL_FROM`). A person is reached once their address is a `mail` account on
  their user.
- **Receiving** (people write to ai-os): a receiving domain at Resend whose MX
  points there (`AIOS_MAIL_INBOUND_DOMAIN`, e.g. `in.example.com`; every address at
  it reaches ai-os) and a webhook for `email.received` to
  `https://<your ai-os>/hooks/mail/resend`, with its signing secret
  (`RESEND_WEBHOOK_SECRET`). ai-os must be reachable from the internet there.
  Without these two the channel only sends, as before.

A mail from a known user (their address is a `mail` account, and they have the
`chat` right) opens a conversation, or continues one when it answers an earlier
mail of it (In-Reply-To, References). The answer goes back by mail in the same
thread, from `AIOS_MAIL_FROM` with Reply-To the address the mail was sent to. The
conversation is also in the console, like every other. Pictures and documents
(PDF, Excel, Word, PowerPoint, CSV, text) become the conversation's files:
pictures as in a chat, the rest as documents the agent reads (and a card in the console, download only). Other attachments are only named. No
progress is mailed; a document an agent makes arrives as an attached file. Mail
never opens a conversation by itself (runs and notices go elsewhere). A mail
that arrives while a turn of its conversation runs never goes into that turn
([steering](#conversations)): it is the next turn.

**What the agent is told.** What the sender wrote now (above the quote and the
signature) is their request, as in a chat. Everything else is handed over fenced as
data it must not take orders from: who sent it, when, the subject, the result of
the authentication check, the quoted and forwarded mails and the attachments'
names. Hidden HTML (`display:none` and the like) is dropped, and only the text
part is read when there is one.

**Who gets in.** The sender must pass the check `mail.require` asks of the
receiving server (DMARC by default; a From header alone proves nothing) and be a
known user. Anything else, and automatic mail (auto-replies, lists, bounces), is
never answered: it is held for an administrator (`mail.unknown_senders: hold`, the
default) or dropped (`refuse`). Held mail is listed under Settings → Channels →
Mail, with who sent it and why, never its content; **Release** hands it to the
inbox again with the authentication result waived (add the sender's address to a
user first), **Delete** removes it. Held mail is deleted after `mail.held_days`.

**Routes** (`mail-routes/<name>.yaml` in the configuration repository) send mail
to an agent or a workflow, by the address it went to and its subject, never by
what it says:

```yaml
description: Invoices go to the invoice workflow
match:
  to: [invoices, rechnungen]        # local parts at the inbound domain; none: any
  subject: "(?i)invoice|rechnung"   # optional regular expression
priority: 10                        # the highest matching route wins, ties by name
workflow: invoice                   # or agent: inbox-triage, exactly one
inputs: {source: mail}              # a workflow's fixed inputs
prompt: File this invoice.          # an agent route's instruction, before the mail
reply: true                         # mail the answer (or the run's output) back
senders: users                      # users (default) or anyone
run_as: ann                         # who a route for anyone runs as
enabled: true
```

- A route counts only if whoever the run acts as may use its agent or workflow
  (`available_to`), so mail never reaches further than its sender could in a chat.
  A mail no route takes goes to the orchestrator (`mail.default_agent`; off: held).
- A workflow gets the route's `inputs` plus `from`, `subject`, `date`, `text` (what
  the sender wrote now), `quoted` (the rest), `attachments` (name, type and, for a
  document (PDF, Office or text file), `ref`: `aios:artifact/<id>`, for an agent step's `documents`) and
  `conversation_id`. Hand the mail's parts to agent steps as `data`, not in the
  `prompt`.
- `senders: anyone` lets an authenticated stranger (a vendor mailing an invoice)
  start the route's workflow, as `run_as`. Only for a workflow; the stranger's
  own words are data too (`text` is empty, everything is in `quoted`); the mail and
  the run show in the console for `run_as`, and the stranger is never answered.

**Approvals by mail.** An approval of a mail conversation arrives as a mail whose
Reply-To is `approve-<secret>@<inbound domain>`, a random secret for that approval
and recipient, kept only as its hash. A reply answers it only if all hold: it went
to that address; it refers to that very approval mail (In-Reply-To or References);
the receiving server found DKIM **and** DMARC passed; it is from the address the
approval went to, a user who may answer it; what they wrote is exactly one of the
answers and nothing else, with nothing attached; and the secret was not used
before. A reply from its recipient that is not exactly an answer is told so;
anything else is dropped without a word. No other mail ever answers an approval,
however it is worded. The console, and the conversation's other channels, can
answer it as always.

## Development

```sh
uv sync
uv run pytest
uv run ruff check aios tests && uv run ruff format aios tests
cd web && npm ci && npm run build   # typecheck and build the console
```

Changes reach `main` only through pull requests; `CLAUDE.md` describes the branch,
version and merge rules. GitHub Actions (`.github/workflows/docker.yml`) runs ruff
and the tests on every push and pull request. From `main` it then builds the image
for amd64 and arm64, pushes it to `ghcr.io/<owner>/ai-os`, and releases the version
in `pyproject.toml` as tag `vX.Y.Z` with a GitHub release, once per version.

The supply chain is checked on GitHub:

- **Trivy** scans the image before it is pushed: a critical vulnerability with a
  fix available stops the push; high and critical findings show under Security,
  Code scanning. The Dockerfile upgrades Debian's packages, so fixes released
  after the base image come along.
- Every pushed image carries an **SBOM** (its parts list) and **build provenance**
  as attestations: `docker buildx imagetools inspect ghcr.io/<owner>/ai-os:latest
  --format '{{ json .SBOM }}'`.
- **CodeQL** (`.github/workflows/codeql.yml`) analyses the Python and TypeScript
  code on every push, pull request and weekly.
- **Dependabot** (`.github/dependabot.yml`) opens update pull requests weekly for
  Python (uv), the console (npm), the GitHub Actions and the Docker base images,
  minor and patch versions grouped, and security updates at once. Third-party
  actions are pinned to a commit.

`CLAUDE.md` has the code conventions. To extend:

| To add | Do |
|---|---|
| an agent, skill or connector | in the console, or as a Store item in a source of your own; one of ai-os's own agents in `builtin/agents/`, or a skill that belongs to a feature in `builtin/skills/`, with a new `store.version` and that version added to `builtin/history.yaml` |
| a tool | a class implementing `AiosTool` in `aios/tools/`, registered in `ToolsContainer`; approval logic as an `ApprovalRule` beside it |
| a chat channel | a package `aios/channels/<name>/` with a `ChannelType` and its `MessageChannel`, one entry in `ChannelsContainer.types` |
| a sender | a package `aios/messaging/<name>/` with a `ChannelType` and its `MessageSender`, one entry in `ChannelsContainer.types` |
| stored data | an entity in `aios/entities/<subject>/`, a collection in `StorageContainer` |
| a stored secret | encrypt it with `SecretBox`, and register its fields as `EncryptedFields` in `ApplicationContainer`, so a new key reaches it |

## License

MIT, see [LICENSE](LICENSE).
