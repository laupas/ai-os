import { useQuery, useQueryClient } from "@tanstack/react-query";
import { KeyRound, Pencil, Plus, Trash2, User as UserIcon, Users, X } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";
import { McpToolPicker, type McpTools } from "@/components/mcp-tool-picker";
import { ListView } from "@/components/list-view";
import { SessionsList } from "@/components/sessions-list";
import { TokenForUser } from "@/components/token-for-user";
import { TokensList } from "@/components/tokens-list";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { CheckRow } from "@/components/ui/checkbox";
import { Hint, Input, Label, NativeSelect, Textarea } from "@/components/ui/input";
import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle } from "@/components/ui/sheet";
import { api, GUARDED, POWERFUL, type ChannelAccount, type GroupDoc, type PasswordState, type Permission, type Settings, type TeamDoc, type User } from "@/lib/api";
import { useT } from "@/i18n/i18n";
import { LANGUAGES } from "@/i18n/languages";
import { commonMessages } from "@/i18n/messages/common";
import { settingsPeopleMessages } from "@/i18n/messages/settings-people";
import { useConfirm } from "@/lib/confirm";
import { can, useMe } from "@/lib/use-me";

const CHANNELS = ["slack", "teams", "telegram", "web", "signal", "mail"];
const ADDRESS_HINT: Record<string, "hintSlack" | "hintTeams" | "hintTelegram" | "hintWeb" | "hintSignal" | "hintMail"> = {
  slack: "hintSlack",
  teams: "hintTeams",
  telegram: "hintTelegram",
  web: "hintWeb",
  signal: "hintSignal",
  mail: "hintMail",
};

// The settings API takes each document as JSON text.
const send = (method: string, path: string, data: unknown) => api(method, path, { text: JSON.stringify(data) });

function useRefresh() {
  const queryClient = useQueryClient();
  return () => void queryClient.invalidateQueries({ queryKey: ["settings"] });
}


/** The rights in the order a group editor reads them; one unknown here lands under administration. */
const RIGHT_SECTIONS: [ "rightsUse" | "rightsMessages" | "rightsBuild" | "rightsRun" | "rightsAdmin" | "rightsProperties", Permission[]][] = [
  ["rightsUse", ["chat", "voice", "mcp"]],
  ["rightsMessages", ["approve", "approve_own", "approve_team"]],
  ["rightsBuild", ["manage_agents", "manage_skills", "manage_workflows", "manage_triggers", "manage_shared_memories", "manage_knowledge"]],
  ["rightsRun", ["manage_connectors", "manage_sync", "view_logs", "view_usage", "view_goals", "manage_goals"]],
  ["rightsAdmin", ["manage_teams", "manage_people", "administer"]],
  // How ai-os treats someone, not something they do.
  ["rightsProperties", ["trusted_recipient"]],
];
const SECTIONED = new Set<Permission>(RIGHT_SECTIONS.flatMap(([, rights]) => rights));

export function UsersPanel({ data }: { data: Settings }) {
  const t = useT(settingsPeopleMessages);
  const c = useT(commonMessages);
  const [editing, setEditing] = useState<User | "new" | null>(null);
  const groupName = (id: string) => data.groups.find((g) => g.id === id)?.name ?? id;
  const teamName = (id: string) => data.teams.find((t) => t.id === id)?.name ?? id;
  const chats = (u: User) => u.group_ids.some((g) => data.groups.find((x) => x.id === g)?.permissions.includes("chat"));
  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-start gap-3">
        <p className="min-w-0 flex-1 text-sm text-muted-foreground">
          {t("usersIntro")}
        </p>
        <Button onClick={() => setEditing("new")}>
          <Plus /> {t("newUser")}
        </Button>
      </div>
      <ListView
        items={data.users}
        noun={t("people")}
        keyOf={(u) => u.id}
        text={(u) => `${u.name} ${u.aliases.join(" ")} ${u.accounts.map((a) => a.address).join(" ")}`}
        facets={[
          { label: t("facetGroups"), id: "groups", value: (u) => (u.group_ids.length ? u.group_ids.map(groupName) : t("noGroup")) },
          { label: t("facetTeams"), id: "teams", value: (u) => ((u.team_ids ?? []).length ? u.team_ids.map(teamName) : t("noTeam")) },
          { label: t("facetChannels"), id: "channels", value: (u) => u.accounts.map((a) => a.channel) },
        ]}
        empty={t("noUsers")}
      >
        {(u) => (
        <Card className="p-4">
          <div className="flex items-start gap-3">
            <span className="flex size-9 shrink-0 items-center justify-center rounded-lg bg-muted">
              <UserIcon className="size-4" />
            </span>
            <div className="min-w-0 flex-1">
              <div className="flex flex-wrap items-center gap-2">
                <span className="font-medium">{u.name}</span>
                {u.group_ids.map((g) => (
                  <Badge key={g} variant="outline">
                    {groupName(g)}
                  </Badge>
                ))}
                {(u.team_ids ?? []).map((team) => (
                  <Badge key={`team:${team}`} variant="secondary">
                    <Users className="size-3" /> {teamName(team)}
                  </Badge>
                ))}
                {chats(u) ? null : <span className="text-xs text-muted-foreground">{t("cannotUse")}</span>}
              </div>
              {u.aliases.length ? <p className="text-xs text-muted-foreground">{t("alsoKnown", { names: u.aliases.join(", ") })}</p> : null}
              <div className="mt-1 flex flex-wrap gap-1.5">
                {u.accounts.map((a, i) => (
                  <code key={i} className="rounded bg-muted px-1.5 py-0.5 text-xs">
                    {a.channel}: {a.address}
                  </code>
                ))}
              </div>
            </div>
            <Button size="sm" variant="outline" onClick={() => setEditing(u)}>
              <Pencil /> {c("edit")}
            </Button>
          </div>
        </Card>
        )}
      </ListView>
      <Sheet open={editing !== null} onOpenChange={(open) => !open && setEditing(null)}>
        <SheetContent side="right" className="gap-0 p-0 sm:max-w-xl">
          {editing !== null ? <UserForm user={editing === "new" ? null : editing} groups={data.groups} teams={data.teams} settings={data} onDone={() => setEditing(null)} /> : null}
        </SheetContent>
      </Sheet>
    </div>
  );
}

/** Every right the chosen groups give, where it comes from (a group, or another
 * right that brings it), and whether it holds always or only while switched on. */
function EffectiveRights({ groups, settings }: { groups: GroupDoc[]; settings: Settings }) {
  const t = useT(settingsPeopleMessages);
  const origin = new Map<string, string>();
  for (const g of groups) {
    for (const p of g.permissions) {
      if (!origin.has(p)) origin.set(p, g.name);
      for (const brought of settings.permission_implied?.[p] ?? []) {
        if (!origin.has(brought)) origin.set(brought, t("via", { right: p, group: g.name }));
      }
    }
  }
  if (!origin.size) return null;
  const powerful = settings.permission_powerful ?? POWERFUL;
  // What a powerful right brings holds only while it is switched on, unless a group gives it too.
  const onDemand = (p: string) =>
    powerful.includes(p as Permission) ||
    !groups.some((g) =>
      g.permissions.some((q) => !powerful.includes(q) && (q === p || (settings.permission_implied?.[q] ?? []).includes(p))),
    );
  return (
    <div className="mt-2 rounded-lg border p-2 text-xs">
      <div className="mb-1 font-medium">{t("effectiveRights")}</div>
      <ul className="space-y-0.5">
        {[...origin.entries()].sort(([a], [b]) => a.localeCompare(b)).map(([p, from]) => (
          <li key={p} className="flex flex-wrap items-center gap-1.5">
            <code>{p}</code>
            <span className="text-muted-foreground">· {from}</span>
            {onDemand(p) ? <Badge variant="outline">{t("onDemand")}</Badge> : null}
          </li>
        ))}
      </ul>
    </div>
  );
}

function UserForm({ user: u, groups, teams, settings, onDone }: { user: User | null; groups: GroupDoc[]; teams: TeamDoc[]; settings: Settings; onDone: () => void }) {
  const t = useT(settingsPeopleMessages);
  const c = useT(commonMessages);
  const refresh = useRefresh();
  const confirm = useConfirm();
  const { data: me } = useMe();
  const [name, setName] = useState(u?.name ?? "");
  const [aliases, setAliases] = useState((u?.aliases ?? []).join(", "));
  const [accounts, setAccounts] = useState<ChannelAccount[]>(u?.accounts ?? [{ channel: "web", address: "" }]);
  // New people go into Members, the default group, unless changed here.
  const [groupIds, setGroupIds] = useState(new Set(u?.group_ids ?? (groups.some((g) => g.id === "member") ? ["member"] : [])));
  const [teamIds, setTeamIds] = useState(new Set(u?.team_ids ?? []));
  const [notes, setNotes] = useState(u?.notes ?? "");
  // Their own choice is kept as it is, so saving here never drops it; null follows the installation.
  const [language, setLanguage] = useState<string | null>(u?.language ?? null);
  const [busy, setBusy] = useState(false);
  const isMe = u !== null && me?.name === u.name;
  const setAccount = (i: number, patch: Partial<ChannelAccount>) =>
    setAccounts(accounts.map((a, j) => (j === i ? { ...a, ...patch } : a)));
  const save = async () => {
    setBusy(true);
    try {
      const body = {
        id: u?.id ?? "new",
        name: name.trim(),
        aliases: aliases.split(",").map((a) => a.trim()).filter(Boolean),
        accounts: accounts.map((a) => ({ channel: a.channel.trim(), address: a.address.trim() })).filter((a) => a.channel && a.address),
        group_ids: [...groupIds],
        team_ids: [...teamIds],
        notes: notes.trim() || null,
        language: language || null,
      };
      if (u) await send("PUT", `/api/settings/users/${encodeURIComponent(u.id)}`, body);
      else await send("POST", "/api/settings/users", body);
      toast.success(t("saved"));
      refresh();
      onDone();
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      setBusy(false);
    }
  };
  const remove = async () => {
    if (!u) return;
    if (!(await confirm({ title: t("deleteUserTitle", { name: u.name }), body: t("deleteUserBody"), action: c("delete"), destructive: true })))
      return;
    try {
      await api("DELETE", `/api/settings/users/${encodeURIComponent(u.id)}`);
      refresh();
      onDone();
    } catch (e) {
      toast.error((e as Error).message);
    }
  };
  return (
    <form
      className="flex h-full flex-col"
      onSubmit={(e) => {
        e.preventDefault();
        void save();
      }}
    >
      <SheetHeader className="border-b">
        <SheetTitle>{u ? u.name : t("newUser")}</SheetTitle>
        <SheetDescription>{t("appliesAtOnce")}</SheetDescription>
      </SheetHeader>
      <div className="flex-1 space-y-4 overflow-y-auto p-4">
        <Label>
          {c("name")}
          <Input required value={name} onChange={(e) => setName(e.target.value)} placeholder={t("namePlaceholder")} />
        </Label>
        <Label>
          {t("aliases")}
          <Input value={aliases} onChange={(e) => setAliases(e.target.value)} placeholder={t("aliasesPlaceholder")} />
          <Hint>{t("aliasesHint")}</Hint>
        </Label>
        <div className="space-y-2">
          <div className="text-sm font-medium">{t("accounts")}</div>
          {accounts.map((a, i) => (
            <div key={i} className="flex items-start gap-2">
              <NativeSelect className="w-28 shrink-0" value={CHANNELS.includes(a.channel) ? a.channel : "other"} onChange={(e) => setAccount(i, { channel: e.target.value === "other" ? "" : e.target.value })}>
                {CHANNELS.map((ch) => (
                  <option key={ch} value={ch}>
                    {ch}
                  </option>
                ))}
                <option value="other">{t("other")}</option>
              </NativeSelect>
              {!CHANNELS.includes(a.channel) ? (
                <Input className="w-24 shrink-0" value={a.channel} onChange={(e) => setAccount(i, { channel: e.target.value })} placeholder={t("channelPlaceholder")} />
              ) : null}
              <Input className="min-w-0 flex-1 font-mono text-xs" value={a.address} onChange={(e) => setAccount(i, { address: e.target.value })} placeholder={ADDRESS_HINT[a.channel] ? t(ADDRESS_HINT[a.channel]) : t("addressPlaceholder")} />
              <Button type="button" size="icon-sm" variant="ghost" onClick={() => setAccounts(accounts.filter((_, j) => j !== i))} aria-label={t("removeAccount")}>
                <X />
              </Button>
            </div>
          ))}
          <Button type="button" size="sm" variant="outline" onClick={() => setAccounts([...accounts, { channel: "signal", address: "" }])}>
            <Plus /> {t("addAccount")}
          </Button>
          <Hint>{t("accountsHint")}</Hint>
        </div>
        <div>
          <div className="mb-1 text-sm font-medium">{t("groups")}</div>
          {groups.map((g) => (
            <CheckRow
              key={g.id}
              label={g.name}
              hint={g.permissions.join(", ") || t("noRights")}
              checked={groupIds.has(g.id)}
              onChange={(on) => {
                const next = new Set(groupIds);
                if (on) next.add(g.id);
                else next.delete(g.id);
                setGroupIds(next);
              }}
            />
          ))}
          <Hint>{t("groupsHint")}</Hint>
          <EffectiveRights groups={groups.filter((g) => groupIds.has(g.id))} settings={settings} />
        </div>
        {teams.length ? (
          <div>
            <div className="mb-1 text-sm font-medium">{t("teams")}</div>
            {teams.map((team) => (
              <CheckRow
                key={team.id}
                label={team.name}
                hint={team.description || undefined}
                checked={teamIds.has(team.id)}
                onChange={(on) => {
                  const next = new Set(teamIds);
                  if (on) next.add(team.id);
                  else next.delete(team.id);
                  setTeamIds(next);
                }}
              />
            ))}
            <Hint>{t("teamsHint")}</Hint>
          </div>
        ) : null}
        <Label>
          {t("language")}
          <NativeSelect value={language ?? ""} onChange={(e) => setLanguage(e.target.value || null)}>
            <option value="">{t("languageDefault")}</option>
            {LANGUAGES.map((l) => (
              <option key={l.code} value={l.code}>
                {l.label}
              </option>
            ))}
          </NativeSelect>
          <Hint>{t("languageHint")}</Hint>
        </Label>
        <Label>
          {t("notes")}
          <Textarea rows={3} className="font-sans" value={notes} onChange={(e) => setNotes(e.target.value)} placeholder={t("notesPlaceholder")} />
        </Label>
        {u ? <PasswordSection user={u} isMe={isMe} /> : null}
        {u ? (
          <div>
            <div className="mb-1 text-sm font-medium">{t("signedIn")}</div>
            <SessionsList userId={u.id} />
            <div className="mt-3">
              <TokensList userId={u.id} />
              {isMe ? null : <TokenForUser user={u} />}
            </div>
          </div>
        ) : null}
      </div>
      <div className="flex gap-2 border-t p-4 pb-[calc(env(safe-area-inset-bottom)+1rem)]">
        <Button type="submit" disabled={busy || !name.trim()} className="flex-1 sm:flex-none">
          {u ? c("save") : c("create")}
        </Button>
        <Button type="button" variant="outline" onClick={onDone}>
          {c("cancel")}
        </Button>
        <span className="flex-1" />
        {u && !isMe ? (
          <Button type="button" variant="ghost" className="text-destructive" onClick={remove}>
            <Trash2 /> {c("delete")}
          </Button>
        ) : null}
      </div>
    </form>
  );
}

/** The user's password for the console's own login (`web.auth.mode: password`). Never shown, only set or removed. */
function PasswordSection({ user, isMe }: { user: User; isMe: boolean }) {
  const t = useT(settingsPeopleMessages);
  const c = useT(commonMessages);
  const queryClient = useQueryClient();
  const confirm = useConfirm();
  const { data } = useQuery({ queryKey: ["passwords"], queryFn: () => api<PasswordState>("GET", "/api/passwords") });
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const has = isMe ? data?.mine : data?.users?.includes(user.id);
  const hasApp = data?.totp_users?.includes(user.id);
  const hasPasskeys = data?.passkey_users?.includes(user.id);
  const path = `/api/passwords/${encodeURIComponent(user.id)}`;
  const run = async (action: () => Promise<unknown>, done: string) => {
    setBusy(true);
    try {
      await action();
      toast.success(done);
      setPassword("");
      void queryClient.invalidateQueries({ queryKey: ["passwords"] });
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      setBusy(false);
    }
  };
  const remove = async () => {
    if (!(await confirm({ title: t("removePasswordTitle", { name: user.name }), body: t("removePasswordBody"), action: c("remove"), destructive: true })))
      return;
    await run(() => api("DELETE", path), t("passwordRemoved"));
  };
  const removePasskeys = async () => {
    if (!(await confirm({ title: t("removePasskeysTitle", { name: user.name }), body: t("removePasskeysBody"), action: c("remove"), destructive: true })))
      return;
    await run(() => api("DELETE", `${path}/passkeys`), t("passkeysRemoved"));
  };
  const removeApp = async () => {
    if (!(await confirm({ title: t("removeAppTitle", { name: user.name }), body: t("removeAppBody"), action: c("remove"), destructive: true })))
      return;
    await run(() => api("DELETE", `${path}/totp`), t("appRemoved"));
  };
  return (
    <div className="space-y-2">
      <div className="flex items-center gap-2 text-sm font-medium">
        <KeyRound className="size-4" /> {t("consolePassword")}
        <Badge variant={has ? "secondary" : "outline"}>{has ? t("passwordSet") : t("passwordNone")}</Badge>
      </div>
      {isMe && has ? (
        <Hint>{t("changeOwnHint")}</Hint>
      ) : (
        <div className="flex gap-2">
          <Input type="password" autoComplete="new-password" className="min-w-0 flex-1" placeholder={has ? t("newPassword") : t("atLeast8")} value={password} onChange={(e) => setPassword(e.target.value)} />
          <Button
            type="button"
            variant="outline"
            disabled={busy || password.length < 8}
            onClick={() => void run(() => api("PUT", isMe ? "/api/me/password" : path, { password }), t("passwordSetDone"))}
          >
            {t("set")}
          </Button>
          {has && !isMe ? (
            <Button type="button" variant="ghost" className="text-destructive" disabled={busy} onClick={() => void remove()}>
              {c("remove")}
            </Button>
          ) : null}
        </div>
      )}
      <Hint>{t("passwordHint")}</Hint>
      {hasPasskeys ? (
        <div className="flex flex-wrap items-center gap-2 text-sm">
          <Badge variant="secondary">{t("passkeysSet")}</Badge>
          {isMe ? null : (
            <Button type="button" variant="ghost" size="sm" className="text-destructive" disabled={busy} onClick={() => void removePasskeys()}>
              {t("removePasskeys")}
            </Button>
          )}
        </div>
      ) : null}
      {hasApp ? (
        <div className="flex flex-wrap items-center gap-2 text-sm">
          <Badge variant="secondary">{t("appSet")}</Badge>
          {isMe ? null : (
            <Button type="button" variant="ghost" size="sm" className="text-destructive" disabled={busy} onClick={() => void removeApp()}>
              {t("removeApp")}
            </Button>
          )}
        </div>
      ) : null}
    </div>
  );
}

export function GroupsPanel({ data }: { data: Settings }) {
  const t = useT(settingsPeopleMessages);
  const c = useT(commonMessages);
  const [editing, setEditing] = useState<GroupDoc | "new" | null>(null);
  const membersOf = (g: GroupDoc) => data.users.filter((u) => u.group_ids.includes(g.id));
  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-start gap-3">
        <p className="min-w-0 flex-1 text-sm text-muted-foreground">
          {t("groupsIntro")}
        </p>
        <Button onClick={() => setEditing("new")}>
          <Plus /> {t("newGroup")}
        </Button>
      </div>
      <ListView
        items={data.groups}
        noun={t("groupsNoun")}
        param="g."
        keyOf={(g) => g.id}
        text={(g) => `${g.name} ${g.id} ${g.description}`}
        facets={[{ label: t("facetRights"), id: "rights", value: (g) => (g.permissions.length ? g.permissions : t("noRights")) }]}
        empty={t("noGroups")}
      >
        {(g) => {
          const members = membersOf(g);
          return (
            <Card className="p-4">
              <div className="flex items-start gap-3">
                <span className="flex size-9 shrink-0 items-center justify-center rounded-lg bg-muted">
                  <Users className="size-4" />
                </span>
                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-medium">{g.name}</span>
                    <code className="text-xs text-muted-foreground">{g.id}</code>
                    {g.permissions.map((p) => (
                      <Badge key={p} variant="secondary">
                        {p}
                      </Badge>
                    ))}
                    {g.messages_per_minute ? <Badge variant="outline">{t("messagesPerMinuteBadge", { count: g.messages_per_minute })}</Badge> : null}
                  </div>
                  {g.description ? <p className="text-xs text-muted-foreground">{g.description}</p> : null}
                  <p className="mt-1 text-xs text-muted-foreground">
                    {members.length === 0
                      ? t("noMembers")
                      : members.length <= 5
                        ? t("membersList", { names: members.map((u) => u.name).join(", ") })
                        : t("membersMore", {
                            count: members.length,
                            names: members
                              .slice(0, 3)
                              .map((u) => u.name)
                              .join(", "),
                            more: members.length - 3,
                          })}
                  </p>
                </div>
                <Button size="sm" variant="outline" onClick={() => setEditing(g)}>
                  <Pencil /> {c("edit")}
                </Button>
              </div>
            </Card>
          );
        }}
      </ListView>
      <Sheet open={editing !== null} onOpenChange={(open) => !open && setEditing(null)}>
        <SheetContent side="right" className="gap-0 p-0 sm:max-w-xl">
          {editing !== null ? <GroupForm group={editing === "new" ? null : editing} data={data} onDone={() => setEditing(null)} /> : null}
        </SheetContent>
      </Sheet>
    </div>
  );
}

function GroupForm({ group: g, data, onDone }: { group: GroupDoc | null; data: Settings; onDone: () => void }) {
  const t = useT(settingsPeopleMessages);
  const c = useT(commonMessages);
  const refresh = useRefresh();
  const confirm = useConfirm();
  const [name, setName] = useState(g?.name ?? "");
  const [description, setDescription] = useState(g?.description ?? "");
  const [permissions, setPermissions] = useState(new Set<string>(g?.permissions ?? ["chat"]));
  const [perMinute, setPerMinute] = useState(g?.messages_per_minute ? String(g.messages_per_minute) : "");
  const [mcpTools, setMcpTools] = useState<McpTools>(g?.mcp_tools ?? {});
  const { data: me } = useMe();
  // Without administer, powerful rights are neither given nor taken (the server refuses it too).
  const admin = can(me, "administer");
  const before = new Set(g ? data.users.filter((u) => u.group_ids.includes(g.id)).map((u) => u.id) : []);
  const [members, setMembers] = useState(new Set(before));
  const [search, setSearch] = useState("");
  const [busy, setBusy] = useState(false);
  const toggle = (set: Set<string>, id: string, on: boolean) => {
    const next = new Set(set);
    if (on) next.add(id);
    else next.delete(id);
    return next;
  };
  const wanted = search.trim().toLowerCase();
  // Members first, then the rest; a search narrows both.
  const people = [...data.users]
    .filter((u) => !wanted || `${u.name} ${u.aliases.join(" ")} ${u.accounts.map((a) => a.address).join(" ")}`.toLowerCase().includes(wanted))
    .sort((a, b) => Number(members.has(b.id)) - Number(members.has(a.id)) || a.name.localeCompare(b.name));
  const save = async () => {
    setBusy(true);
    try {
      const body = {
        id: g?.id ?? "new",
        name: name.trim(),
        description: description.trim(),
        permissions: [...permissions],
        messages_per_minute: perMinute.trim() ? Number(perMinute) : null,
        mcp_tools: mcpTools,
      };
      let id = g?.id;
      if (g) await send("PUT", `/api/settings/groups/${encodeURIComponent(g.id)}`, body);
      else id = ((await send("POST", "/api/settings/groups", body)) as GroupDoc).id;
      // Membership is kept on each user: save those whose membership changed.
      for (const u of data.users) {
        const was = before.has(u.id);
        const is = members.has(u.id);
        if (was === is || !id) continue;
        const groupIds = is ? [...u.group_ids, id] : u.group_ids.filter((x) => x !== id);
        await send("PUT", `/api/settings/users/${encodeURIComponent(u.id)}`, { ...u, group_ids: groupIds });
      }
      toast.success(t("saved"));
      refresh();
      onDone();
    } catch (e) {
      toast.error((e as Error).message);
      refresh();
    } finally {
      setBusy(false);
    }
  };
  const remove = async () => {
    if (!g) return;
    if (!(await confirm({ title: t("deleteGroupTitle", { name: g.name }), action: c("delete"), destructive: true }))) return;
    try {
      await api("DELETE", `/api/settings/groups/${encodeURIComponent(g.id)}`);
      refresh();
      onDone();
    } catch (e) {
      toast.error((e as Error).message);
    }
  };
  return (
    <form
      className="flex h-full flex-col"
      onSubmit={(e) => {
        e.preventDefault();
        void save();
      }}
    >
      <SheetHeader className="border-b">
        <SheetTitle>{g ? g.name : t("newGroup")}</SheetTitle>
        <SheetDescription>{g ? t("idAppliesAtOnce", { id: g.id }) : t("appliesAtOnce")}</SheetDescription>
      </SheetHeader>
      <div className="flex-1 space-y-4 overflow-y-auto p-4">
        <Label>
          {c("name")}
          <Input required value={name} onChange={(e) => setName(e.target.value)} placeholder={t("groupNamePlaceholder")} />
          {g ? null : <Hint>{t("idHint")}</Hint>}
        </Label>
        <Label>
          {c("description")}
          <Input value={description} onChange={(e) => setDescription(e.target.value)} placeholder={t("groupDescriptionPlaceholder")} />
        </Label>
        <div>
          <div className="mb-1 text-sm font-medium">{t("rights")}</div>
          {RIGHT_SECTIONS.map(([section, rights]) => {
            const shown = [...rights.filter((p) => data.permissions.includes(p)), ...(section === "rightsAdmin" ? data.permissions.filter((p) => !SECTIONED.has(p)) : [])];
            return shown.length ? (
              <div key={section} className="mb-2">
                <div className="mt-2 text-xs font-medium tracking-wide text-muted-foreground uppercase">{t(section)}</div>
                {shown.map((p) => {
                  // A right another chosen right already brings: shown ticked, and not to be chosen on its own.
                  const by = [...permissions].find((q) => data.permission_implied?.[q]?.includes(p));
                  const powerful = (data.permission_powerful ?? POWERFUL).includes(p);
                  const guarded = (data.permission_guarded ?? GUARDED).includes(p);
                  // A family's members (approve_own, approve_team) sit under it.
                  const member = Object.entries(data.permission_families ?? {}).some(([, members]) => members.includes(p));
                  return (
                    <div key={p} className={member ? "ml-6" : undefined}>
                      <CheckRow
                        label={
                          <span className="inline-flex items-center gap-1.5">
                            <code>{p}</code>
                            {powerful ? <Badge variant="outline">{t("onDemand")}</Badge> : null}
                          </span>
                        }
                        hint={by ? `${data.permission_descriptions?.[p] ?? ""} ${t("impliedBy", { name: by })}` : data.permission_descriptions?.[p]}
                        checked={Boolean(by) || permissions.has(p)}
                        disabled={Boolean(by) || (!admin && guarded)}
                        onChange={(on) => setPermissions(toggle(permissions, p, on))}
                      />
                    </div>
                  );
                })}
              </div>
            ) : null;
          })}
          <Hint>{t("rightsHint")}</Hint>
        </div>
        <Label>
          {t("messagesPerMinute")}
          <Input type="number" min={1} className="w-32" placeholder={t("general")} value={perMinute} onChange={(e) => setPerMinute(e.target.value)} />
          <Hint>{t("messagesPerMinuteHint")}</Hint>
        </Label>
        <McpToolPicker value={mcpTools} onChange={setMcpTools} active={permissions.has("mcp") || permissions.has("administer")} />
        <div className="space-y-2">
          <div className="text-sm font-medium">
            {t("members")} <span className="font-normal text-muted-foreground">({members.size})</span>
          </div>
          <Input value={search} onChange={(e) => setSearch(e.target.value)} placeholder={t("searchPlaceholder")} />
          <div className="max-h-80 overflow-y-auto rounded-md border px-2">
            {people.map((u) => (
              <CheckRow key={u.id} label={u.name} checked={members.has(u.id)} onChange={(on) => setMembers(toggle(members, u.id, on))} />
            ))}
            {people.length === 0 ? <p className="py-2 text-xs text-muted-foreground">{t("nobodyMatches")}</p> : null}
          </div>
        </div>
      </div>
      <div className="flex gap-2 border-t p-4 pb-[calc(env(safe-area-inset-bottom)+1rem)]">
        <Button type="submit" disabled={busy || !name.trim()} className="flex-1 sm:flex-none">
          {g ? c("save") : c("create")}
        </Button>
        <Button type="button" variant="outline" onClick={onDone}>
          {c("cancel")}
        </Button>
        <span className="flex-1" />
        {g ? (
          <Button type="button" variant="ghost" className="text-destructive" onClick={remove} disabled={before.size > 0} title={before.size ? t("takeMembersOut") : undefined}>
            <Trash2 /> {c("delete")}
          </Button>
        ) : null}
      </div>
    </form>
  );
}
