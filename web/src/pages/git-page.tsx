import { useQuery, useQueryClient } from "@tanstack/react-query";
import { CloudDownload, CloudUpload, Copy, GitBranch, GitCompare, GitMerge, KeyRound, Plus, RefreshCw, RotateCcw, Trash2 } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";
import { ErrorBox, Loading } from "@/components/page";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Dialog, DialogContent, DialogDescription, DialogTitle } from "@/components/ui/dialog";
import { Hint, Input, Label, NativeSelect } from "@/components/ui/input";
import { Switch } from "@/components/ui/switch";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { api, type GitBranchRow, type GitCommit, type GitOverview, type GitRemoteInfo, type RemoteResult } from "@/lib/api";
import { useConfirm } from "@/lib/confirm";
import { when } from "@/lib/utils";

export const useRemote = () => useQuery({ queryKey: ["git-remote"], queryFn: () => api<GitRemoteInfo>("GET", "/api/git/remote") });

export const useGit = () => useQuery({ queryKey: ["git"], queryFn: () => api<GitOverview>("GET", "/api/git"), refetchInterval: 30_000 });

/** The Git tab of Settings: the configuration repository's remote and branches. */
export function GitPanel() {
  const { data, isLoading, error } = useGit();
  const [creating, setCreating] = useState(false);
  const [merging, setMerging] = useState<string | null>(null);
  const [switching, setSwitching] = useState<string | null>(null);
  const [resetting, setResetting] = useState<string | null>(null);
  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-start gap-3">
        <p className="min-w-0 flex-1 text-sm text-muted-foreground">
          The whole configuration (aios.yaml, agents, skills, connectors, triggers, roles) is a git repository. Each branch is a version of
          it; ai-os runs the one checked out.
        </p>
        <Button onClick={() => setCreating(true)} disabled={!data}>
          <Plus /> New branch
        </Button>
      </div>
      {isLoading ? <Loading /> : null}
      {error ? <ErrorBox error={error} /> : null}
      <RemoteCard />
      {data ? <OpenChanges data={data} /> : null}
      <div className="grid gap-3">
        {data?.branches.map((b) => (
          <BranchCard
            key={b.name}
            branch={b}
            data={data}
            onMerge={() => setMerging(b.name)}
            onSwitch={() => setSwitching(b.name)}
            onReset={() => setResetting(b.name)}
          />
        ))}
      </div>
      {data ? <NewBranch open={creating} onOpenChange={setCreating} data={data} /> : null}
      {data && merging ? <MergeDialog source={merging} data={data} onClose={() => setMerging(null)} /> : null}
      {data && switching ? <SwitchDialog branch={switching} data={data} onClose={() => setSwitching(null)} /> : null}
      {data && resetting ? <ResetDialog branch={resetting} data={data} onClose={() => setResetting(null)} /> : null}
    </div>
  );
}

function useRefreshAll() {
  const queryClient = useQueryClient();
  // Switching or merging into the running branch changes every configuration page.
  return () => void queryClient.invalidateQueries();
}

function BranchCard({
  branch: b,
  data,
  onMerge,
  onSwitch,
  onReset,
}: {
  branch: GitBranchRow;
  data: GitOverview;
  onMerge: () => void;
  onSwitch: () => void;
  onReset: () => void;
}) {
  const refreshAll = useRefreshAll();
  const { data: remote } = useRemote();
  const onRemote = remote?.url ? remote.branches[b.name] : undefined;
  const push = async () => {
    try {
      const result = await api<RemoteResult>("POST", "/api/git/push", { branch: b.name });
      toast.success(result.message || "Pushed.");
    } catch (e) {
      toast.error((e as Error).message);
    }
    refreshAll();
  };
  const pull = async () => {
    const response = await fetch("/api/git/pull", {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-Aios": "1" },
      body: JSON.stringify({ branch: b.name }),
    });
    if (response.status === 409) toast.error(`Not pulled: both sides changed ${(await response.json()).conflicts.join(", ")}`);
    else if (!response.ok) toast.error(await response.text());
    else toast.success(`${b.name} is up to date with the remote.`);
    refreshAll();
  };
  const confirm = useConfirm();
  const [files, setFiles] = useState<{ status: string; path: string }[] | null>(null);
  const compare = async () => {
    if (files) return setFiles(null);
    try {
      const result = await api<{ files: { status: string; path: string }[] }>("GET", `/api/git/compare?branch=${encodeURIComponent(b.name)}`);
      setFiles(result.files);
    } catch (e) {
      toast.error((e as Error).message);
    }
  };
  const remove = async (force = false) => {
    const ok = await confirm({
      title: `Delete ${b.name}?`,
      body: force ? "Its changes that are on no other branch are lost for good." : "Only possible when its changes are merged somewhere.",
      action: "Delete",
      destructive: true,
    });
    if (!ok) return;
    try {
      await api("POST", "/api/git/delete", { branch: b.name, force });
      refreshAll();
    } catch (e) {
      const message = (e as Error).message;
      if (!force && message.includes("delete it anyway")) return remove(true);
      toast.error(message);
    }
  };
  const label: Record<string, string> = { A: "added", M: "changed", D: "deleted", R: "renamed" };
  return (
    <Card className="p-4">
      <div className="flex items-start gap-3">
        <span className="flex size-9 shrink-0 items-center justify-center rounded-lg bg-muted">
          <GitBranch className="size-4" />
        </span>
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2">
            <code className="font-medium">{b.name}</code>
            {b.current ? <Badge variant="success">running</Badge> : null}
            {b.name === data.protected ? <Badge variant="secondary">main</Badge> : null}
            {!b.current && (b.ahead || b.behind) ? (
              <span className="text-xs text-muted-foreground">
                {b.ahead} ahead, {b.behind} behind {data.current}
              </span>
            ) : null}
            {!b.current && !b.ahead && !b.behind ? <span className="text-xs text-muted-foreground">same as {data.current}</span> : null}
          </div>
          {remote?.url ? (
            <p className="mt-0.5 text-xs text-muted-foreground">
              {onRemote === null
                ? "not on the remote yet"
                : onRemote === undefined
                  ? ""
                  : onRemote.ahead === 0 && onRemote.behind === 0
                    ? "same as on the remote"
                    : `remote: ${onRemote.ahead} to push, ${onRemote.behind} to pull`}
            </p>
          ) : null}
          <p className="mt-1 truncate text-sm">{b.subject}</p>
          <p className="text-xs text-muted-foreground">
            {b.author} · {when(b.date)} · <code>{b.commit.slice(0, 7)}</code>
          </p>
        </div>
      </div>
      {files ? (
        <div className="mt-3 rounded-md border bg-muted/30 p-2 text-xs">
          {files.length === 0 ? (
            <span className="text-muted-foreground">No changes since it left {data.current}.</span>
          ) : (
            <>
              <div className="mb-1 text-muted-foreground">
                Changed on {b.name} since it left {data.current}:
              </div>
              {files.map((f) => (
                <div key={f.path}>
                  <span className="inline-block w-16 text-muted-foreground">{label[f.status] ?? f.status}</span>
                  <code>{f.path}</code>
                </div>
              ))}
            </>
          )}
        </div>
      ) : null}
      <div className="mt-3 flex flex-wrap gap-2 border-t pt-3">
        {!b.current ? (
          <Button size="sm" onClick={onSwitch}>
            <GitBranch /> Switch to it
          </Button>
        ) : null}
        {!b.current ? (
          <Button size="sm" variant="outline" onClick={compare}>
            <GitCompare /> {files ? "Hide changes" : "Changes"}
          </Button>
        ) : null}
        <Button size="sm" variant="outline" onClick={onMerge} disabled={data.branches.length < 2}>
          <GitMerge /> Merge into…
        </Button>
        {remote?.url && (onRemote === null || (onRemote && onRemote.ahead > 0)) ? (
          <Button size="sm" variant="outline" onClick={push}>
            <CloudUpload /> Push
          </Button>
        ) : null}
        {remote?.url && onRemote && onRemote.behind > 0 ? (
          <Button size="sm" variant="outline" onClick={pull}>
            <CloudDownload /> Pull
          </Button>
        ) : null}
        <Button size="sm" variant="outline" onClick={onReset} disabled={data.branches.length < 2 && !onRemote}>
          <RotateCcw /> Reset to…
        </Button>
        <span className="flex-1" />
        {!b.current && b.name !== data.protected ? (
          <Button size="sm" variant="ghost" className="text-destructive" onClick={() => remove()}>
            <Trash2 /> Delete
          </Button>
        ) : null}
      </div>
    </Card>
  );
}

function NewBranch({ open, onOpenChange, data }: { open: boolean; onOpenChange: (open: boolean) => void; data: GitOverview }) {
  const refreshAll = useRefreshAll();
  const [name, setName] = useState("");
  const [start, setStart] = useState(data.current);
  const [switchNow, setSwitchNow] = useState(true);
  const create = async () => {
    try {
      await api("POST", "/api/git/branches", { name: name.trim(), start });
      if (switchNow) await api("POST", "/api/git/switch", { branch: name.trim() });
      toast.success(switchNow ? `Created ${name}; ai-os now runs it.` : `Created ${name}.`);
      setName("");
      onOpenChange(false);
      refreshAll();
    } catch (e) {
      toast.error((e as Error).message);
    }
  };
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent>
        <DialogTitle>New branch</DialogTitle>
        <DialogDescription>A copy of a branch to change without touching the original.</DialogDescription>
        <Label>
          Name
          <Input value={name} onChange={(e) => setName(e.target.value)} placeholder="try-new-prompts" autoFocus />
          <Hint>Letters, digits, . _ - and at most one /.</Hint>
        </Label>
        <Label>
          From
          <NativeSelect value={start} onChange={(e) => setStart(e.target.value)}>
            {data.branches.map((b) => (
              <option key={b.name} value={b.name}>
                {b.name}
                {b.current ? " (running)" : ""}
              </option>
            ))}
          </NativeSelect>
        </Label>
        <label className="flex items-center gap-2 text-sm">
          <input type="checkbox" checked={switchNow} onChange={(e) => setSwitchNow(e.target.checked)} disabled={!data.clean} /> Switch ai-os to it now
        </label>
        <div className="flex justify-end gap-2">
          <Button variant="outline" onClick={() => onOpenChange(false)}>
            Cancel
          </Button>
          <Button onClick={create} disabled={!name.trim()}>
            Create
          </Button>
        </div>
      </DialogContent>
    </Dialog>
  );
}

const EDIT_LABEL: Record<string, string> = { A: "added", M: "changed", D: "deleted", R: "renamed", "?": "new file" };

function EditList({ files }: { files: { status: string; path: string }[] }) {
  return (
    <div className="max-h-48 overflow-auto rounded-md border bg-muted/30 p-2 text-xs">
      {files.map((f) => (
        <div key={f.path}>
          <span className="inline-block w-16 text-muted-foreground">{EDIT_LABEL[f.status] ?? f.status}</span>
          <code>{f.path}</code>
        </div>
      ))}
    </div>
  );
}

/** What is not committed, not pushed and not pulled yet; only shown when something is. */
function OpenChanges({ data }: { data: GitOverview }) {
  const { data: remote } = useRemote();
  const commits = remote?.url ? Object.entries(remote.commits ?? {}) : [];
  if (data.clean && commits.length === 0) return null;
  return (
    <Card className="mb-3 space-y-3 border-warning/50 p-3 text-sm">
      <div className="font-medium">Open changes</div>
      {data.clean ? null : <Uncommitted data={data} />}
      {commits.map(([branch, open]) => (
        <div key={branch} className="space-y-2">
          {open.to_push.length ? (
            <CommitList
              title={
                remote?.branches[branch] === null
                  ? `Not pushed: ${branch} is not on the remote yet`
                  : `Not pushed from ${branch}: ${remote?.branches[branch]?.ahead ?? open.to_push.length}`
              }
              commits={open.to_push}
            />
          ) : null}
          {open.to_pull.length ? (
            <CommitList title={`Not pulled into ${branch}: ${remote?.branches[branch]?.behind ?? open.to_pull.length} on the remote`} commits={open.to_pull} />
          ) : null}
        </div>
      ))}
      {commits.length ? <Hint>As of the last fetch. Push, Pull and Reset to… are on each branch below.</Hint> : null}
    </Card>
  );
}

function CommitList({ title, commits }: { title: string; commits: GitCommit[] }) {
  const [open, setOpen] = useState<string | null>(null);
  return (
    <div>
      <div className="mb-1 text-xs font-medium">{title}</div>
      <div className="max-h-56 overflow-auto rounded-md border bg-muted/30 p-2 text-xs">
        {commits.map((c) => (
          <div key={c.commit}>
            <button type="button" className="flex w-full gap-2 text-left hover:underline" onClick={() => setOpen(open === c.commit ? null : c.commit)}>
              <code className="text-muted-foreground">{c.commit.slice(0, 7)}</code>
              <span className="min-w-0 flex-1 truncate">{c.subject}</span>
              <span className="shrink-0 text-muted-foreground">
                {c.author} · {when(c.date)}
              </span>
            </button>
            {open === c.commit ? (
              <div className="mb-1 ml-14">
                {c.files.map(([status, path]) => (
                  <div key={path}>
                    <span className="inline-block w-16 text-muted-foreground">{EDIT_LABEL[status] ?? status}</span>
                    <code>{path}</code>
                  </div>
                ))}
              </div>
            ) : null}
          </div>
        ))}
      </div>
    </div>
  );
}

/** Edits made in the repository outside the console: what they are, and committing or discarding them. */
function Uncommitted({ data }: { data: GitOverview }) {
  const refreshAll = useRefreshAll();
  const confirm = useConfirm();
  const [busy, setBusy] = useState(false);
  const settle = async (action: "commit" | "discard") => {
    if (
      action === "discard" &&
      !(await confirm({
        title: "Discard the uncommitted edits?",
        body: "The files go back to how the last commit on " + data.current + " has them; new files are deleted. This cannot be undone.",
        action: "Discard",
        destructive: true,
      }))
    )
      return;
    setBusy(true);
    try {
      await api("POST", "/api/git/uncommitted", { action });
      toast.success(action === "commit" ? `Committed to ${data.current}.` : "Discarded.");
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      setBusy(false);
      refreshAll();
    }
  };
  return (
    <div className="space-y-2">
      <div className="text-xs font-medium">Not committed on {data.current} (edited outside the console)</div>
      <div className="text-xs text-muted-foreground">ai-os runs the committed version; these edits take effect once committed.</div>
      <EditList files={data.uncommitted} />
      <div className="flex flex-wrap gap-2">
        <Button size="sm" disabled={busy} onClick={() => settle("commit")}>
          Commit to {data.current}
        </Button>
        <Button size="sm" variant="ghost" className="text-destructive" disabled={busy} onClick={() => settle("discard")}>
          <Trash2 /> Discard
        </Button>
      </div>
    </div>
  );
}

function SwitchDialog({ branch, data, onClose }: { branch: string; data: GitOverview; onClose: () => void }) {
  const refreshAll = useRefreshAll();
  const [busy, setBusy] = useState(false);
  const go = async (edits: "refuse" | "commit" | "discard" | "carry") => {
    setBusy(true);
    try {
      await api("POST", "/api/git/switch", { branch, edits });
      toast.success(`ai-os now runs ${branch}.`);
      onClose();
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      setBusy(false);
      refreshAll();
    }
  };
  return (
    <Dialog open onOpenChange={(open) => !open && onClose()}>
      <DialogContent>
        <DialogTitle>Switch to {branch}?</DialogTitle>
        <DialogDescription>ai-os runs this branch's agents, skills, connectors and triggers from the next turn.</DialogDescription>
        {data.clean ? null : (
          <div className="space-y-2 text-sm">
            <p>
              There are uncommitted edits on <code>{data.current}</code>. Take them along to <code>{branch}</code> (still uncommitted, to
              commit there), commit them to <code>{data.current}</code> first, or discard them:
            </p>
            <EditList files={data.uncommitted} />
          </div>
        )}
        <div className="flex flex-wrap justify-end gap-2">
          <Button variant="outline" onClick={onClose}>
            Cancel
          </Button>
          {data.clean ? (
            <Button onClick={() => go("refuse")} disabled={busy}>
              <GitBranch /> Switch
            </Button>
          ) : (
            <>
              <Button variant="outline" className="text-destructive" onClick={() => go("discard")} disabled={busy}>
                Discard and switch
              </Button>
              <Button variant="outline" onClick={() => go("commit")} disabled={busy}>
                Commit to {data.current} and switch
              </Button>
              <Button onClick={() => go("carry")} disabled={busy}>
                Take them along to {branch}
              </Button>
            </>
          )}
        </div>
      </DialogContent>
    </Dialog>
  );
}

/** Points a branch at another one, or at the remote's copy of itself: the way out of a branch that went its own way. */
function ResetDialog({ branch, data, onClose }: { branch: string; data: GitOverview; onClose: () => void }) {
  const refreshAll = useRefreshAll();
  const { data: remote } = useRemote();
  const onRemote = remote?.url ? remote.branches[branch] : undefined;
  const targets = [...(onRemote ? [`origin/${branch}`] : []), ...data.branches.filter((b) => b.name !== branch).map((b) => b.name)];
  const [to, setTo] = useState(targets[0] ?? "");
  const [busy, setBusy] = useState(false);
  const running = branch === data.current;
  const lost = to === `origin/${branch}` && onRemote ? onRemote.ahead : null;
  const reset = async () => {
    setBusy(true);
    try {
      if (to.startsWith("origin/")) await api("POST", "/api/git/fetch").catch(() => undefined);
      await api("POST", "/api/git/reset", { branch, to });
      toast.success(`${branch} is now the same as ${to}.`);
      onClose();
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      setBusy(false);
      refreshAll();
    }
  };
  return (
    <Dialog open onOpenChange={(open) => !open && onClose()}>
      <DialogContent>
        <DialogTitle>Reset {branch}</DialogTitle>
        <DialogDescription>Makes {branch} the same as another branch, or as its copy on the remote.</DialogDescription>
        <Label>
          To
          <NativeSelect value={to} onChange={(e) => setTo(e.target.value)}>
            {targets.map((t) => (
              <option key={t} value={t}>
                {t.startsWith("origin/") ? `${t} (on the remote, fetched first)` : t}
              </option>
            ))}
          </NativeSelect>
        </Label>
        <div className="rounded-md border border-destructive/40 bg-destructive/10 p-2 text-xs">
          {lost ? `${lost} commit${lost === 1 ? "" : "s"} only ${branch} has are dropped` : `Commits only ${branch} has are dropped`}, unless another branch holds
          them too (check with Changes, or merge them elsewhere first).
          {running ? " This is the branch ai-os runs: its uncommitted edits are discarded too, and the result applies from the next turn." : ""}
        </div>
        <div className="flex justify-end gap-2">
          <Button variant="outline" onClick={onClose}>
            Cancel
          </Button>
          <Button variant="destructive" onClick={reset} disabled={busy || !to}>
            <RotateCcw /> Reset
          </Button>
        </div>
      </DialogContent>
    </Dialog>
  );
}

function MergeDialog({ source, data, onClose }: { source: string; data: GitOverview; onClose: () => void }) {
  const refreshAll = useRefreshAll();
  const targets = data.branches.filter((b) => b.name !== source);
  const [into, setInto] = useState(targets.find((b) => b.name === data.protected)?.name ?? targets[0]?.name ?? "");
  const [conflicts, setConflicts] = useState<string[] | null>(null);
  const running = into === data.current;
  const merge = async () => {
    try {
      const response = await fetch("/api/git/merge", {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-Aios": "1" },
        body: JSON.stringify({ source, into }),
      });
      if (response.status === 409) return setConflicts((await response.json()).conflicts);
      if (!response.ok) throw new Error(await response.text());
      toast.success(`Merged ${source} into ${into}.${running ? " ai-os runs the result from the next turn." : ""}`);
      onClose();
      refreshAll();
    } catch (e) {
      toast.error((e as Error).message);
    }
  };
  return (
    <Dialog open onOpenChange={(open) => !open && onClose()}>
      <DialogContent>
        <DialogTitle>Merge {source}</DialogTitle>
        <DialogDescription>Brings the changes of {source} into another branch. A conflict is undone, never left half-merged.</DialogDescription>
        <Label>
          Into
          <NativeSelect value={into} onChange={(e) => (setInto(e.target.value), setConflicts(null))}>
            {targets.map((b) => (
              <option key={b.name} value={b.name}>
                {b.name}
                {b.current ? " (running)" : ""}
              </option>
            ))}
          </NativeSelect>
          <Hint>{running ? "This is the branch ai-os runs: the merged configuration applies from the next turn." : "ai-os keeps running " + data.current + "; nothing changes until you switch."}</Hint>
        </Label>
        {conflicts ? (
          <div className="rounded-md border border-destructive/40 bg-destructive/10 p-2 text-xs">
            <div className="font-medium">Not merged: both branches changed the same lines in</div>
            {conflicts.map((f) => (
              <code key={f} className="block">
                {f}
              </code>
            ))}
            <div className="mt-1 text-muted-foreground">Make them agree on one of the branches first (edit, or restore from History), then merge again.</div>
          </div>
        ) : null}
        <div className="flex justify-end gap-2">
          <Button variant="outline" onClick={onClose}>
            Cancel
          </Button>
          <Button onClick={merge} disabled={!into}>
            <GitMerge /> Merge
          </Button>
        </div>
      </DialogContent>
    </Dialog>
  );
}

/** owner/repo of a GitHub address, for links to its settings. */
function githubRepo(url: string): string | null {
  const m = url.match(/github\.com[:/]([^/]+\/[^/.]+?)(\.git)?$/);
  return m ? m[1] : null;
}

/** Azure DevOps takes only RSA SSH keys. */
function azureDevOps(url: string): boolean {
  return /dev\.azure\.com|visualstudio\.com/.test(url);
}

function RemoteCard() {
  const { data: remote, isLoading } = useRemote();
  const refreshAll = useRefreshAll();
  const [editing, setEditing] = useState(false);
  const [url, setUrl] = useState("");
  const [auth, setAuth] = useState<"ssh" | "token">("ssh");
  const [token, setToken] = useState("");
  const [autoPush, setAutoPush] = useState(true);
  const [keyKind, setKeyKind] = useState<"ed25519" | "rsa">("ed25519");
  const [busy, setBusy] = useState(false);
  if (isLoading || !remote) return null;
  const configured = Boolean(remote.url);
  const startEditing = () => {
    setUrl(remote.url);
    setAuth(remote.auth === "token" ? "token" : "ssh");
    setToken("");
    setAutoPush(configured ? remote.auto_push : true);
    setKeyKind(remote.public_key?.startsWith("ssh-rsa ") || azureDevOps(remote.url) ? "rsa" : "ed25519");
    setEditing(true);
  };
  const act = async (label: string, run: () => Promise<unknown>) => {
    setBusy(true);
    try {
      const result = (await run()) as RemoteResult | undefined;
      toast.success(result?.message ? `${label}: ${result.message}` : `${label}: done`);
    } catch (e) {
      toast.error(`${label}: ${(e as Error).message}`);
    } finally {
      setBusy(false);
      refreshAll();
    }
  };
  const save = () =>
    act("Saved", async () => {
      await api("PUT", "/api/git/remote", { url: url.trim(), auth, token: token || null, auto_push: autoPush });
      setEditing(false);
    });
  const repo = githubRepo(editing ? url : remote.url);
  const copy = (text: string) => navigator.clipboard.writeText(text).then(() => toast.success("Copied."));
  return (
    <Card className="mb-3 p-4">
      <div className="flex flex-wrap items-center gap-2">
        <span className="font-medium">Remote</span>
        {configured ? <code className="truncate text-xs text-muted-foreground">{remote.url}</code> : null}
        {configured ? <Badge variant="outline">{remote.auth === "token" ? "GitHub token" : remote.auth === "ssh" ? "SSH key" : "no sign-in"}</Badge> : null}
        {configured && remote.auto_push ? <Badge variant="success">auto-push</Badge> : null}
        <span className="flex-1" />
        {!editing ? (
          <Button size="sm" variant="outline" onClick={startEditing}>
            {configured ? "Edit" : "Set up"}
          </Button>
        ) : null}
      </div>
      {!configured && !editing ? (
        <p className="mt-1 text-sm text-muted-foreground">No remote yet: the configuration exists only on this Mac. Push it to a private repository for an off-site copy.</p>
      ) : null}
      {configured && !editing ? (
        <>
          {remote.last ? (
            <p className={`mt-2 break-words text-xs ${remote.last.ok ? "text-muted-foreground" : "text-destructive"}`}>
              Last {remote.last.action}: {remote.last.ok ? "ok" : "failed"} · {when(remote.last.at)}
              {remote.last.message ? ` · ${remote.last.message}` : ""}
            </p>
          ) : null}
          <div className="mt-3 flex flex-wrap gap-2 border-t pt-3">
            <Button size="sm" variant="outline" disabled={busy} onClick={() => act("Connection", () => api("POST", "/api/git/remote/test"))}>
              <RefreshCw /> Test connection
            </Button>
            <Button size="sm" variant="outline" disabled={busy} onClick={() => act("Fetch", () => api("POST", "/api/git/fetch"))}>
              <CloudDownload /> Fetch
            </Button>
            <Button size="sm" disabled={busy} onClick={() => act("Push", () => api("POST", "/api/git/push", {}))}>
              <CloudUpload /> Push all branches
            </Button>
          </div>
        </>
      ) : null}
      {editing ? (
        <div className="mt-3 space-y-4">
          <Tabs value={auth} onValueChange={(v) => setAuth(v as "ssh" | "token")}>
            <TabsList>
              <TabsTrigger value="ssh">SSH key</TabsTrigger>
              <TabsTrigger value="token">GitHub token</TabsTrigger>
            </TabsList>
          </Tabs>
          <Label>
            Repository address
            <Input
              className="font-mono"
              value={url}
              onChange={(e) => {
                setUrl(e.target.value);
                if (azureDevOps(e.target.value)) setKeyKind("rsa");
              }}
              placeholder={auth === "ssh" ? "git@github.com:owner/ai-os-config.git" : "https://github.com/owner/ai-os-config.git"}
            />
            <Hint>An empty private repository works best: ai-os pushes every branch into it.</Hint>
          </Label>
          {auth === "ssh" ? (
            <div className="space-y-2 text-sm">
              <div className="font-medium">SSH key</div>
              {remote.public_key ? (
                <div className="flex items-start gap-2">
                  <code className="min-w-0 flex-1 break-all rounded-md border bg-muted/40 p-2 text-xs">{remote.public_key}</code>
                  <Button size="icon-sm" variant="outline" onClick={() => copy(remote.public_key!)} aria-label="Copy">
                    <Copy />
                  </Button>
                </div>
              ) : (
                <p className="text-xs text-muted-foreground">No key yet.</p>
              )}
              <div className="flex flex-wrap items-center gap-2">
                <NativeSelect className="w-auto" value={keyKind} onChange={(e) => setKeyKind(e.target.value as "ed25519" | "rsa")} aria-label="Key type">
                  <option value="ed25519">Ed25519 (GitHub, GitLab, Bitbucket)</option>
                  <option value="rsa">RSA 4096 (Azure DevOps)</option>
                </NativeSelect>
                <Button
                  size="sm"
                  variant="outline"
                  onClick={() => act("Key", () => api("POST", "/api/git/remote/key", { kind: keyKind }))}
                  disabled={busy}
                >
                  <KeyRound /> {remote.public_key ? "Make a new key" : "Generate a key"}
                </Button>
                {repo ? (
                  <a className="text-xs underline" href={`https://github.com/${repo}/settings/keys/new`} target="_blank" rel="noreferrer">
                    Add it on GitHub as a deploy key, with write access
                  </a>
                ) : null}
              </div>
              <Hint>
                The private half stays in ai-os, encrypted. A new key replaces the old one, which then has to be removed on the server. Azure DevOps
                takes only RSA keys.
              </Hint>
            </div>
          ) : (
            <Label>
              GitHub token
              <Input type="password" value={token} onChange={(e) => setToken(e.target.value)} placeholder={remote.has_token ? "Set. Leave empty to keep it." : "github_pat_…"} />
              <Hint>
                A fine-grained token for this one repository with <em>Contents: read and write</em>:{" "}
                <a className="underline" href="https://github.com/settings/personal-access-tokens/new" target="_blank" rel="noreferrer">
                  create one
                </a>
                . Stored encrypted, never shown again.
              </Hint>
            </Label>
          )}
          <label className="flex items-center gap-3 text-sm font-medium">
            <Switch checked={autoPush} onCheckedChange={setAutoPush} /> Push every change automatically
          </label>
          <div className="flex flex-wrap gap-2">
            <Button size="sm" onClick={save} disabled={busy || !url.trim()}>
              Save
            </Button>
            <Button size="sm" variant="outline" onClick={() => setEditing(false)}>
              Cancel
            </Button>
            <span className="flex-1" />
            {configured ? (
              <Button size="sm" variant="ghost" className="text-destructive" onClick={() => act("Removed", async () => (await api("DELETE", "/api/git/remote"), setEditing(false)))}>
                Remove remote
              </Button>
            ) : null}
          </div>
        </div>
      ) : null}
    </Card>
  );
}
