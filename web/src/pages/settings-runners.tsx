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
import { useConfirm } from "@/lib/confirm";
import { cn } from "@/lib/utils";
import { ServerTurnsForm } from "./settings-sections";

const ACCESS: Record<HostAccess, string> = {
  sandbox: "sandbox: only the run's own folder, Bash in the sandbox",
  files: "files: also the shared folders below, Bash in the sandbox",
  shell: "shell: Bash on the computer, files only in the shared folders",
  full: "full: everything the runner's user may do",
};

const listOf = (text: string) => [...new Set(text.split(/[\s,]+/).map((t) => t.trim()).filter(Boolean))];
const linesOf = (text: string) => text.split("\n").map((t) => t.trim()).filter(Boolean);

/** Runners: ai-os itself, which runs every turn not placed elsewhere, and the
 * computers that run agents for it. An agent runs on one when the runner has every
 * label of the agent's "Runs on"; one that takes overflow also gets general turns
 * when ai-os has no slot. */
export function RunnersPanel() {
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
      title: `New join command for ${r.name}?`,
      body: r.joined ? "Once it is used, the computer joined now stops working as this runner." : "Any earlier join command stops working.",
      action: "Make one",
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
      title: `Remove ${r.name}?`,
      body: "Its connection ends at once; agents that only it can run stop working. Afterwards you see how to remove the client from the computer.",
      action: "Remove",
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
          <CardTitle>Runners</CardTitle>
          <CardDescription>
            Where turns run. ai-os itself runs every turn that is not placed elsewhere. Other computers, such as your Mac, connect to ai-os as
            runners (no open port needed) and take the agents that ask for their labels, and, if they take overflow, general turns when ai-os
            is full. Runs use the Claude sign-in of this ai-os, sealed for each runner.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-3">
          <div className="flex justify-end">
            <Button size="sm" onClick={() => setEditing("new")}>
              <Plus /> Add runner
            </Button>
          </div>
          <div className="flex flex-col gap-3 rounded-lg border p-3 sm:flex-row sm:items-start">
            <span className="flex size-9 shrink-0 items-center justify-center rounded-lg bg-muted">
              <House className="size-4" />
            </span>
            <div className="min-w-0 flex-1 space-y-1">
              <div className="flex flex-wrap items-center gap-2">
                <span className="font-medium">ai-os</span>
                <Badge variant="success">this server</Badge>
              </div>
              <p className="text-xs text-muted-foreground">
                Runs every turn of an agent without "Runs on".
                {load
                  ? ` ${load.turns.running.length}/${load.turns.limit} turns${load.turns.waiting.length ? ` · ${load.turns.waiting.length} waiting` : ""}`
                  : null}
              </p>
            </div>
            <div className="flex flex-wrap gap-2">
              <Button size="sm" variant="outline" onClick={() => setServer(true)}>
                <Pencil /> Edit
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
                    {r.online ? <Badge variant="success">online</Badge> : <Badge variant="secondary">{r.joined ? "offline" : "not joined yet"}</Badge>}
                    {r.enabled ? null : <Badge variant="destructive">off</Badge>}
                    <Badge variant="outline">{r.max_host_access}</Badge>
                    {r.overflow ? <Badge variant="outline">takes overflow</Badge> : null}
                    <Badge variant="outline">{r.owner_id ? `only ${userName(r.owner_id)}` : "shared"}</Badge>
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
                      ? `${r.platform ?? ""} · client ${r.version ?? "?"} · ${r.active}/${r.max_parallel} runs${r.sandbox ? "" : " · no sandbox: Bash only from shell"}`
                      : r.join_pending
                        ? "A join command is open."
                        : r.joined
                          ? "Not connected."
                          : "Make a join command and run it on the computer."}
                  </p>
                </div>
                <div className="flex flex-wrap gap-2">
                  <Button size="sm" variant="outline" onClick={() => setEditing(r)}>
                    <Pencil /> Edit
                  </Button>
                  <Button size="sm" variant="outline" onClick={() => invite(r)}>
                    <KeyRound /> Join command
                  </Button>
                  <Button size="sm" variant="ghost" className="text-destructive" onClick={() => remove(r)} aria-label={`Remove ${r.name}`}>
                    <Trash2 />
                  </Button>
                </div>
              </div>
            ))
          ) : (
            <p className="text-sm text-muted-foreground">No other runners yet.</p>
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
              <SheetDescription>
                How many turns this server runs itself, and how long one waits before it overflows to a runner. It has no labels: an agent with
                "Runs on" always goes to a runner.
              </SheetDescription>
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
          <CardTitle>Removing a runner</CardTitle>
          <CardDescription>Two steps: in ai-os, then on the computer.</CardDescription>
        </CardHeader>
        <CardContent>
          <Removal />
        </CardContent>
      </Card>
      <Sheet open={removed !== null} onOpenChange={(open) => !open && setRemoved(null)}>
        <SheetContent side="right" className="gap-0 p-0 sm:max-w-xl">
          <div className="space-y-4 p-4 md:p-6">
            <SheetHeader className="p-0">
              <SheetTitle>{removed} removed</SheetTitle>
              <SheetDescription>Now take the client off the computer.</SheetDescription>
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
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(command);
      toast.success("Copied.");
    } catch {
      toast.error("Could not copy; select the command instead.");
    }
  };
  return (
    <div className="flex items-start gap-2">
      <pre className="min-w-0 flex-1 rounded-md border bg-muted/40 p-3 font-mono text-xs break-all whitespace-pre-wrap select-all">{command}</pre>
      <Button type="button" size="icon" variant="outline" onClick={copy} aria-label="Copy">
        <Copy />
      </Button>
    </div>
  );
}

/** The join commands, shown once: the token is not kept. Either works, once. */
function Invitation({ invitation }: { invitation: RunnerInvitation }) {
  return (
    <div className="space-y-5 p-4 md:p-6">
      <SheetHeader className="p-0">
        <SheetTitle>Join {invitation.runner.name}</SheetTitle>
        <SheetDescription>
          Run one of these in a terminal on the computer, as the user agents should act as. The token works once, for an hour, and is shown only
          now. Both install the runner client (with uv) and join.
        </SheetDescription>
      </SheetHeader>
      <div className="space-y-2">
        <div className="text-sm font-medium">In the background, started at every login</div>
        <CommandBox command={invitation.command} />
        <Hint className="block">For a computer that should always be a runner: a LaunchAgent on macOS, a systemd user unit on Linux. Log: ~/.aios-runner/runner.log (macOS).</Hint>
      </div>
      <div className="space-y-2">
        <div className="text-sm font-medium">Only in this terminal</div>
        <CommandBox command={invitation.terminal_command} />
        <Hint className="block">Runs until the terminal closes or Ctrl+C; nothing starts by itself. Start it again later with "aios-runner run".</Hint>
      </div>
    </div>
  );
}

/** How a runner is taken away again: in the console, and on the computer. */
function Removal({ name }: { name?: string }) {
  return (
    <div className="space-y-3 text-sm">
      <p>
        <span className="font-medium">1. In ai-os:</span> {name ? `${name} is removed:` : "Remove (the bin next to the runner):"} its connection ends at
        once and its secret stops working, so the computer cannot come back without a new join command.
      </p>
      <div className="space-y-2">
        <p>
          <span className="font-medium">2. On the computer:</span> stop the client and remove its service, key, folders and itself.
        </p>
        <CommandBox command="aios-runner uninstall" />
        <p className="text-muted-foreground">A client installed before this command existed, on macOS:</p>
        <CommandBox command={MAC_UNINSTALL} />
        <p className="text-muted-foreground">On Linux:</p>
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
  const onlyOne = form.onlyOne;
  const save = async () => {
    if (onlyOne && !form.owner) {
      toast.error("Choose the user, or make it shared.");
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
        toast.success("Saved.");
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
        <SheetTitle>{runner ? runner.name : "Add runner"}</SheetTitle>
        <SheetDescription>What runs on this computer, what it may do there, and for whom.</SheetDescription>
      </SheetHeader>
      {runner ? null : (
        <Label>
          Name
          <Input required pattern="[a-z][a-z0-9-]*" placeholder="lower-case, e.g. my-mac" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
        </Label>
      )}
      <fieldset className="space-y-4 rounded-lg border p-4">
        <legend className="px-1 text-sm font-medium">What runs here</legend>
        <Label>
          Labels
          <Input placeholder="e.g. mac, home" value={form.labels} onChange={(e) => setForm({ ...form, labels: e.target.value })} />
          <Hint>
            Agents whose "Runs on" asks for labels run here when this runner has every one of them (comma separated; its name always counts
            as runner:&lt;name&gt;). They get the access and shared folders set below.
          </Hint>
        </Label>
        <div className="space-y-1">
          <label className="flex items-center gap-3 text-sm font-medium">
            <Switch checked={form.overflow} onCheckedChange={(overflow) => setForm({ ...form, overflow })} />
            Takes overflow
          </label>
          <Hint className="block">
            When ai-os has no free slot (see ai-os on the Runners page), turns of agents without "Runs on" may run here, for the users this
            runner is open to. Always in the sandbox: no shared folders, no Bash, whatever the access below allows.
          </Hint>
        </div>
        <Label className="w-56">
          Most runs at the same time
          <Input type="number" min={1} max={32} value={form.parallel} onChange={(e) => setForm({ ...form, parallel: e.target.value })} />
          <Hint>
            Shared by both kinds. When every place is taken, a labelled agent waits or goes to another runner with its labels; overflow goes
            elsewhere.
          </Hint>
        </Label>
      </fieldset>
      <div className="space-y-2">
        <div className="text-sm font-medium">Whose turns run here</div>
        <div className="flex flex-wrap gap-x-4 gap-y-1 text-sm">
          <label className="flex items-center gap-2">
            <input type="radio" checked={!onlyOne} onChange={() => setForm({ ...form, onlyOne: false, owner: "" })} /> Shared
          </label>
          <label className="flex items-center gap-2">
            <input type="radio" checked={onlyOne} onChange={() => setForm({ ...form, onlyOne: true })} /> Only one user
          </label>
        </div>
        {onlyOne ? <OwnerPicker users={data.users} value={form.owner} onChange={(owner) => setForm({ ...form, owner })} /> : null}
      </div>
      {onlyOne ? null : (
        <div className="space-y-1">
          <div className="text-sm font-medium">Available to</div>
          <AudiencePicker value={form.available} onChange={(v) => setForm((f) => ({ ...f, available: v }))} what="this runner" groups={data.groups} />
          <Hint>What the connectors return for everyone whose turns run here passes through this computer and stays in the Claude CLI's files on it.</Hint>
        </div>
      )}
      <Label>
        Most access an agent gets
        <NativeSelect value={form.access} onChange={(e) => setForm({ ...form, access: e.target.value as HostAccess })}>
          {data.access_levels.map((a) => (
            <option key={a} value={a}>
              {ACCESS[a]}
            </option>
          ))}
        </NativeSelect>
        <Hint>
          An agent gets the lower of this and its own access.
          {!onlyOne && (form.access === "shell" || form.access === "full")
            ? " Bash there can read what other users' turns left on this computer, connector results included."
            : null}
        </Hint>
      </Label>
      <Label>
        Shared folders to read
        <Textarea
          rows={3}
          className="font-mono text-xs md:text-xs"
          placeholder="/Users/you/Documents"
          value={form.read}
          onChange={(e) => setForm({ ...form, read: e.target.value })}
        />
        <Hint>Absolute paths on that computer, one per line; from "files" up.</Hint>
      </Label>
      <Label>
        Shared folders to write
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
        Enabled
      </label>
      <div className="flex gap-2">
        <Button type="submit" disabled={busy}>
          {runner ? "Save" : "Add and make join command"}
        </Button>
      </div>
    </form>
  );
}

/** Finds the one user a runner is for by name or address: a list of everyone
 * would be useless with hundreds of users. Shows at most `SHOWN` matches. */
function OwnerPicker({ users, value, onChange }: { users: RunnersData["users"]; value: string; onChange: (id: string) => void }) {
  const SHOWN = 8;
  const [search, setSearch] = useState("");
  const chosen = users.find((u) => u.id === value);
  if (chosen) {
    return (
      <div className="flex items-center gap-2">
        <Badge variant="secondary" className="gap-1.5 py-1">
          {chosen.name}
          {chosen.email ? <span className="text-muted-foreground">{chosen.email}</span> : null}
          <button type="button" aria-label={`Remove ${chosen.name}`} className="ml-1 hover:text-destructive" onClick={() => onChange("")}>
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
      <Input autoFocus placeholder="Search by name or address" value={search} onChange={(e) => setSearch(e.target.value)} />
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
          ? `${users.length} users: type to find one.`
          : hits.length > SHOWN
            ? `${hits.length} match; showing ${SHOWN}, type more.`
            : hits.length
              ? null
              : "Nobody matches."}
      </Hint>
    </div>
  );
}
