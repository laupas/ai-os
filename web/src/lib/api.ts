// The ai-os JSON API. Every change carries X-Aios, which a page on another site
// cannot add without CORS (and ai-os answers no CORS).

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
  ) {
    super(message);
  }
}

export async function api<T = unknown>(method: string, path: string, body?: unknown): Promise<T> {
  const headers: Record<string, string> = { "X-Aios": "1" };
  if (body !== undefined) headers["Content-Type"] = "application/json";
  const response = await fetch(path, {
    method,
    headers,
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  if (!response.ok) {
    throw new ApiError((await response.text()) || response.statusText, response.status);
  }
  return (await response.json()) as T;
}

export type Permission =
  | "chat"
  | "voice"
  | "approve"
  | "approve_own"
  | "approve_team"
  | "trusted_recipient"
  | "mcp"
  | "manage_agents"
  | "manage_skills"
  | "manage_connectors"
  | "manage_sync"
  | "manage_triggers"
  | "manage_workflows"
  | "manage_shared_memories"
  | "view_logs"
  | "view_usage"
  | "view_goals"
  | "manage_goals"
  | "manage_knowledge"
  | "manage_teams"
  | "manage_people"
  | "administer";

/** Rights whose holder controls ai-os: they hold only while activated (rights on
 * demand). The server's `Permission.powerful`. */
export const POWERFUL: Permission[] = ["administer", "manage_people", "manage_connectors", "manage_sync"];

/** Rights only an administrator gives: the powerful ones, and those that show other
 * people's questions. A group with one is never filled automatically (new users, a
 * sign-in provider's groups). The server's `Permission.guarded`. */
export const GUARDED: Permission[] = [...POWERFUL, "approve", "approve_team"];

export function isGuarded(permissions: Permission[]): boolean {
  return permissions.some((p) => GUARDED.includes(p));
}

export interface Me {
  name: string;
  email: string;
  permissions: Permission[];
  /** What their groups give, switched on or not: `permissions` plus the powerful
   * rights (and what they bring) still to switch on. */
  eligible: Permission[];
  /** Whether some approval is theirs to answer: `approve`, or the right that writes
   * what an agent asks to write (shared memories, users). */
  approves: boolean;
  chat: boolean;
  /** `2.0.0 (ee2ee59)`: the package version and the commit the image was built from. */
  version: string;
  /** The notice below the chat box (`ai_notice.chat_text`), null when switched off. */
  ai_notice: string | null;
  /** The console's language: `own_language`, else the installation's. */
  language: string;
  /** Their own choice; null follows the installation's (`default_language`). */
  own_language: string | null;
  default_language: string;
}

export interface ConversationSummary {
  id: string;
  title: string | null;
  channels: string[];
  participants: string[];
  /** The teams it is shared with: their members see it and may write in it. */
  team_ids: string[];
  status: string;
  /** The agent answering here instead of the orchestrator, if one was chosen. */
  agent: string | null;
  /** The trigger whose run started it, if one did. */
  trigger_id?: string | null;
  /** The goal it belongs to, if any (`/api/goals/<id>`). */
  goal_id?: string | null;
  updated_at: string;
  writable: boolean;
  preview: string;
  messages: number;
  last_at: string | null;
}

export type Role = "user" | "assistant" | "tool" | "activity" | "artifact";

/** A document or picture an agent made in the conversation; its message's text is the title. */
export interface ArtifactRef {
  id: string;
  title: string;
  format: "html" | "markdown" | "png" | "pdf" | "xlsx" | "docx" | "pptx" | "csv" | "txt";
}

export interface Message {
  id: string;
  role: Role;
  author?: string | null;
  author_user_id?: string | null;
  channel: string;
  text: string;
  created_at: string;
  artifact?: ArtifactRef | null;
  images?: ImageRef[];
}

/** An image sent with a message; read from its conversation's `/images/<id>`. */
export interface ImageRef {
  id: string;
  mime_type: string;
  width: number;
  height: number;
}

export interface Conversation extends Omit<ConversationSummary, "preview" | "messages" | "last_at"> {
  messages: Message[];
  /** Approvals still waiting for an answer in this conversation. */
  approvals: ({ id: string; question: string; options: string[]; preview: ApprovalPreview | null; voice_answerable: boolean } & ApprovalChoices)[];
}

/** An "allow from now on" an approval offers. The label is the chat channels' (English). */
export interface AllowOffer {
  scope: AllowScope;
  label: string;
}

export type AllowScope = "exact" | "pattern" | "tool";

/** What an approval card offers besides its answers. */
export interface ApprovalChoices {
  /** A configuration change: never part of "approve all". */
  configuration?: boolean;
  /** Empty when the question cannot be allowed from now on (ai-os always asks it). */
  allow?: AllowOffer[];
  /** The arguments of its call, which a pattern may keep the same. */
  arguments?: string[];
  /** Its call's tool, as people read it, and the agent making it (null: a direct call). */
  tool?: string | null;
  agent?: string | null;
}

/** Sent with a Yes: allow calls like it from now on. `days`: 0 is no end. */
export interface AllowRequest {
  scope: AllowScope;
  keys?: string[];
  days?: number;
  /** Whose calls it covers; the person asked for when left out. */
  reach?: AllowReach;
  team_id?: string;
}

export interface BatchOutcome {
  approved: number;
  /** Which it approved: only those are answered. */
  approved_ids: string[];
  left_for_review: number;
  skipped: number;
  text: string;
}

/** A standing rule ("allow from now on"), with whether it applies now. */
export interface AllowRule {
  id: string;
  scope: AllowScope;
  tool_name: string;
  agent: string | null;
  arguments: Record<string, unknown>;
  author_id: string;
  author_name: string;
  /** Whose calls it covers: one person's, a team's, or everyone's. */
  reach: AllowReach;
  owner_id: string | null;
  owner_name: string;
  team_id: string | null;
  team_name: string | null;
  created_at: string;
  expires_at: string | null;
  description: string;
  /** Why it does not apply now; null while it does. */
  inactive: string | null;
  removable: boolean;
}

export type AllowReach = "person" | "team" | "everyone";

/** Whose calls a rule from an approval may cover, as far as the viewer may answer. */
export interface ReachOption {
  reach: AllowReach;
  team_id?: string;
  /** The person's or the team's name; empty for everyone. */
  name: string;
}

/** Powerful rights switched on for a while (rights on demand). */
export interface RightActivation {
  id: string;
  permissions: Permission[];
  reason: string;
  starts_at: string;
  ends_at: string;
}

export interface ActivationState {
  /** The powerful rights the caller's groups give them, to switch on. */
  activatable: Permission[];
  activation: RightActivation | null;
}

/** What a folder's address is read with, for the sync editors. */
export interface SyncCheck {
  service: string | null;
  connectors: { name: string; signed_in: boolean | null }[];
  problem: string | null;
}

/** What an approval is about, laid out: the question, short facts and the content. */
export interface ApprovalPreview {
  title: string;
  fields: { label: string; value: string }[];
  sections: ApprovalPreviewSection[];
}

export interface ApprovalPreviewSection {
  /** `html` is shown offline in a sandbox; `image` is a `data:` URL; `file` names a
   * picture or document of the approval's conversation, fetched from the approval;
   * `diff` is a unified diff. */
  format: "text" | "markdown" | "html" | "json" | "yaml" | "code" | "image" | "file" | "diff";
  body: string;
  label: string;
}

export interface ConversationEvent {
  conversation_id: string;
  kind: "message" | "progress" | "delta" | "done" | "approval";
  text: string;
  restart: boolean;
  message: Message | null;
  approval_id: string | null;
  options: string[];
  preview: ApprovalPreview | null;
  /** A question an agent asked, which may be answered by speaking. */
  voice_answerable: boolean;
  configuration?: boolean;
  allow?: AllowOffer[];
  arguments?: string[];
  tool?: string | null;
  agent?: string | null;
}

export interface Approval extends ApprovalChoices {
  id: string;
  conversation_id: string;
  channel: string;
  question: string;
  options: string[];
  preview: ApprovalPreview | null;
  created_at: string;
  /** The person it is asked for; null: only an administrator answers it. */
  requester?: { id: string; name: string } | null;
  /** How the caller comes to answer it: their own, their team's, or anyone's. */
  reach?: "mine" | "team" | "all" | null;
  /** Whose calls the caller may let a rule from it cover. */
  reaches?: ReachOption[];
}

export interface Trigger {
  /** Its name, which is also its file (`triggers/<name>.yaml`); changed only by Rename. */
  name: string;
  /** Names it had before: its webhook still answers under them. */
  aliases?: string[];
  /** Empty when the trigger starts a workflow instead. */
  prompt: string;
  /** The workflow each firing starts instead of a prompt. */
  workflow?: string | null;
  /** The workflow's inputs. */
  inputs?: Record<string, unknown>;
  /** The storage whose folder each firing mirrors, instead of a prompt. */
  sync?: string | null;
  cron: string[];
  once_at: string | null;
  timezone: string;
  user_id: string;
  /** The agent each run goes to straight away; null asks the orchestrator. */
  agent: string | null;
  /** A team of the user's each run is shared with. */
  team_id?: string | null;
  /** Chat channels each run opens on besides the console; null: where its user chose. */
  channels?: string[] | null;
  /** Only reports when something needs attention: the prompt is a checklist. */
  quiet?: boolean;
  enabled: boolean;
  max_lateness_minutes: number;
  /** A POST to `/hooks/triggers/<id>` with its token also starts a run. */
  webhook: boolean;
  last_fired_at: string | null;
  next_run: string | null;
  /** Its latest run, if it ran. */
  last_run?: TriggerRun | null;
}

/** One run of a trigger (`/api/triggers/<name>/runs`). */
export interface TriggerRun {
  id: string;
  trigger_id: string;
  user_id: string;
  started_by: "schedule" | "webhook" | "console";
  started_at: string;
  finished_at: string | null;
  /** None while it runs, or when ai-os stopped before it ended. */
  outcome: "quiet" | "reported" | "failed" | "skipped" | null;
  conversation_id: string | null;
  workflow_run_id: string | null;
  /** What the agent said it checked, for a quiet run. */
  summary: string | null;
  error: string | null;
  tokens: { input: number; output: number; cache_read: number; cache_write: number };
  cost_usd: number;
}

export type GoalState = "open" | "working" | "waiting" | "done" | "dropped";

export const GOAL_STATES: GoalState[] = ["open", "working", "waiting", "done", "dropped"];

/** One line of a goal's log: what happened, who did it, and where. */
export interface GoalLogEntry {
  at: string;
  /** A user id, or `ai-os` for a follow-up or a notice. */
  author: string;
  /** The agent that did it in that user's turn. */
  agent: string | null;
  kind: "created" | "note" | "state" | "next_step" | "waiting" | "changed" | "attached" | "check" | "overdue";
  text: string;
  conversation_id: string | null;
  trigger_id: string | null;
  workflow_run_id: string | null;
  workflow: string | null;
  /** On a goal's page: the author's name. */
  author_name?: string;
}

/** A goal ai-os follows across conversations and days (`/api/goals`). */
export interface Goal {
  id: string;
  title: string;
  done_when: string;
  owner_user_id: string | null;
  owner_team_id: string | null;
  owner_name: string;
  created_by: string;
  created_by_name: string;
  due_on: string | null;
  state: GoalState;
  next_steps: string[];
  waiting_on: { on: string; expected_at: string } | null;
  agent: string | null;
  next_check_at: string | null;
  overdue_noticed_at: string | null;
  ended_at: string | null;
  created_at: string;
  updated_at: string;
  /** Whether the caller may change it: theirs, their team's, or manage_goals. */
  may_change: boolean;
  last_log: GoalLogEntry | null;
}

/** Whom a new goal can be for: `""` the caller, `team:<id>` or `user:<id>`. */
export interface GoalOwnerChoice {
  key: string;
  label: string;
  kind: "me" | "team" | "user";
}

export interface GoalDetail extends Goal {
  /** Newest first. */
  log: GoalLogEntry[];
  /** Its follow-up checks, newest first: trigger runs recorded as `goal:<id>`. */
  runs: TriggerRun[];
  conversations: { id: string; title: string | null; updated_at: string }[];
}

/** Someone a new conversation can be started with (`/api/chat/agents`). */
export interface ChatAgent {
  name: string;
  description: string;
}

export interface UserRef {
  id: string;
  name: string;
  /** The teams they are in, where a list says. */
  team_ids?: string[];
  /** The chat channels a conversation can be started with them on, where a list says. */
  channels?: string[];
}

export type MemoryKind = "preference" | "person" | "topic" | "note";

export interface Memory {
  id: string;
  kind: MemoryKind;
  subject: string | null;
  text: string;
  user_id: string | null;
  /** The team it is shared with, for a memory of no user; neither: shared with everyone. */
  team_id: string | null;
  created_at: string;
  updated_at: string | null;
  source: MemorySource | null;
  /** Whether the caller may change it: their own, or shared with manage_shared_memories. */
  editable?: boolean;
  /** Who last wrote it, if not its owner: only someone the caller shares a team with
   * (anyone for an administrator). */
  written_by?: string | null;
}

/** Where a memory was last written: a chat turn, or the console. */
export interface MemorySource {
  channel: string;
  conversation_id: string | null;
  user_id: string | null;
}

export interface MemoryOwner {
  id: string;
  name: string;
}

/** One turn holding a slot or waiting for one (`/api/load`). */
export interface AdmittedTurn {
  conversation_id: string;
  user_id: string;
  user_name: string;
  agent: string;
  /** 0 resuming, 1 chat, 2 workflow step, 3 trigger. */
  priority: number;
  since: string;
}

export interface Load {
  turns: { limit: number; max_queued: number; running: AdmittedTurn[]; lent: AdmittedTurn[]; waiting: AdmittedTurn[] };
  runners: { id: string; connected: boolean; active: number; max_parallel: number }[];
  /** Turns waiting for a runner, every fitting one being busy. */
  runner_waiting: number;
  resources: { memory_bytes: number | null; memory_limit_bytes: number | null; cli_processes: number | null; cpus: number | null };
}

export interface Health {
  version: string;
  started_at: string;
  uptime_seconds: number;
  channels: string[];
  senders: string[];
  mcp_servers: string[];
  triggers: boolean;
  /** Which credential signs ai-os in to Claude, and where it comes from; never its value. */
  claude: { auth: "subscription" | "api_key"; variable: string; source: "variable" | "environment" | null } | null;
  counts: Record<string, number>;
  last_problem: string | null;
}

export interface ChannelAccount {
  channel: string;
  address: string;
}

export interface User {
  id: string;
  name: string;
  aliases: string[];
  accounts: ChannelAccount[];
  /** The groups they are in: their only source of rights. */
  group_ids: string[];
  /** The teams they are in: what they share, never a right. */
  team_ids: string[];
  notes: string | null;
  /** Their language (console and messages); null: the installation's. */
  language?: string | null;
}

/** A team: people who share memories, conversations, agents and connectors. */
export interface TeamDoc {
  id: string;
  name: string;
  description: string;
}

/** A team as /api/teams lists it: all of them for an administrator, otherwise the caller's own. */
export interface TeamRow extends TeamDoc {
  /** `id` only for manage_teams; a member gets the names of the people in their teams. */
  members: { id?: string; name: string }[];
}

export interface GroupDoc {
  id: string;
  name: string;
  description: string;
  permissions: Permission[];
  /** Messages, voice notes and trigger runs a member may start a minute; null: the general limit. */
  messages_per_minute?: number | null;
  /** Connector tools members with the mcp right may call over MCP ("*": all). */
  mcp_tools?: Record<string, string[]>;
}

export type ClaudeAuth = "subscription" | "api_key";

/** How ai-os signs in to Claude. `auth` is what aios.yaml says, `running_auth` what
 * this process started with; the credentials say where each comes from, never the value. */
export interface ClaudeSettings {
  auth: ClaudeAuth;
  running_auth: ClaudeAuth;
  credentials: Record<ClaudeAuth, { variable: string; source: "variable" | "environment" | null }>;
}

/** What a one-line call to Claude with one credential showed. */
export interface SignInCheck {
  ok: boolean;
  error: string | null;
  model: string | null;
  seconds: number;
}

/** The aios.yaml sections the console's forms edit: each one's schema and what is set. */
export interface SettingsSections {
  sections: Record<string, { schema: Record<string, any>; value: unknown }>;
  /** The collections whose agent access can be changed, with their default. */
  collections?: Record<string, string>;
}

/** A channel as Settings shows it: what it can do, whether it is on (in aios.yaml)
 * and running (since the start), and its values; a secret one's never. */
/** A mail held for an administrator (Settings → Channels → Mail). */
export interface HeldMail {
  id: string;
  sender: string;
  recipient: string;
  subject: string;
  reason: "unknown_sender" | "not_authenticated" | "malformed" | "no_route";
  detail: string;
  received_at: string;
}

export interface ChannelSetting {
  name: string;
  title: string;
  description: string;
  capabilities: ("chat" | "send" | "webhook")[];
  enabled: boolean;
  running: boolean;
  checkable: boolean;
  fields: VariableFieldRow[];
  /** How to set it up on the provider's side. */
  setup: SetupStep[];
  /** What commonly goes wrong while setting it up, and the fix. */
  problems: SetupProblem[];
}

/** Somewhere agents post to with `send_webhook`. `url`, `headers` and `body` are
 * templates: `{{field}}` from the agent, `${VAR}` a Variable. */
export interface WebhookDestination {
  name: string;
  description: string;
  method: "POST" | "PUT" | "PATCH" | "GET";
  url: string;
  headers: Record<string, string>;
  /** JSON schema of what the agent gives. */
  fields: Record<string, any>;
  /** A mapping or list is sent as JSON, a string as written, null for none. */
  body: unknown;
  approval: "ask" | "allow" | "deny";
  enabled: boolean;
  /** Variables the templates name that are set nowhere. */
  missing: string[];
}

/** A chat in a frame on another site's page (`/embed/<name>`), with one agent. */
export interface EmbeddedChat {
  name: string;
  path: string;
  title: string;
  description: string;
  agent: string;
  /** Groups as `group:<id>` or `everyone`; null: administrators only. */
  available_to: string[] | null;
  /** `https://host` or `https://*.host` of the pages that may frame it. */
  allowed_origins: string[];
  greeting: string;
  session_hours: number;
  metadata: { static: Record<string, string>; fields: Record<string, any> };
  /** "anonymous": visitors chat without signing in, as `guest_user`. */
  access: "signed_in" | "anonymous";
  guest_user: string | null;
  appearance: EmbedAppearanceSettings;
  allow_images: boolean;
  /** Knowledge collections it answers from; empty: whatever its agent is granted. */
  knowledge: string[];
  allow_voice: boolean;
  enabled: boolean;
}

/** How an embedded chat looks: the frame, and the chat button of the script. */
export interface EmbedAppearanceSettings {
  mode: "system" | "light" | "dark";
  accent: string;
  show_header: boolean;
  placeholder: string;
  button_label: string;
  button_color: string;
  button_position: "right" | "left";
  panel_width: number;
  panel_height: number;
}

/** One setup step of a channel, with the provider's page for it and what to watch out for. */
export interface SetupStep {
  text: string;
  link: string | null;
  details: string[];
}

export interface SetupProblem {
  symptom: string;
  fix: string;
}

/** A value something needs (a channel's token, a code connector's key): a Variable,
 * else the environment, else its default. A secret one's value is never sent. */
export interface VariableFieldRow {
  variable: string;
  label: string;
  hint: string;
  secret: boolean;
  required: boolean;
  default?: string | null;
  placeholder: string;
  source: "variable" | "environment" | "default" | null;
  value: string | null;
}

export interface Settings {
  config: string;
  /** aios.yaml's model as JSON schema, for the reference beside the editor. */
  config_schema: Record<string, any>;
  users: User[];
  groups: GroupDoc[];
  teams: TeamDoc[];
  permissions: Permission[];
  permission_descriptions?: Record<string, string>;
  /** The rights each right brings with it (administer: every managing right;
   * approve: approve_own and approve_team). */
  permission_implied?: Record<string, string[]>;
  /** Rights that bring every `<name>_…` right, e.g. approve. */
  permission_families?: Record<string, string[]>;
  /** Rights held only while activated. */
  permission_powerful?: Permission[];
  /** Rights only an administrator gives. */
  permission_guarded?: Permission[];
  restart_needed?: boolean;
  in_repository?: boolean;
}

/** Whether a tool call needs a person's yes first: globally in `permissions`, or for one agent. */
export type ToolApproval = "ask" | "allow" | "deny";

/** How far an agent reaches into a collection (`data:<name>` in `permissions`); ask: writes after a yes. */
export type DataAccess = "none" | "read" | "ask" | "write";
export const DATA_ACCESS: DataAccess[] = ["none", "read", "ask", "write"];

export interface Agent {
  name: string;
  description: string;
  prompt: string;
  model: string | null;
  enabled: boolean;
  builtin_tools: string[];
  skills: string[];
  connectors: Record<string, string[] | null>;
  /** Over the global `permissions`: a tool (`mcp__<connector>__*` for all of a connector's) to
   * ask/allow/deny, `data:<collection>` to none/read/ask/write. */
  permissions?: Record<string, ToolApproval | DataAccess>;
  /** Who may use it: everyone, group:<id>, role:<id>, user:<id>; null for administrators only. */
  available_to?: string[] | null;
  /** Labels a runner must all have for it to run there; empty: in ai-os itself. */
  runs_on?: string[];
  /** What it may reach on the runner, at most what the runner allows. */
  host_access?: HostAccess;
  /** May propose skills (propose_skill); null: the default, off for a fixed agent and on for the others. */
  propose_skills?: boolean | null;
  /** Always there and always on: ai-os depends on it. */
  fixed: boolean;
}

export type HostAccess = "sandbox" | "files" | "shell" | "full";

export interface RunnerRow {
  name: string;
  labels: string[];
  owner_id: string | null;
  available_to: string[] | null;
  max_host_access: HostAccess;
  read_roots: string[];
  write_roots: string[];
  max_parallel: number;
  overflow: boolean;
  enabled: boolean;
  joined: boolean;
  join_pending: boolean;
  joined_at: string | null;
  online: boolean;
  active: number;
  platform: string | null;
  version: string | null;
  sandbox: boolean | null;
}

export interface RunnersData {
  runners: RunnerRow[];
  users: { id: string; name: string; email: string | null }[];
  groups: AudienceGroup[];
  access_levels: HostAccess[];
}

/** Where a knowledge collection's documents come from. */
export type KnowledgeSource =
  | { type: "storage"; storage: string; folder: string; include: string[]; link_base: string | null }
  | { type: "path"; path: string; include: string[]; link_base: string | null };

export interface KnowledgeStatus {
  state: "never" | "indexing" | "ready" | "failed";
  documents: number;
  chunks: number;
  processed: number;
  total: number;
  last_run_at: string | null;
  duration_seconds: number | null;
  changed: number;
  /** The embedding model it was indexed with; null: keyword search only. */
  model: string | null;
  error: string | null;
  errors: { document: string; error: string }[];
}

/** A knowledge collection (`knowledge/<name>.yaml`) with its index's state. */
export interface KnowledgeRow {
  name: string;
  description: string;
  enabled: boolean;
  available_to: string[] | null;
  agents: string[];
  sources: KnowledgeSource[];
  status: KnowledgeStatus;
  indexing: boolean;
  /** Embedded chats that answer from it. */
  embeds: string[];
}

export interface KnowledgeData {
  collections: KnowledgeRow[];
  agents: string[];
  groups: AudienceGroup[];
  /** The storages a collection can read, with who may read each. */
  storages: { id: string; available_to: string[] | null }[];
  extensions: string[];
  embedding: { model: string; available: boolean };
  /** False for whoever does not administer: no folders on the server, no knowledge settings. */
  folders?: boolean;
}

/** How far an agent reaches into a storage. */
export type StorageAccessLevel = "read" | "ask" | "write";

/** A storage (`storages/<name>.yaml`): a folder of files people and agents keep. The
 * settings come only to administrators. */
export interface StorageRow {
  name: string;
  description: string;
  can_write: boolean;
  /** Bytes its files take, versions not counted. */
  usage: number;
  max_mb: number | null;
  /** Knowledge collections that read it. */
  knowledge: string[];
  available_to?: string[] | null;
  writers?: string[] | null;
  agents?: Record<string, StorageAccessLevel | "none">;
  /** The folder it mirrors (SharePoint, Google Drive), with how its last sync went. */
  sync: StorageSync | null;
}

export interface StorageSync {
  connector: string;
  url: string;
  include: string[];
  /** SharePoint or Google Drive. */
  service: string | null;
  running: boolean;
  last_run_at: string | null;
  last_user: string | null;
  summary: string | null;
  files: number;
  /** Files left out or that failed, each with why. */
  problems: string[];
  error: string | null;
  /** The triggers that run it. */
  triggers: string[];
}

export interface StoragesData {
  storages: StorageRow[];
  max_file_mb: number;
  administrator: boolean;
  agents?: string[];
  groups?: AudienceGroup[];
  /** Connectors whose sign-in can read a SharePoint or Google Drive folder. */
  sync_connectors?: string[];
}

export interface StorageEntry {
  path: string;
  name: string;
  folder: boolean;
  size: number;
  updated_at: string;
  updated_by: string | null;
  agent: string | null;
  ai_generated: boolean;
  synced_from: string | null;
  /** Where its master is (SharePoint, Google Drive), for a synced file. */
  source_url: string | null;
}

export interface StorageVersion {
  id: string;
  size: number;
  saved_at: string;
}

export interface KnowledgeHit {
  document: string;
  name: string;
  link: string | null;
  page: number | null;
  section: string | null;
  text: string;
  by_keyword: boolean;
  by_meaning: boolean;
}

export interface RunnerInvitation {
  runner: RunnerRow;
  token: string;
  /** Joins and starts it now and at every login. */
  command: string;
  /** Joins and runs it in the terminal it was started in. */
  terminal_command: string;
  /** Run on the computer to remove the runner client again. */
  uninstall_command: string;
}

export interface Skill {
  name: string;
  description: string;
  /** SKILL.md without its front matter. */
  content: string;
  /** The agents granted it (granting happens on the agent). */
  agents: string[];
}

/** A group as a list of who something is available to shows it. */
export interface AudienceGroup {
  id: string;
  name: string;
  description?: string;
}

export interface DataReachRow {
  collection: string;
  /** What the global `permissions` give every agent. */
  global: DataAccess;
  /** Whether `data:<collection>` may set it; otherwise it is fixed. */
  configurable: boolean;
  /** Only the current user's documents and the shared ones. */
  owned: boolean;
  /** When a write asks even with write: none, shared (a shared document), always. */
  approval: "none" | "shared" | "always";
  approver: string;
}

export interface AgentsData {
  agents: Agent[];
  skills: Skill[];
  connectors: {
    name: string;
    enabled: boolean;
    tools: string[] | null;
    /** A code connector's settings as they apply, and which are locked against agents. */
    settings?: Record<string, unknown>;
    locked?: string[];
    /** The tools a code connector's manifest asks for, unless a setting says otherwise. */
    asked?: string[];
    /** What each tool says it does, from the connector's last tool lookup. */
    descriptions?: Record<string, string>;
  }[];
  builtin_tools: string[];
  /** The built-in tools only an administrator grants (aios.yaml `agent.manager_builtin_tools` names the others). */
  admin_only_tools?: string[];
  /** Tools only an agent on a runner may get (Bash). */
  host_tools?: string[];
  /** The collections an agent's permissions may set, what every agent gets, and who approves a write. */
  data_reach?: DataReachRow[];
  /** The tools in `permissions` in aios.yaml: what an agent's "default" means. */
  approval_tools?: Record<string, ToolApproval>;
  /** The groups the caller may make an agent available to. */
  groups: AudienceGroup[];
  orchestrator: string;
}

export interface GitBranchRow {
  name: string;
  commit: string;
  author: string;
  date: string;
  subject: string;
  current: boolean;
  /** Commits this branch has that the running one lacks, and the other way round. */
  ahead: number;
  behind: number;
}

export interface RemoteResult {
  action: string;
  ok: boolean;
  message: string;
  at: string;
}

export interface GitRemoteInfo {
  url: string;
  auth: "ssh" | "token" | "none";
  public_key: string | null;
  has_token: boolean;
  auto_push: boolean;
  updated_by: string | null;
  last: RemoteResult | null;
  /** Per local branch, as of the last fetch; null when the remote has no such branch. */
  branches: Record<string, { ahead: number; behind: number } | null>;
  /** Per branch with something open, as of the last fetch: commits not pushed yet, and those not pulled yet (newest 20 each). */
  commits: Record<string, { to_push: GitCommit[]; to_pull: GitCommit[] }>;
}

export interface GitCommit {
  commit: string;
  author: string;
  date: string;
  subject: string;
  /** [status letter, path] */
  files: [string, string][];
}

export interface GitOverview {
  current: string;
  protected: string;
  clean: boolean;
  /** Edits in the working tree no commit holds; status "?" is a file git does not track. */
  uncommitted: { status: string; path: string }[];
  branches: GitBranchRow[];
}

/** The running branch's files that differ from its last commit (the console's banner). */
export interface GitUncommitted {
  branch: string | null;
  edits: { status: string; path: string }[];
}

export interface Variable {
  name: string;
  secret: boolean;
  file: boolean;
  description: string;
  /** Null for a secret: its value never leaves ai-os. */
  value: string | null;
  updated_at: string | null;
  updated_by: string | null;
  used_by: string[];
}

export interface ProbeResult {
  status: string;
  error: string | null;
  server: string | null;
  tools: string[];
  seconds: number;
}

/** A code connector, as the console sees it: its settings, those locked against
 * agents, and the variables it declares. */
export interface CodeConnectorPart {
  name: string;
  found: boolean;
  description: string;
  schema: Record<string, any>;
  settings: Record<string, unknown>;
  locked: string[];
  /** Its server answers `check`: the Test button. */
  checkable: boolean;
  effective: Record<string, unknown>;
  variables: VariableFieldRow[];
}

/** A code connector that can be added, and the agents it brings. */
export interface CodeConnectorOffer {
  name: string;
  description: string;
}

export interface Connector {
  id: string;
  /** Set for a code connector. */
  code?: CodeConnectorPart | null;
  description: string;
  config: Record<string, unknown> | null;
  enabled: boolean;
  builtin: boolean;
  status: string | null;
  /** Why it failed, when the last start or turn said so. */
  error?: string | null;
  tools: string[];
  seen_at: string | null;
  used_by: string[];
  /** Null for a connector that cannot be signed in to (a command, or no https). */
  /** Referred to as ${NAME} but set nowhere. */
  missing_variables?: string[];
  /** Never a token. `mine` only for a per-user connector, `shared` where it is used
   * (always for an administrator), `users` for administrators only. */
  sign_in?: {
    mode: SignInMode;
    shared_fallback: boolean;
    mine: SignInState | null;
    shared: SignInState | null;
    users: number | null;
  } | null;
  /** Sends its own Authorization header (a token): the variables it is made of,
   * and those still unset. Such a connector has no sign_in. Administrators only. */
  token?: { variables: string[]; missing: string[] } | null;
  /** The connector's own setting; administrators only. */
  sign_in_mode?: SignInMode;
  shared_fallback?: boolean;
  /** Whose conversations it is in: everyone, group:<id>, role:<id>, user:<id>; null for administrators only. */
  available_to?: string[] | null;
}

export type SignInMode = "shared" | "per_user";

export interface SignInState {
  signed_in: boolean;
  /** Was signed in, but renewing failed until it ran out: turns go without it. */
  expired?: boolean;
  by: string | null;
  at: string | null;
  expires_at: string | null;
  renewable: boolean;
  account: { name: string; details: Record<string, string> } | null;
}

export interface AuditEntry {
  at: string;
  actor: string;
  actor_email: string;
  area: string;
  item: string;
  action: "created" | "changed" | "deleted" | "performed";
  fields: string[];
  detail: string | null;
  commit: string | null;
}

/** The console's own login, if it has one (`web.auth.mode` pick, password, code or sso); null behind a proxy. */
/** One way of signing in that the login page offers. */
export interface LoginOption {
  mode: "pick" | "password" | "code" | "sso" | "passkey";
  /** pick: whom the login page offers. */
  users?: UserRef[];
  /** sso: a button for each. */
  providers?: { id: string; kind: "microsoft" | "google" | "oidc"; label: string }[];
  /** password: what follows the password. */
  second_factor?: "totp_or_chat" | "totp" | "none";
}

/** The console's own login: the first way offered (`mode`, null behind a proxy) and every way, in order. */
export interface LoginInfo {
  mode: LoginOption["mode"] | null;
  logins?: LoginOption[];
}

/** Who has a console password and who an authenticator app; the lists only for those who manage users. */
export interface PasswordState {
  mine: boolean;
  users: string[] | null;
  totp_users: string[] | null;
  passkey_users: string[] | null;
}

/** One of one's own passkeys, as the console sees it: never a key. */
export interface Passkey {
  id: string;
  name: string;
  created_at: string;
  last_used_at: string | null;
  backed_up: boolean;
}

/** One's own authenticator app. */
export interface TotpState {
  enabled: boolean;
  recovery_left: number;
}

/** An authenticator app to set up: scanned as `qr`, or typed in as `secret`. */
export interface TotpSetup {
  secret: string;
  uri: string;
  qr: string;
}

export type StoreKind = "agent" | "skill" | "connector" | "trigger" | "workflow";

/** A git repository the Store offers items from (`store.sources` in aios.yaml). */
export interface StoreSource {
  url: string;
  branch: string | null;
  /** From the source's store.yaml, once fetched. */
  name: string | null;
  description: string | null;
  /** Why the last fetch failed, if it did. */
  error: string | null;
  fetched_at: string | null;
  /** ai-os's own agents, shipped with this version: never fetched, never removed. */
  builtin?: boolean;
}

export interface StoreRequirement {
  kind: StoreKind;
  id: string;
  installed: boolean;
  /** The same source has it, so it is installed along with the item. */
  in_source: boolean;
}

export interface StoreItem {
  /** The source's url. */
  source: string;
  kind: StoreKind;
  id: string;
  title: string;
  description: string;
  category: string | null;
  /** Markdown: how to set it up, shown before installing. */
  notes: string;
  /** Always false for a trigger: each install adds one. */
  installed: boolean;
  /** A code connector: its server runs on this machine. */
  code: boolean;
  /** It, or what it brings, starts a program on this machine: a code connector or a command. */
  runs_program: boolean;
  requires: StoreRequirement[];
  /** The item's and those of the requirements installed with it. */
  variables: VariableFieldRow[];
  version: string | null;
  author: string | null;
  license: string | null;
  /** A URL. */
  homepage: string | null;
  tags: string[];
  /** Null when not installed, or installed before versions were tracked. */
  installed_version: string | null;
  /** The source URL it was installed from. */
  installed_from: string | null;
  /** Installed, and the source has a higher version. */
  update_available: boolean;
  /** `kind:id` of what refers to it; only for installed items. */
  used_by: string[];
  /** Installed and not a fixed core agent; never a trigger. */
  removable: boolean;
  /** A connector: the names it is installed under besides its own. */
  copies: string[];
  /** The variables the item itself declares; a copy reads them under names of its own. */
  own_variables: string[];
}

/** By `kind:id`: an item installed from the Store, and still there; or, `linked`
 * false, one made here whose kind and id a source offers too. */
export type InstalledVersions = Record<
  string,
  {
    version: string | null;
    source: string;
    installed_at: string | null;
    installed_by: string | null;
    /** False: made here, or installed before installs were recorded. */
    linked?: boolean;
    /** Not linked: the version its source offers. */
    offered?: string | null;
    /** A connector installed under another name: the id the source offers it as. */
    copy_of?: string | null;
    /** The source's own name, when it was fetched. */
    source_name?: string | null;
    /** Its source's version is a code connector. */
    code?: boolean;
    /** Its source's version starts a program here: a code connector or a command. */
    runs_program?: boolean;
    /** An update keeps what was changed here (an agent or skill whose installed
     * version is known); otherwise it replaces it. */
    merges?: boolean;
    /** A newer version the source offered when last fetched. */
    latest: string | null;
  }
>;

export interface StoreState {
  sources: StoreSource[];
  items: StoreItem[];
}

export interface StoreInstallRequest {
  source: string;
  kind: StoreKind;
  id: string;
  /** An empty value leaves that variable as it is. */
  variables: Record<string, string>;
  replace: boolean;
  trust_code: boolean;
  /** A connector only: installed under this name, with variables of its own. */
  name?: string;
}

/** `kind:id` of what was installed, kept as it was, or needed and found nowhere. */
export interface StoreInstallResult {
  installed: string[];
  kept: string[];
  missing: string[];
  moved_secrets: string[];
  version: string | null;
}

/** `removed`: `kind:id`, and for a code connector its files under code/. */
export interface StoreUninstallResult {
  removed: string[];
  still_used_by: string[];
}

/** `store_updates` in aios.yaml. Unset keys take the defaults. */
export interface StoreUpdatesSettings {
  enabled?: boolean;
  cron?: string[];
  mode?: "notify" | "update";
  include_code?: boolean;
}

/** One run of the scheduled Store check, item (`agent:cal`) to version or reason. */
export interface StoreUpdateOutcome {
  checked_at: string;
  available: Record<string, string>;
  updated: Record<string, string>;
  skipped: Record<string, string>;
  failed: Record<string, string>;
  source_errors: Record<string, string>;
}

/** `aios_updates` in aios.yaml. Unset keys take the defaults. */
export interface AiosUpdatesSettings {
  enabled?: boolean;
  cron?: string[];
  repo?: string;
  hint?: string;
}

/** One run of the ai-os update check. */
export interface AiosUpdateOutcome {
  checked_at: string;
  current: string;
  latest: string | null;
  newer: boolean;
  notes: string | null;
  url: string | null;
  error: string | null;
}

export interface AiosUpdatesStatus {
  enabled: boolean;
  repo: string;
  hint: string;
  current: string;
  last_run_at: string | null;
  next_run_at: string | null;
  last: AiosUpdateOutcome | null;
}

export type CleanupKind = "conversations" | "messages" | "workflow_runs" | "trigger_runs" | "goals" | "approvals" | "transcripts" | "usage" | "audit";

/** `cleanup` in aios.yaml: days to keep each kind; none means for ever. */
export type CleanupSettings = { enabled?: boolean; cron?: string[] } & Partial<Record<CleanupKind, number | null>>;

/** One run of the data cleanup: how many of each kind went (null: cleaned, not counted). */
export interface CleanupOutcome {
  ran_at: string;
  removed: Partial<Record<CleanupKind, number | null>>;
  errors: Partial<Record<CleanupKind, string>>;
}

export interface CleanupStatus {
  enabled: boolean;
  days: Record<CleanupKind, number | null>;
  last_run_at: string | null;
  next_run_at: string | null;
  last: CleanupOutcome | null;
}

export interface StoreUpdatesStatus {
  enabled: boolean;
  mode: "notify" | "update";
  include_code: boolean;
  last_run_at: string | null;
  next_run_at: string | null;
  last: StoreUpdateOutcome | null;
}

export interface TokenCounts {
  input: number;
  output: number;
  cache_read: number;
  cache_write: number;
}

export interface UsageTotals {
  tokens: TokenCounts;
  cost_usd: number;
  turns: number;
  errors: number;
  duration_ms: number;
}

export interface UserUsage {
  user_id: string;
  name: string;
  totals: UsageTotals;
  /** The part of `totals` that triggers started. */
  triggered: UsageTotals;
  channels: Record<string, number>;
  agents: Record<string, number>;
  connectors: Record<string, number>;
  models: Record<string, number>;
  conversations_new: number;
  conversations_active: number;
  conversations_total: number;
  triggers: number;
  triggers_enabled: number;
  memories: number;
  last_active: string | null;
}

export interface UsageReport {
  start: string;
  end: string;
  /** True for an administrator: every user is in it. */
  everyone: boolean;
  totals: UsageTotals;
  users: UserUsage[];
  days: {
    day: string;
    cost_usd: Record<string, number>;
    tokens: Record<string, number>;
    turns: Record<string, number>;
    /** Turns that waited a second or more for a free slot, and how long. */
    queued_turns: number;
    queued_seconds_total: number;
    queued_seconds_max: number;
  }[];
  triggers: { trigger_id: string; name: string; user_id: string; totals: UsageTotals }[];
  /** The agent steps of workflow runs, per workflow and user. */
  workflows?: { workflow: string; user_id: string; totals: UsageTotals }[];
  agents: Record<string, number>;
  connectors: Record<string, number>;
  models: Record<string, number>;
  channels: Record<string, number>;
  /** What paid services cost, estimated by ai-os (`images`); included in the costs. */
  services?: Record<string, number>;
  /** Some costs are Claude's estimates at API prices: ai-os signs in with a subscription. */
  estimated?: boolean;
}

export type BudgetScope = "user" | "group" | "agent" | "trigger";
export type BudgetPeriod = "day" | "month";

/** One budget for one period as it stands (`BudgetStatus` in Python). */
export interface BudgetStatus {
  scope: BudgetScope;
  target: string;
  /** For a group's budget per member: whose share this is. */
  user_id: string | null;
  /** The user's or group's name; an agent's or trigger's is its id. */
  target_name: string;
  /** The member's name, empty unless the budget is per member. */
  user_name: string;
  period: BudgetPeriod;
  period_start: string;
  limit_usd: number;
  extension_usd: number;
  allowance_usd: number;
  spent_usd: number;
  /** Held by turns that are running now. */
  reserved_usd: number;
  fraction: number;
  label: string;
}

/** More of one budget for one period, granted in the console (audited). */
export interface BudgetExtension {
  id: string;
  scope: BudgetScope;
  target: string;
  user_id: string | null;
  target_name: string;
  user_name: string;
  period: BudgetPeriod;
  period_start: string;
  amount_usd: number;
  reason: string;
  granted_by: string;
  granted_by_name: string;
  at: string;
}

/** GET /api/budgets. */
export interface BudgetsData {
  /** Costs are estimates at API prices: ai-os signs in to Claude with a subscription. */
  estimated: boolean;
  warn_at: number;
  /** True for an administrator: every budget, and the extensions. */
  everyone: boolean;
  budgets: BudgetStatus[];
  extensions?: BudgetExtension[];
}

/** One limit in `budgets` in aios.yaml. */
export interface BudgetLimit {
  day?: number | null;
  month?: number | null;
  per_member?: boolean;
}

/** `budgets` in aios.yaml. */
export interface BudgetsSettings {
  warn_at?: number;
  reserve_usd?: number;
  users?: Record<string, BudgetLimit>;
  groups?: Record<string, BudgetLimit>;
  agents?: Record<string, BudgetLimit>;
  triggers?: Record<string, BudgetLimit>;
  image_prices?: Record<string, Record<string, number>>;
}

/** A workflow step: exactly one of `agent`, `webhook`, `send_message`, `approve`,
 * `if`, `foreach`, `workflow` says what it does (see `WorkflowStep` in Python). */
export interface WorkflowStep {
  id: string;
  title?: string;
  agent?: string;
  prompt?: string;
  data?: string;
  output_schema?: Record<string, unknown>;
  webhook?: string;
  fields?: Record<string, unknown>;
  /** `via` empty or null: the way each recipient chose. */
  send_message?: { to: string; via?: string | null; text: string; subject?: string };
  approve?: string;
  options?: string[];
  if?: string;
  then?: WorkflowStep[];
  else?: WorkflowStep[];
  foreach?: string;
  item?: string;
  do?: WorkflowStep[];
  workflow?: string;
  inputs?: Record<string, unknown>;
  retry?: number;
  timeout_seconds?: number;
  on_error?: "fail" | "continue";
}

export type StepKind = "agent" | "webhook" | "send_message" | "approve" | "if" | "foreach" | "workflow";

export interface WorkflowDoc {
  id: string;
  description: string;
  /** No list: administrators only. */
  available_to: string[];
  inputs: Record<string, any>;
  steps: WorkflowStep[];
  output: string | null;
  approval: "ask" | "allow" | "deny";
  enabled: boolean;
  /** Steps on the canvas not connected to the flow: chains, never run. */
  unconnected?: WorkflowStep[][];
  /** Where the canvas shows each step, placed by hand: [x, y] by step id. */
  layout?: Record<string, number[]>;
}

export type RunStatus = "running" | "waiting" | "done" | "failed" | "cancelled" | "skipped";
export type StepStatus = "running" | "waiting" | "done" | "failed";

export interface WorkflowRunSummary {
  id: string;
  workflow: string;
  status: RunStatus;
  user_id: string;
  user: string;
  started_by: string;
  created_at: string;
  finished_at: string | null;
  error: string | null;
  steps: number;
}

export interface WorkflowRow {
  id: string;
  description: string;
  enabled: boolean;
  available_to: string[];
  inputs: Record<string, any>;
  steps: number;
  may_run: boolean;
  last_run: WorkflowRunSummary | null;
}

export interface WorkflowChoices {
  agents: { id: string; description: string }[];
  webhooks: { id: string; description: string; fields: Record<string, any> }[];
  workflows: string[];
  /** Channels a message can be sent on. */
  channels: string[];
  groups: AudienceGroup[];
}

export interface WorkflowsData {
  workflows: WorkflowRow[];
  may_edit: boolean;
  choices?: WorkflowChoices;
}

export interface StepResultDoc {
  key: string;
  step_id: string;
  kind: StepKind;
  status: StepStatus;
  started_at: string;
  finished_at: string | null;
  input: unknown;
  output: unknown;
  error: string | null;
  attempts: number;
  conversation_id: string | null;
  run_id: string | null;
  cost_usd: number;
}

export interface WorkflowRunDoc {
  id: string;
  workflow: string;
  definition: WorkflowDoc;
  user_id: string;
  user: string;
  inputs: Record<string, unknown>;
  status: RunStatus;
  started_by: string;
  trigger_id: string | null;
  parent_run_id: string | null;
  depth: number;
  steps: Record<string, StepResultDoc>;
  output: unknown;
  error: string | null;
  conversation_id: string | null;
  cost_usd: number;
  created_at: string;
  updated_at: string;
  finished_at: string | null;
  /** Whether it is going in this process right now. */
  active: boolean;
  /** Whether it runs as the signed-in user, who alone starts it again. */
  mine: boolean;
}

export interface WorkflowIssue {
  /** The step it is about; null: the workflow as a whole. */
  step: string | null;
  message: string;
}

export interface WorkflowCheck {
  workflow?: WorkflowDoc;
  yaml?: string;
  issues: WorkflowIssue[];
  problems: string[];
}

/** What a step answered once, in a test or a run. */
export interface StepSample {
  output: unknown;
  at: string;
  source: "test" | "run";
}

/** Example data for editing a workflow. */
export interface WorkflowSamples {
  inputs: Record<string, unknown>;
  steps: Record<string, StepSample>;
}

export type ConsolidationStatusValue = "applied" | "pending" | "accepted" | "rejected" | "expired" | "undone" | "outdated" | "dropped";
export type ConsolidationOutcome = "changed" | "nothing" | "skipped" | "failed";

/** `memory_consolidation` in aios.yaml. */
export interface MemoryConsolidationSettings {
  enabled?: boolean;
  cron?: string[];
  max_input_chars?: number;
  max_message_chars?: number;
  first_pass_days?: number;
  keep_days?: number;
}

/** One change a consolidation pass proposed, and what became of it. */
export interface ConsolidationChange {
  id: string;
  action: "add" | "merge" | "remove";
  scope: "own" | "team" | "everyone";
  team_id: string | null;
  kind: MemoryKind | null;
  subject: string | null;
  text: string | null;
  memory_ids: string[];
  reason: string | null;
  status: ConsolidationStatusValue;
  created_id: string | null;
  decided_by: string | null;
  decided_at: string | null;
  may_decide: boolean;
  may_undo: boolean;
  /** The memories it touches, in `memory_ids` order: as they are now while it waits,
   * as they were just before once it was applied. */
  touched: TouchedMemory[];
}

/** A memory a change touches; `visible` false means the caller may not read it. */
export interface TouchedMemory {
  id: string;
  found: boolean;
  visible: boolean;
  kind?: MemoryKind;
  subject?: string | null;
  text?: string;
  user_id?: string | null;
  team_id?: string | null;
}

/** One user's pass. */
export interface ConsolidationPass {
  id: string;
  user_id: string;
  started_at: string;
  finished_at: string | null;
  outcome: ConsolidationOutcome | null;
  conversations: number;
  messages: number;
  input_chars: number;
  truncated: boolean;
  error: string | null;
  tokens: TokenCounts;
  cost_usd: number;
  changes: ConsolidationChange[];
}

/** A change waiting for the caller's decision, with whose pass it came from. */
export interface ConsolidationReviewItem {
  pass_id: string;
  user_id: string;
  user_name: string;
  started_at: string;
  change: ConsolidationChange;
}

export interface MemoryConsolidationStatus {
  enabled: boolean;
  running: boolean;
  last_run_at: string | null;
  next_run_at: string | null;
  users: {
    user_id: string;
    name: string;
    auto_apply: boolean;
    last: Omit<ConsolidationPass, "changes"> | null;
    changes: Partial<Record<ConsolidationStatusValue, number>>;
  }[];
}

/** What the console shows of a document an artifact card holds (`/api/artifacts/{id}/preview`). */
export interface DocumentPreview {
  kind: "sheets" | "text" | "markdown" | "none";
  sheets: { name: string; rows: string[][]; more_rows: boolean; more_columns: boolean }[];
  text: string;
}
