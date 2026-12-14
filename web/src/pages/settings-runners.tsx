import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Copy, House, KeyRound, Pencil, Plus, Server, Trash2, X } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";
import { AudiencePicker } from "@/components/audience-picker";
import { ErrorBox, Loading } from "@/components/page";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Hint, Input, Label, NativeSelect, Textarea } from "@/components/ui/input";
import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle } from "@/components/ui/sheet";
import { Switch } from "@/components/ui/switch";
import { api, type HostAccess, type Load, type RunnerInvitation, type RunnerRow, type RunnersData } from "@/lib/api";
import { useT } from "@/i18n/i18n";
import { commonMessages } from "@/i18n/messages/common";
import { settingsRunnersMessages } from "@/i18n/messages/settings-runners";
import { useConfirm } from "@/lib/confirm";
import { cn } from "@/lib/utils";
import { ServerTurnsForm } from "./settings-sections";

const ACCESS: Record<HostAccess, "accessSandbox" | "accessFiles" | "accessShell" | "accessFull"> = {
  sandbox: "accessSandbox",
  files: "accessFiles",
  shell: "accessShell",
  full: "accessFull",
};

const listOf = (text: string) => [...new Set(text.split(/[\s,]+/).map((t) => t.trim()).filter(Boolean))];
const linesOf = (text: string) => text.split("\n").map((t) => t.trim()).filter(Boolean);

/** Runners: ai-os itself, which runs every turn not placed elsewhere, and the
 * computers that run agents for it. An agent runs on one when the runner has every
 * label of the agent's "Runs on"; one that takes overflow also gets general turns
 * when ai-os has no slot. */
export function RunnersPanel() {
  const t = useT(settingsRunnersMessages);
  const c = useT(commonMessages);
  const queryClient = useQueryClient();
  const confirm = useConfirm();
  const { data, isLoading, error } = useQuery({
    queryKey: ["runners"],
    queryFn: () => api<RunnersData>("GET", "/api/runners"),
    refetchInterval: 10_000,
  });
  // Only for the counts on ai-os's own row; without the right to view logs it stays empty.
  const { data: load } = useQuery({
    queryKey: ["load"],
    queryFn: () => api<Load>("GET", "/api/load"),
    refetchInterval: 10_000,
    retry: false,
  });
  const [editing, setEditing] = useState<RunnerRow | "new" | null>(null);
  const [server, setServer] = useState(false);
  const [invitation, setInvitation] = useState<RunnerInvitation | null>(null);
  const [removed, setRemoved] = useState<string | null>(null);
  if (isLoading) return <Loading />;
  if (error || !data) return <ErrorBox error={error} />;
  const refresh = () => void queryClient.invalidateQueries({ queryKey: ["runners"] });
  const userName = (id: string | null) => data.users.find((u) => u.id === id)?.name ?? id;

  const invite = async (r: RunnerRow) => {
    const ok = await confirm({
      title: t("joinTitle", { name: r.name }),
      body: r.joined ? t("joinBodyJoined") : t("joinBodyNew"),
      action: t("makeOne"),
    });
    if (!ok) return;
    try {
      setInvitation(await api<RunnerInvitation>("POST", `/api/runners/${encodeURIComponent(r.name)}/join`));
      refresh();
    } catch (e) {
      toast.error((e as Error).message);
    }
  };
  const remove = async (r: RunnerRow) => {
    const ok = await confirm({
      title: t("removeTitle", { name: r.name }),
      body: t("removeBody"),
      action: c("remove"),
      destructive: true,
    });
    if (!ok) return;
    try {
      await api("DELETE", `/api/runners/${encodeURIComponent(r.name)}`);
      refresh();
      setRemoved(r.name);
    } catch (e) {
      toast.error((e as Error).message);
    }
  };

  return (
    <div className="space-y-4">
      <Card>
        <CardHeader>
          <CardTitle>{t("runners")}</CardTitle>
          <CardDescription>{t("runnersDescription")}</CardDescription>
        </CardHeader>
        <CardContent className="space-y-3">
          <div className="flex justify-end">
            <Button size="sm" onClick={() => setEditing("new")}>
              <Plus /> {t("addRunner")}
            </Button>
          </div>
          <div className="flex flex-col gap-3 rounded-lg border p-3 sm:flex-row sm:items-start">
            <span className="flex size-9 shrink-0 items-center justify-center rounded-lg bg-muted">
              <House className="size-4" />
            </span>
            <div className="min-w-0 flex-1 space-y-1">
              <div className="flex flex-wrap items-center gap-2">
                <span className="font-medium">ai-os</span>
                <Badge variant="success">{t("thisServer")}</Badge>
              </div>
              <p className="text-xs text-muted-foreground">
                {t("serverRuns")}
                {load
                  ? `${t("serverTurns", { running: load.turns.running.length, limit: load.turns.limit })}${load.turns.waiting.length ? t("serverWaiting", { count: load.turns.waiting.length }) : ""}`
                  : null}
              </p>
            </div>
            <div className="flex flex-wrap gap-2">
              <Button size="sm" variant="outline" onClick={() => setServer(true)}>
                <Pencil /> {c("edit")}
              </Button>
            </div>
          </div>
          {data.runners.length ? (
            data.runners.map((r) => (
              <div key={r.name} className={cn("flex flex-col gap-3 rounded-lg border p-3 sm:flex-row sm:items-start", !r.enabled && "opacity-70")}>
                <span className="flex size-9 shrink-0 items-center justify-center rounded-lg bg-muted">
                  <Server className="size-4" />
                </span>
                <div className="min-w-0 flex-1 space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-medium">{r.name}</span>
                    {r.online ? <Badge variant="success">{t("online")}</Badge> : <Badge variant="secondary">{r.joined ? t("offline") : t("notJoined")}</Badge>}
                    {r.enabled ? null : <Badge variant="destructive">{t("off")}</Badge>}
                    <Badge variant="outline">{r.max_host_access}</Badge>
                    {r.overflow ? <Badge variant="outline">{t("takesOverflow")}</Badge> : null}
                    <Badge variant="outline">{r.owner_id ? t("onlyUser", { name: userName(r.owner_id) }) : t("shared")}</Badge>
                  </div>
                  <div className="flex flex-wrap gap-1.5">
                    {r.labels.map((l) => (
                      <Badge key={l} variant="secondary">
                        {l}
                      </Badge>
                    ))}
                  </div>
                  <p className="text-xs text-muted-foreground">
                    {r.online
                      ? `${t("onlineDetail", { platform: r.platform ?? "", version: r.version ?? "?", active: r.active, max: r.max_parallel })}${r.sandbox ? "" : t("noSandbox")}`
                      : r.join_pending
                        ? t("joinPending")
                        : r.joined
                          ? t("notConnected")
                          : t("makeJoin")}
                  </p>
                </div>
                <div className="flex flex-wrap gap-2">
                  <Button size="sm" variant="outline" onClick={() => setEditing(r)}>
                    <Pencil /> {c("edit")}
                  </Button>
                  <Button size="sm" variant="outline" onClick={() => invite(r)}>
                    <KeyRound /> {t("joinCommand")}
                  </Button>
                  <Button size="sm" variant="ghost" className="text-destructive" onClick={() => remove(r)} aria-label={t("removeName", { name: r.name })}>
                    <Trash2 />
                  </Button>
                </div>
              </div>
            ))
          ) : (
            <p className="text-sm text-muted-foreground">{t("noRunners")}</p>
          )}
        </CardContent>
      </Card>
      <Sheet open={editing !== null} onOpenChange={(open) => !open && setEditing(null)}>
        <SheetContent side="right" className="gap-0 overflow-y-auto p-0 sm:max-w-xl">
          {editing !== null ? (
            <RunnerForm
              data={data}
              runner={editing === "new" ? null : editing}
              onDone={(made) => {
                setEditing(null);
                if (made) setInvitation(made);
                refresh();
              }}
            />
          ) : null}
        </SheetContent>
      </Sheet>
      <Sheet open={server} onOpenChange={setServer}>
        <SheetContent side="right" className="gap-0 overflow-y-auto p-0 sm:max-w-xl">
          <div className="space-y-4 p-4 md:p-6">
            <SheetHeader className="p-0">
              <SheetTitle>ai-os</SheetTitle>
              <SheetDescription>{t("serverDescription")}</SheetDescription>
            </SheetHeader>
            {server ? (
              <ServerTurnsForm
                onDone={() => {
                  setServer(false);
                  void queryClient.invalidateQueries({ queryKey: ["load"] });
                }}
              />
            ) : null}
          </div>
        </SheetContent>
      </Sheet>
      <Card>
        <CardHeader>
          <CardTitle>{t("removingTitle")}</CardTitle>
          <CardDescription>{t("removingDescription")}</CardDescription>
        </CardHeader>
        <CardContent>
          <Removal />
        </CardContent>
      </Card>
      <Sheet open={removed !== null} onOpenChange={(open) => !open && setRemoved(null)}>
        <SheetContent side="right" className="gap-0 p-0 sm:max-w-xl">
          <div className="space-y-4 p-4 md:p-6">
            <SheetHeader className="p-0">
              <SheetTitle>{t("removed", { name: removed ?? "" })}</SheetTitle>
              <SheetDescription>{t("removedDescription")}</SheetDescription>
            </SheetHeader>
            {removed ? <Removal name={removed} /> : null}
          </div>
        </SheetContent>
      </Sheet>
      <Sheet open={invitation !== null} onOpenChange={(open) => !open && setInvitation(null)}>
        <SheetContent side="right" className="gap-0 p-0 sm:max-w-xl">
          {invitation ? <Invitation invitation={invitation} /> : null}
        </SheetContent>
      </Sheet>
    </div>
  );
}

/** A command with a button to copy it. */
function CommandBox({ command }: { command: string }) {
  const t = useT(settingsRunnersMessages);
  const c = useT(commonMessages);
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(command);
      toast.success(t("copied"));
    } catch {
      toast.error(t("copyFailed"));
    }
  };
  return (
    <div className="flex items-start gap-2">
      <pre className="min-w-0 flex-1 rounded-md border bg-muted/40 p-3 font-mono text-xs break-all whitespace-pre-wrap select-all">{command}</pre>
      <Button type="button" size="icon" variant="outline" onClick={copy} aria-label={c("copy")}>
        <Copy />
      </Button>
    </div>
  );
}

/** The join commands, shown once: the token is not kept. Either works, once. */
function Invitation({ invitation }: { invitation: RunnerInvitation }) {
  const t = useT(settingsRunnersMessages);
  return (
    <div className="space-y-5 p-4 md:p-6">
      <SheetHeader className="p-0">
        <SheetTitle>{t("joinName", { name: invitation.runner.name })}</SheetTitle>
        <SheetDescription>{t("joinDescription")}</SheetDescription>
      </SheetHeader>
      <div className="space-y-2">
        <div className="text-sm font-medium">{t("background")}</div>
        <CommandBox command={invitation.command} />
        <Hint className="block">{t("backgroundHint")}</Hint>
      </div>
      <div className="space-y-2">
        <div className="text-sm font-medium">{t("terminalOnly")}</div>
        <CommandBox command={invitation.terminal_command} />
        <Hint className="block">{t("terminalHint")}</Hint>
      </div>
    </div>
  );
}

/** How a runner is taken away again: in the console, and on the computer. */
function Removal({ name }: { name?: string }) {
  const t = useT(settingsRunnersMessages);
  return (
    <div className="space-y-3 text-sm">
      <p>
        <span className="font-medium">{t("step1")}</span> {name ? t("step1Removed", { name }) : t("step1Remove")} {t("step1Rest")}
      </p>
      <div className="space-y-2">
        <p>
          <span className="font-medium">{t("step2")}</span> {t("step2Rest")}
        </p>
        <CommandBox command="aios-runner uninstall" />
        <p className="text-muted-foreground">{t("oldMac")}</p>
        <CommandBox command={MAC_UNINSTALL} />
        <p className="text-muted-foreground">{t("onLinux")}</p>
        <CommandBox command={LINUX_UNINSTALL} />
      </div>
    </div>
  );
}

const MAC_UNINSTALL = [
  "launchctl bootout gui/$(id -u)/zone.aios.remote-runner",
  "rm -f ~/Library/LaunchAgents/zone.aios.remote-runner.plist",
  "uv tool uninstall aios-runner",
  "rm -rf ~/.aios-runner /tmp/aios-runner-$(id -u)",
].join("\n");
const LINUX_UNINSTALL = [
  "systemctl --user disable --now aios-remote-runner.service",
  "rm -f ~/.config/systemd/user/aios-remote-runner.service",
  "uv tool uninstall aios-runner",
  "rm -rf ~/.aios-runner /tmp/aios-runner-$(id -u)",
].join("\n");

function RunnerForm({ data, runner, onDone }: { data: RunnersData; runner: RunnerRow | null; onDone: (made: RunnerInvitation | null) => void }) {
  const [form, setForm] = useState({
    name: runner?.name ?? "",
    labels: (runner?.labels ?? []).join(", "),
    owner: runner?.owner_id ?? "",
    onlyOne: Boolean(runner?.owner_id),
    available: runner?.available_to ?? null,
    access: runner?.max_host_access ?? ("sandbox" as HostAccess),
    read: (runner?.read_roots ?? []).join("\n"),
    write: (runner?.write_roots ?? []).join("\n"),
    parallel: String(runner?.max_parallel ?? 4),
    overflow: runner?.overflow ?? false,
    enabled: runner?.enabled ?? true,
  });
  const [busy, setBusy] = useState(false);
  const t = useT(settingsRunnersMessages);
  const c = useT(commonMessages);
  const onlyOne = form.onlyOne;
  const save = async () => {
    if (onlyOne && !form.owner) {
      toast.error(t("chooseUser"));
      return;
    }
    const body = {
      labels: listOf(form.labels),
      owner_id: onlyOne ? form.owner : null,
      available_to: onlyOne ? null : form.available && form.available.length ? form.available : null,
      max_host_access: form.access,
      read_roots: linesOf(form.read),
      write_roots: linesOf(form.write),
      max_parallel: Number(form.parallel) || 4,
      overflow: form.overflow,
      enabled: form.enabled,
    };
    setBusy(true);
    try {
      if (runner) {
        await api("PUT", `/api/runners/${encodeURIComponent(runner.name)}`, body);
        toast.success(t("saved"));
        onDone(null);
      } else {
        onDone(await api<RunnerInvitation>("POST", "/api/runners", { ...body, name: form.name.trim() }));
      }
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      setBusy(false);
    }
  };
  return (
    <form
      className="space-y-4 p-4 md:p-6"
      onSubmit={(e) => {
        e.preventDefault();
        void save();
      }}
    >
      <SheetHeader className="p-0">
        <SheetTitle>{runner ? runner.name : t("addRunner")}</SheetTitle>
        <SheetDescription>{t("formDescription")}</SheetDescription>
      </SheetHeader>
      {runner ? null : (
        <Label>
          {c("name")}
          <Input required pattern="[a-z][a-z0-9-]*" placeholder={t("namePlaceholder")} value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
        </Label>
      )}
      <fieldset className="space-y-4 rounded-lg border p-4">
        <legend className="px-1 text-sm font-medium">{t("whatRunsHere")}</legend>
        <Label>
          {t("labels")}
          <Input placeholder={t("labelsPlaceholder")} value={form.labels} onChange={(e) => setForm({ ...form, labels: e.target.value })} />
          <Hint>{t("labelsHint")}</Hint>
        </Label>
        <div className="space-y-1">
          <label className="flex items-center gap-3 text-sm font-medium">
            <Switch checked={form.overflow} onCheckedChange={(overflow) => setForm({ ...form, overflow })} />
            {t("takesOverflow")}
          </label>
          <Hint className="block">{t("overflowHint")}</Hint>
        </div>
        <Label className="w-56">
          {t("mostRuns")}
          <Input type="number" min={1} max={32} value={form.parallel} onChange={(e) => setForm({ ...form, parallel: e.target.value })} />
          <Hint>{t("mostRunsHint")}</Hint>
        </Label>
      </fieldset>
      <div className="space-y-2">
        <div className="text-sm font-medium">{t("whoseTurns")}</div>
        <div className="flex flex-wrap gap-x-4 gap-y-1 text-sm">
          <label className="flex items-center gap-2">
            <input type="radio" checked={!onlyOne} onChange={() => setForm({ ...form, onlyOne: false, owner: "" })} /> {t("sharedOption")}
          </label>
          <label className="flex items-center gap-2">
            <input type="radio" checked={onlyOne} onChange={() => setForm({ ...form, onlyOne: true })} /> {t("onlyOneUser")}
          </label>
        </div>
        {onlyOne ? <OwnerPicker users={data.users} value={form.owner} onChange={(owner) => setForm({ ...form, owner })} /> : null}
      </div>
      {onlyOne ? null : (
        <div className="space-y-1">
          <div className="text-sm font-medium">{t("availableTo")}</div>
          <AudiencePicker value={form.available} onChange={(v) => setForm((f) => ({ ...f, available: v }))} what={t("audienceWhat")} groups={data.groups} />
          <Hint>{t("availableHint")}</Hint>
        </div>
      )}
      <Label>
        {t("mostAccess")}
        <NativeSelect value={form.access} onChange={(e) => setForm({ ...form, access: e.target.value as HostAccess })}>
          {data.access_levels.map((a) => (
            <option key={a} value={a}>
              {t(ACCESS[a])}
            </option>
          ))}
        </NativeSelect>
        <Hint>
          {t("mostAccessHint")}
          {!onlyOne && (form.access === "shell" || form.access === "full") ? t("mostAccessWarning") : null}
        </Hint>
      </Label>
      <Label>
        {t("readFolders")}
        <Textarea
          rows={3}
          className="font-mono text-xs md:text-xs"
          placeholder="/Users/you/Documents"
          value={form.read}
          onChange={(e) => setForm({ ...form, read: e.target.value })}
        />
        <Hint>{t("readHint")}</Hint>
      </Label>
      <Label>
        {t("writeFolders")}
        <Textarea
          rows={3}
          className="font-mono text-xs md:text-xs"
          placeholder="/Users/you/Projects"
          value={form.write}
          onChange={(e) => setForm({ ...form, write: e.target.value })}
        />
      </Label>
      <label className="flex h-9 items-center gap-3 text-sm font-medium">
        <Switch checked={form.enabled} onCheckedChange={(enabled) => setForm({ ...form, enabled })} />
        {c("enabled")}
      </label>
      <div className="flex gap-2">
        <Button type="submit" disabled={busy}>
          {runner ? c("save") : t("addAndJoin")}
        </Button>
      </div>
    </form>
  );
}

/** Finds the one user a runner is for by name or address: a list of everyone
 * would be useless with hundreds of users. Shows at most `SHOWN` matches. */
function OwnerPicker({ users, value, onChange }: { users: RunnersData["users"]; value: string; onChange: (id: string) => void }) {
  const SHOWN = 8;
  const t = useT(settingsRunnersMessages);
  const [search, setSearch] = useState("");
  const chosen = users.find((u) => u.id === value);
  if (chosen) {
    return (
      <div className="flex items-center gap-2">
        <Badge variant="secondary" className="gap-1.5 py-1">
          {chosen.name}
          {chosen.email ? <span className="text-muted-foreground">{chosen.email}</span> : null}
          <button type="button" aria-label={t("removeName", { name: chosen.name })} className="ml-1 hover:text-destructive" onClick={() => onChange("")}>
            <X className="size-3" />
          </button>
        </Badge>
      </div>
    );
  }
  const wanted = search.trim().toLowerCase();
  const hits = wanted ? users.filter((u) => `${u.name} ${u.email ?? ""} ${u.id}`.toLowerCase().includes(wanted)) : [];
  return (
    <div className="space-y-1">
      <Input autoFocus placeholder={t("searchPlaceholder")} value={search} onChange={(e) => setSearch(e.target.value)} />
      {hits.length ? (
        <div className="divide-y rounded-md border">
          {hits.slice(0, SHOWN).map((u) => (
            <button key={u.id} type="button" className="flex w-full items-baseline gap-2 px-3 py-1.5 text-left text-sm hover:bg-accent" onClick={() => onChange(u.id)}>
              <span className="font-medium">{u.name}</span>
              {u.email ? <span className="truncate text-xs text-muted-foreground">{u.email}</span> : null}
            </button>
          ))}
        </div>
      ) : null}
      <Hint>
        {!wanted
          ? t("usersCount", { count: users.length })
          : hits.length > SHOWN
            ? t("tooMany", { count: hits.length, shown: SHOWN })
            : hits.length
              ? null
              : t("nobodyMatches")}
      </Hint>
    </div>
  );
}
