import { useQuery, useQueryClient } from "@tanstack/react-query";
import { BookOpen, ExternalLink, FileText, Loader2, Pencil, Plus, RefreshCw, Search, Trash2, TriangleAlert, Upload, X } from "lucide-react";
import { useRef, useState } from "react";
import { toast } from "sonner";
import { AudiencePicker } from "@/components/audience-picker";
import { ErrorBox, Loading, Page, PageHeader } from "@/components/page";
import { RenameButton } from "@/components/rename-button";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { CheckRow } from "@/components/ui/checkbox";
import { Hint, Input, Label, Textarea } from "@/components/ui/input";
import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle } from "@/components/ui/sheet";
import { Switch } from "@/components/ui/switch";
import { useT } from "@/i18n/i18n";
import { commonMessages } from "@/i18n/messages/common";
import { knowledgePageMessages } from "@/i18n/messages/knowledge-page";
import { api, type KnowledgeData, type KnowledgeFile, type KnowledgeHit, type KnowledgeRow, type KnowledgeSource } from "@/lib/api";
import { useConfirm } from "@/lib/confirm";
import { cn, when } from "@/lib/utils";

const STATES = { never: "stateNever", indexing: "stateIndexing", ready: "stateReady", failed: "stateFailed" } as const;
const path = (name: string) => `/api/knowledge/${encodeURIComponent(name)}`;

/** Knowledge collections: what each holds, how far its index is, and who may
 * search it. Administrators only, like the server's routes. */
export function KnowledgePage() {
  const t = useT(knowledgePageMessages);
  const c = useT(commonMessages);
  const queryClient = useQueryClient();
  const confirm = useConfirm();
  const { data, isLoading, error } = useQuery({
    queryKey: ["knowledge"],
    queryFn: () => api<KnowledgeData>("GET", "/api/knowledge"),
    refetchInterval: (q) => (q.state.data?.collections.some((k) => k.indexing) ? 2000 : 10_000),
  });
  const [editing, setEditing] = useState<KnowledgeRow | "new" | null>(null);
  const [files, setFiles] = useState<KnowledgeRow | null>(null);
  const [searching, setSearching] = useState<KnowledgeRow | null>(null);
  if (isLoading) return <Loading />;
  if (error || !data) return <ErrorBox error={error} />;
  const refresh = () => void queryClient.invalidateQueries({ queryKey: ["knowledge"] });

  const reindex = async (k: KnowledgeRow) => {
    try {
      await api("POST", `${path(k.name)}/reindex`);
      toast.success(t("reindexStarted"));
      refresh();
    } catch (e) {
      toast.error((e as Error).message);
    }
  };
  const remove = async (k: KnowledgeRow) => {
    const ok = await confirm({ title: t("deleteTitle", { name: k.name }), body: t("deleteBody"), action: c("delete"), destructive: true });
    if (!ok) return;
    try {
      await api("DELETE", path(k.name));
      refresh();
    } catch (e) {
      toast.error((e as Error).message);
    }
  };

  return (
    <Page>
      <PageHeader
        title={t("title")}
        description={t("description")}
        actions={
          <Button onClick={() => setEditing("new")}>
            <Plus /> {t("newCollection")}
          </Button>
        }
      />
      {data.embedding.available ? null : (
        <div className="flex flex-wrap items-center gap-2 rounded-lg border border-warning/60 bg-warning/5 p-3 text-sm">
          <TriangleAlert className="size-4 shrink-0 text-warning" />
          <span className="flex-1">{t("noModel")}</span>
          <Button size="sm" variant="outline" asChild>
            <a href="#/settings/knowledge">{t("openSettings")}</a>
          </Button>
        </div>
      )}
      <div className="space-y-3">
        {data.collections.length ? (
          data.collections.map((k) => (
            <CollectionRow
              key={k.name}
              row={k}
              onEdit={() => setEditing(k)}
              onFiles={() => setFiles(k)}
              onSearch={() => setSearching(k)}
              onReindex={() => void reindex(k)}
              onDelete={() => void remove(k)}
            />
          ))
        ) : (
          <p className="text-sm text-muted-foreground">{t("noCollections")}</p>
        )}
      </div>
      <Sheet open={editing !== null} onOpenChange={(open) => !open && setEditing(null)}>
        <SheetContent side="right" className="gap-0 overflow-y-auto p-0 sm:max-w-xl">
          {editing !== null ? (
            <CollectionForm
              data={data}
              row={editing === "new" ? null : editing}
              onDone={() => {
                setEditing(null);
                refresh();
              }}
            />
          ) : null}
        </SheetContent>
      </Sheet>
      <Sheet open={files !== null} onOpenChange={(open) => !open && setFiles(null)}>
        <SheetContent side="right" className="gap-0 overflow-y-auto p-0 sm:max-w-xl">
          {files ? <FilesSheet row={files} data={data} onChanged={refresh} /> : null}
        </SheetContent>
      </Sheet>
      <Sheet open={searching !== null} onOpenChange={(open) => !open && setSearching(null)}>
        <SheetContent side="right" className="gap-0 overflow-y-auto p-0 sm:max-w-xl">
          {searching ? <SearchSheet row={searching} /> : null}
        </SheetContent>
      </Sheet>
    </Page>
  );
}

function CollectionRow({
  row: k,
  onEdit,
  onFiles,
  onSearch,
  onReindex,
  onDelete,
}: {
  row: KnowledgeRow;
  onEdit: () => void;
  onFiles: () => void;
  onSearch: () => void;
  onReindex: () => void;
  onDelete: () => void;
}) {
  const t = useT(knowledgePageMessages);
  const c = useT(commonMessages);
  const s = k.status;
  const state = k.indexing ? "indexing" : s.state;
  const uploads = k.sources.some((source) => source.type === "upload");
  return (
    <div className={cn("flex flex-col gap-3 rounded-lg border p-3 sm:flex-row sm:items-start", !k.enabled && "opacity-70")}>
      <span className="flex size-9 shrink-0 items-center justify-center rounded-lg bg-muted">
        <BookOpen className="size-4" />
      </span>
      <div className="min-w-0 flex-1 space-y-1">
        <div className="flex flex-wrap items-center gap-2">
          <span className="font-medium">{k.title}</span>
          <code className="text-xs text-muted-foreground">{k.name}</code>
          <Badge variant={state === "ready" ? "success" : state === "failed" ? "destructive" : "secondary"}>
            {state === "indexing" ? <Loader2 className="size-3 animate-spin" /> : null}
            {t(STATES[state])}
          </Badge>
          {k.enabled ? null : <Badge variant="destructive">{t("off")}</Badge>}
          {s.state !== "never" && !s.model ? <Badge variant="warning">{t("keywordOnly")}</Badge> : null}
          {k.embeds.length ? <Badge variant="outline">{t("embedsCount", { count: k.embeds.length })}</Badge> : null}
        </div>
        <div className="flex flex-wrap gap-1.5">
          {k.agents.map((a) => (
            <Badge key={a} variant="secondary">
              {a}
            </Badge>
          ))}
        </div>
        <p className="text-xs text-muted-foreground">
          {t("counts", { documents: s.documents, chunks: s.chunks })}
          {uploads ? ` · ${t("filesCount", { count: k.files })}` : ""}
          {k.indexing && s.total ? ` · ${t("progress", { processed: s.processed, total: s.total })}` : ""}
          {!k.indexing && s.last_run_at ? ` · ${t("lastRun", { when: when(s.last_run_at), changed: s.changed, seconds: s.duration_seconds ?? 0 })}` : ""}
        </p>
        {s.error ? <p className="text-xs text-destructive">{s.error}</p> : null}
        {s.errors.length ? (
          <details className="text-xs">
            <summary className="cursor-pointer text-warning">{t("errorsCount", { count: s.errors.length })}</summary>
            <ul className="mt-1 space-y-0.5 text-muted-foreground">
              {s.errors.map((e) => (
                <li key={e.document}>
                  <span className="font-mono">{e.document}</span>: {e.error}
                </li>
              ))}
            </ul>
          </details>
        ) : null}
      </div>
      <div className="flex flex-wrap gap-2">
        {uploads ? (
          <Button size="sm" variant="outline" onClick={onFiles}>
            <FileText /> {t("files")}
          </Button>
        ) : null}
        <Button size="sm" variant="outline" onClick={onSearch}>
          <Search /> {t("search")}
        </Button>
        <Button size="sm" variant="outline" onClick={onReindex} disabled={k.indexing}>
          <RefreshCw /> {t("reindex")}
        </Button>
        <Button size="sm" variant="outline" onClick={onEdit}>
          <Pencil /> {c("edit")}
        </Button>
        <Button size="sm" variant="ghost" className="text-destructive" onClick={onDelete} aria-label={t("removeName", { name: k.name })}>
          <Trash2 />
        </Button>
      </div>
    </div>
  );
}

type FolderDraft = { path: string; include: string; link_base: string };

function CollectionForm({ data, row, onDone }: { data: KnowledgeData; row: KnowledgeRow | null; onDone: () => void }) {
  const t = useT(knowledgePageMessages);
  const c = useT(commonMessages);
  const upload = row ? row.sources.find((s) => s.type === "upload") : { type: "upload" as const, link_base: null };
  const [name, setName] = useState("");
  const [title, setTitle] = useState(row?.title ?? "");
  const [description, setDescription] = useState(row?.description ?? "");
  const [enabled, setEnabled] = useState(row?.enabled ?? true);
  const [available, setAvailable] = useState<string[] | null>(row?.available_to ?? null);
  const [agents, setAgents] = useState<Set<string>>(new Set(row?.agents ?? []));
  const [uploads, setUploads] = useState(Boolean(upload));
  const [uploadLink, setUploadLink] = useState(upload?.link_base ?? "");
  const [folders, setFolders] = useState<FolderDraft[]>(
    (row?.sources ?? [])
      .filter((s): s is Extract<KnowledgeSource, { type: "path" }> => s.type === "path")
      .map((s) => ({ path: s.path, include: s.include.join("\n"), link_base: s.link_base ?? "" })),
  );
  const [busy, setBusy] = useState(false);
  const setFolder = (i: number, change: Partial<FolderDraft>) => setFolders((all) => all.map((f, j) => (j === i ? { ...f, ...change } : f)));

  const save = async () => {
    const sources: KnowledgeSource[] = [
      ...(uploads ? [{ type: "upload" as const, link_base: uploadLink.trim() || null }] : []),
      ...folders
        .filter((f) => f.path.trim())
        .map((f) => ({
          type: "path" as const,
          path: f.path.trim(),
          include: f.include.split("\n").map((p) => p.trim()).filter(Boolean),
          link_base: f.link_base.trim() || null,
        })),
    ];
    const body = {
      title: title.trim(),
      description: description.trim(),
      enabled,
      available_to: available && available.length ? available : null,
      agents: [...agents],
      sources,
    };
    setBusy(true);
    try {
      if (row) await api("PUT", path(row.name), body);
      else await api("POST", "/api/knowledge", { ...body, name: name.trim() });
      toast.success(t("saved"));
      onDone();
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
        <SheetTitle className="flex items-center gap-2">
          {row ? row.title : t("newCollection")}
          {row ? <RenameButton kind="knowledge" name={row.name} size="icon" onRenamed={() => onDone()} /> : null}
        </SheetTitle>
        <SheetDescription>{t("formDescription")}</SheetDescription>
      </SheetHeader>
      {row ? null : (
        <Label>
          {c("name")}
          <Input required pattern="[a-z][a-z0-9\-]{0,40}" placeholder={t("namePlaceholder")} value={name} onChange={(e) => setName(e.target.value)} />
          <Hint>{t("nameHint")}</Hint>
        </Label>
      )}
      <Label>
        {t("titleLabel")}
        <Input required value={title} onChange={(e) => setTitle(e.target.value)} placeholder="QMS SOPs" />
      </Label>
      <Label>
        {c("description")}
        <Textarea rows={2} value={description} onChange={(e) => setDescription(e.target.value)} placeholder={t("descriptionPlaceholder")} />
        <Hint>{t("descriptionHint")}</Hint>
      </Label>
      <div className="space-y-1">
        <div className="text-sm font-medium">{t("availableTo")}</div>
        <AudiencePicker value={available} onChange={setAvailable} what={t("audienceWhat")} groups={data.groups} />
        <Hint>{t("availableHint")}</Hint>
      </div>
      <div className="space-y-1">
        <div className="text-sm font-medium">{t("agents")}</div>
        {data.agents.length ? (
          <div className="grid gap-x-4 sm:grid-cols-2">
            {data.agents.map((a) => (
              <CheckRow
                key={a}
                label={a}
                checked={agents.has(a)}
                onChange={(on) =>
                  setAgents((current) => {
                    const next = new Set(current);
                    if (on) next.add(a);
                    else next.delete(a);
                    return next;
                  })
                }
              />
            ))}
          </div>
        ) : (
          <p className="text-sm text-muted-foreground">{t("noAgents")}</p>
        )}
        <Hint>{t("agentsHint")}</Hint>
      </div>
      <fieldset className="space-y-4 rounded-lg border p-4">
        <legend className="px-1 text-sm font-medium">{t("sources")}</legend>
        <div className="space-y-2">
          <label className="flex items-center gap-3 text-sm font-medium">
            <Switch checked={uploads} onCheckedChange={setUploads} />
            {t("uploads")}
          </label>
          {uploads ? (
            <Label>
              {t("linkBase")}
              <Input className="font-mono text-xs" value={uploadLink} onChange={(e) => setUploadLink(e.target.value)} placeholder="https://contoso.sharepoint.com/sites/QMS/Released/" />
              <Hint>{t("linkBaseHint")}</Hint>
            </Label>
          ) : null}
          <Hint className="block">{t("uploadsHint")}</Hint>
        </div>
        {folders.map((f, i) => (
          <div key={i} className="space-y-3 rounded-md border p-3">
            <div className="flex items-end gap-2">
              <Label className="flex-1">
                {t("folder")}
                <Input required className="font-mono text-xs" value={f.path} onChange={(e) => setFolder(i, { path: e.target.value })} placeholder="/mnt/sops" />
              </Label>
              <Button type="button" size="icon" variant="ghost" aria-label={t("removeFolder")} onClick={() => setFolders((all) => all.filter((_, j) => j !== i))}>
                <X />
              </Button>
            </div>
            <Hint className="block">{t("folderHint")}</Hint>
            <Label>
              {t("include")}
              <Textarea rows={2} className="font-mono text-xs md:text-xs" value={f.include} onChange={(e) => setFolder(i, { include: e.target.value })} placeholder={"**/*.pdf\n**/*.docx"} />
              <Hint>{t("includeHint")}</Hint>
            </Label>
            <Label>
              {t("linkBase")}
              <Input className="font-mono text-xs" value={f.link_base} onChange={(e) => setFolder(i, { link_base: e.target.value })} placeholder="https://contoso.sharepoint.com/sites/QMS/Released/" />
            </Label>
          </div>
        ))}
        <Button type="button" size="sm" variant="outline" onClick={() => setFolders((all) => [...all, { path: "", include: "", link_base: "" }])}>
          <Plus /> {t("addFolder")}
        </Button>
      </fieldset>
      <label className="flex h-9 items-center gap-3 text-sm font-medium">
        <Switch checked={enabled} onCheckedChange={setEnabled} />
        {c("enabled")}
      </label>
      <Button type="submit" disabled={busy}>
        {c("save")}
      </Button>
    </form>
  );
}

function FilesSheet({ row, data, onChanged }: { row: KnowledgeRow; data: KnowledgeData; onChanged: () => void }) {
  const t = useT(knowledgePageMessages);
  const c = useT(commonMessages);
  const confirm = useConfirm();
  const queryClient = useQueryClient();
  const input = useRef<HTMLInputElement>(null);
  const [uploading, setUploading] = useState<string | null>(null);
  const key = ["knowledge-files", row.name];
  const { data: listing } = useQuery({ queryKey: key, queryFn: () => api<{ files: KnowledgeFile[] }>("GET", `${path(row.name)}/files`) });
  const changed = () => {
    void queryClient.invalidateQueries({ queryKey: key });
    onChanged();
  };

  const send = async (files: FileList) => {
    let done = 0;
    for (const file of Array.from(files)) {
      setUploading(file.name);
      const response = await fetch(`${path(row.name)}/files?name=${encodeURIComponent(file.name)}`, {
        method: "POST",
        headers: { "X-Aios": "1", "Content-Type": "application/octet-stream" },
        body: file,
      });
      if (response.ok) done += 1;
      else toast.error(`${file.name}: ${(await response.text()) || response.status}`);
    }
    setUploading(null);
    if (done) toast.success(t("uploaded", { count: done }));
    changed();
  };
  const remove = async (name: string) => {
    if (!(await confirm({ title: t("deleteFile", { name }), body: t("deleteFileBody"), action: c("delete"), destructive: true }))) return;
    try {
      await api("DELETE", `${path(row.name)}/files/${encodeURIComponent(name)}`);
      changed();
    } catch (e) {
      toast.error((e as Error).message);
    }
  };

  return (
    <div className="space-y-4 p-4 md:p-6">
      <SheetHeader className="p-0">
        <SheetTitle>{t("filesTitle", { name: row.title })}</SheetTitle>
        <SheetDescription>{t("filesDescription", { kinds: data.extensions.join(", "), mb: data.max_file_mb })}</SheetDescription>
      </SheetHeader>
      <input
        ref={input}
        type="file"
        multiple
        hidden
        accept={data.extensions.join(",")}
        onChange={(e) => {
          if (e.target.files?.length) void send(e.target.files);
          e.target.value = "";
        }}
      />
      <Button onClick={() => input.current?.click()} disabled={uploading !== null}>
        {uploading ? <Loader2 className="animate-spin" /> : <Upload />} {uploading ? t("uploading", { name: uploading }) : t("upload")}
      </Button>
      {listing?.files.length ? (
        <div className="divide-y rounded-lg border">
          {listing.files.map((f) => (
            <div key={f.name} className="flex items-center gap-3 px-3 py-2 text-sm">
              <FileText className="size-4 shrink-0 text-muted-foreground" />
              <a className="min-w-0 flex-1 truncate hover:underline" href={`${path(row.name)}/files/${encodeURIComponent(f.name)}`}>
                {f.name}
              </a>
              <span className="text-xs text-muted-foreground">
                {f.size >= 1_000_000 ? `${(f.size / 1_000_000).toFixed(1)} MB` : `${Math.max(1, Math.round(f.size / 1000))} KB`} · {when(f.modified_at)}
              </span>
              <Button size="icon" variant="ghost" className="text-destructive" aria-label={t("deleteFile", { name: f.name })} onClick={() => void remove(f.name)}>
                <Trash2 />
              </Button>
            </div>
          ))}
        </div>
      ) : (
        <p className="text-sm text-muted-foreground">{t("noFiles")}</p>
      )}
    </div>
  );
}

function SearchSheet({ row }: { row: KnowledgeRow }) {
  const t = useT(knowledgePageMessages);
  const [query, setQuery] = useState("");
  const [result, setResult] = useState<{ keyword_only: string | null; reranked: boolean; rerank_error: string | null; hits: KnowledgeHit[] } | null>(null);
  const [busy, setBusy] = useState(false);
  const run = async () => {
    if (!query.trim()) return;
    setBusy(true);
    try {
      setResult(await api("GET", `${path(row.name)}/search?q=${encodeURIComponent(query.trim())}`));
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      setBusy(false);
    }
  };
  return (
    <div className="space-y-4 p-4 md:p-6">
      <SheetHeader className="p-0">
        <SheetTitle>{t("searchTitle", { name: row.title })}</SheetTitle>
        <SheetDescription>{t("searchDescription")}</SheetDescription>
      </SheetHeader>
      <form
        className="flex gap-2"
        onSubmit={(e) => {
          e.preventDefault();
          void run();
        }}
      >
        <Input autoFocus value={query} onChange={(e) => setQuery(e.target.value)} placeholder={t("searchPlaceholder")} />
        <Button type="submit" disabled={busy}>
          {busy ? <Loader2 className="animate-spin" /> : <Search />} {t("search")}
        </Button>
      </form>
      {result?.keyword_only ? <p className="text-xs text-warning">{result.keyword_only}</p> : null}
      {result?.reranked ? <p className="text-xs text-muted-foreground">{t("reranked")}</p> : null}
      {result?.rerank_error ? <p className="text-xs text-warning">{t("rerankFailed", { error: result.rerank_error })}</p> : null}
      {result ? (
        result.hits.length ? (
          <div className="space-y-3">
            {result.hits.map((h, i) => (
              <div key={i} className="space-y-1 rounded-lg border p-3">
                <div className="flex flex-wrap items-center gap-2 text-sm">
                  <span className="font-medium">{h.name}</span>
                  {h.page !== null ? <Badge variant="outline">{t("page", { page: h.page })}</Badge> : null}
                  {h.section ? <Badge variant="outline">{h.section}</Badge> : null}
                  {h.by_keyword ? <Badge variant="secondary">{t("byKeyword")}</Badge> : null}
                  {h.by_meaning ? <Badge variant="secondary">{t("byMeaning")}</Badge> : null}
                  {h.link ? (
                    <a className="ml-auto inline-flex items-center gap-1 text-xs hover:underline" href={h.link} target="_blank" rel="noreferrer noopener">
                      <ExternalLink className="size-3" /> {t("open")}
                    </a>
                  ) : null}
                </div>
                <p className="line-clamp-6 text-xs whitespace-pre-wrap text-muted-foreground">{h.text}</p>
              </div>
            ))}
          </div>
        ) : (
          <p className="text-sm text-muted-foreground">{t("noHits")}</p>
        )
      ) : null}
    </div>
  );
}
