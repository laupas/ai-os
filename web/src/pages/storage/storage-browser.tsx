import { useQuery, useQueryClient } from "@tanstack/react-query";
import { ChevronRight, Download, FileText, Folder, FolderPlus, FolderSync, Loader2, MoveRight, Sparkles, Trash2, Upload } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { toast } from "sonner";
import { Page, PageHeader } from "@/components/page";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Sheet, SheetContent } from "@/components/ui/sheet";
import { useT } from "@/i18n/i18n";
import { commonMessages } from "@/i18n/messages/common";
import { storagePageMessages } from "@/i18n/messages/storage-page";
import { api, type StorageEntry, type StorageRow } from "@/lib/api";
import { useConfirm } from "@/lib/confirm";
import { href, setHashParams, useHashParams } from "@/lib/router";
import { cn, when } from "@/lib/utils";
import { FileSheet } from "./file-sheet";
import { PathDialog } from "./path-dialog";
import { fileUrl, joinPath, parentOf, sizeOf, storageApi, uploadFile } from "./storage-paths";

/** One storage: its folders with breadcrumbs, uploads (also by dropping files), new folders, moving and
 * deleting for its writers. `?path=` in the address is the folder shown, or a file to show. */
export function StorageBrowser({
  storage,
  maxFileMb,
  administrator,
  onChanged,
}: {
  storage: StorageRow;
  maxFileMb: number;
  administrator: boolean;
  onChanged: () => void;
}) {
  const t = useT(storagePageMessages);
  const c = useT(commonMessages);
  const confirm = useConfirm();
  const queryClient = useQueryClient();
  const params = useHashParams();
  const asked = params.get("path") ?? "";
  const [folder, setFolder] = useState(asked);
  const [shown, setShown] = useState<string | null>(null);
  const [dialog, setDialog] = useState<{ kind: "folder" } | { kind: "move"; entry: StorageEntry } | null>(null);
  const [uploading, setUploading] = useState<string | null>(null);
  const [dragging, setDragging] = useState(false);
  const input = useRef<HTMLInputElement>(null);
  const key = ["storage-files", storage.name, folder];
  const { data, error, isLoading } = useQuery({
    queryKey: key,
    queryFn: () => api<{ entries: StorageEntry[] }>("GET", `${storageApi(storage.name)}/files?folder=${encodeURIComponent(folder)}`),
    retry: false,
  });
  // A link to a file (an agent's answer gives one) opens its folder with the file shown.
  useEffect(() => {
    if (error && folder) {
      setShown(folder);
      setFolder(parentOf(folder));
    }
  }, [error, folder]);
  const openFolder = (path: string) => {
    setFolder(path);
    setHashParams({ path: path || null });
  };
  const changed = () => {
    void queryClient.invalidateQueries({ queryKey: ["storage-files", storage.name] });
    onChanged();
  };

  const send = async (files: File[]) => {
    let done = 0;
    for (const file of files) {
      if (file.size > maxFileMb * 1024 ** 2) {
        toast.error(`${file.name}: > ${maxFileMb} MB`);
        continue;
      }
      setUploading(file.name);
      try {
        await uploadFile(storage.name, joinPath(folder, file.name), file);
        done += 1;
      } catch (e) {
        toast.error(`${file.name}: ${(e as Error).message}`);
      }
    }
    setUploading(null);
    if (done) toast.success(t("uploaded", { count: done }));
    changed();
  };
  const remove = async (entry: StorageEntry) => {
    const body = entry.folder ? t("deleteFolderBody") : t("deleteFileBody");
    if (!(await confirm({ title: t("deleteFileTitle", { name: entry.name }), body, action: c("delete"), destructive: true }))) return;
    try {
      await api("DELETE", `${storageApi(storage.name)}/file?path=${encodeURIComponent(entry.path)}`);
      changed();
    } catch (e) {
      toast.error((e as Error).message);
    }
  };
  const submitDialog = async (value: string) => {
    if (!dialog) return;
    try {
      if (dialog.kind === "folder") await api("POST", `${storageApi(storage.name)}/folders`, { path: joinPath(folder, value) });
      else await api("POST", `${storageApi(storage.name)}/move`, { path: dialog.entry.path, to: value });
      setDialog(null);
      changed();
    } catch (e) {
      toast.error((e as Error).message);
    }
  };

  const syncNow = async () => {
    try {
      await api("POST", `${storageApi(storage.name)}/sync`);
      toast.success(t("syncStarted"));
      setTimeout(changed, 3000);
    } catch (e) {
      toast.error((e as Error).message);
    }
  };

  const crumbs = folder ? folder.split("/") : [];
  return (
    <Page>
      <PageHeader
        title={storage.name}
        description={storage.description}
        actions={
          storage.sync ? (
            administrator ? (
              <Button variant="outline" onClick={() => void syncNow()} disabled={storage.sync.running}>
                {storage.sync.running ? <Loader2 className="animate-spin" /> : <FolderSync />} {t("syncNow")}
              </Button>
            ) : null
          ) : storage.can_write ? (
            <div className="flex gap-2">
              <Button variant="outline" onClick={() => setDialog({ kind: "folder" })}>
                <FolderPlus /> {t("newFolder")}
              </Button>
              <Button onClick={() => input.current?.click()} disabled={uploading !== null}>
                {uploading ? <Loader2 className="animate-spin" /> : <Upload />} {uploading ? t("uploading", { name: uploading }) : t("upload")}
              </Button>
            </div>
          ) : (
            <Badge variant="secondary">{t("readOnly")}</Badge>
          )
        }
      />
      <input
        ref={input}
        type="file"
        multiple
        hidden
        onChange={(e) => {
          if (e.target.files?.length) void send(Array.from(e.target.files));
          e.target.value = "";
        }}
      />
      {storage.sync ? (
        <div className="space-y-1 rounded-lg border bg-muted/30 p-3 text-sm">
          <div className="flex flex-wrap items-center gap-2">
            <FolderSync className="size-4 text-muted-foreground" />
            <span>{t("syncedFrom", { service: storage.sync.service ?? storage.sync.connector })}</span>
            <a className="min-w-0 truncate text-xs text-muted-foreground underline" href={storage.sync.url} target="_blank" rel="noreferrer noopener">
              {storage.sync.url}
            </a>
          </div>
          <p className="text-xs text-muted-foreground">
            {storage.sync.last_run_at
              ? t("syncLast", { when: when(storage.sync.last_run_at), user: storage.sync.last_user ?? "?", files: storage.sync.files })
              : t("syncNever")}
            {storage.sync.summary ? ` · ${storage.sync.summary}` : ""}
            {storage.sync.triggers.length ? "" : ` · ${t("syncNoTrigger")}`}
          </p>
          {storage.sync.error ? <p className="text-xs text-destructive">{storage.sync.error}</p> : null}
          {storage.sync.problems.length ? (
            <details className="text-xs">
              <summary className="cursor-pointer text-warning">{t("syncProblems", { count: storage.sync.problems.length })}</summary>
              <ul className="mt-1 space-y-0.5 text-muted-foreground">
                {storage.sync.problems.map((p) => (
                  <li key={p}>{p}</li>
                ))}
              </ul>
            </details>
          ) : null}
        </div>
      ) : null}
      <nav className="flex flex-wrap items-center gap-1 text-sm">
        <a className="text-muted-foreground hover:underline" href={href("storage")}>
          {t("allStorages")}
        </a>
        <ChevronRight className="size-3 text-muted-foreground" />
        <button className={cn("hover:underline", crumbs.length ? "text-muted-foreground" : "font-medium")} onClick={() => openFolder("")}>
          {storage.name}
        </button>
        {crumbs.map((part, i) => (
          <span key={i} className="flex items-center gap-1">
            <ChevronRight className="size-3 text-muted-foreground" />
            <button className={cn("hover:underline", i === crumbs.length - 1 ? "font-medium" : "text-muted-foreground")} onClick={() => openFolder(crumbs.slice(0, i + 1).join("/"))}>
              {part}
            </button>
          </span>
        ))}
      </nav>
      <div
        className={cn("rounded-lg border", dragging && "border-primary bg-primary/5")}
        onDragOver={(e) => {
          if (!storage.can_write) return;
          e.preventDefault();
          setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={(e) => {
          e.preventDefault();
          setDragging(false);
          if (storage.can_write && e.dataTransfer.files.length) void send(Array.from(e.dataTransfer.files));
        }}
      >
        {isLoading ? (
          <div className="p-4">
            <Loader2 className="size-4 animate-spin" />
          </div>
        ) : data?.entries.length ? (
          <div className="divide-y">
            {data.entries.map((entry) => (
              <div key={entry.path} className="flex items-center gap-3 px-3 py-2 text-sm">
                {entry.folder ? <Folder className="size-4 shrink-0 text-muted-foreground" /> : <FileText className="size-4 shrink-0 text-muted-foreground" />}
                <button className="min-w-0 flex-1 truncate text-left hover:underline" onClick={() => (entry.folder ? openFolder(entry.path) : setShown(entry.path))}>
                  {entry.name}
                </button>
                {entry.ai_generated ? (
                  <Badge variant="outline" className="hidden sm:inline-flex">
                    <Sparkles className="size-3" /> {t("aiGenerated")}
                  </Badge>
                ) : null}
                <span className="hidden text-xs text-muted-foreground sm:inline">
                  {entry.folder ? when(entry.updated_at) : `${sizeOf(entry.size)} · ${when(entry.updated_at)}`}
                </span>
                {entry.folder ? null : (
                  <Button asChild size="icon-sm" variant="ghost" title={t("download")}>
                    <a href={fileUrl(storage.name, entry.path, "&download=1")} download>
                      <Download />
                    </a>
                  </Button>
                )}
                {storage.can_write ? (
                  <>
                    <Button size="icon-sm" variant="ghost" title={t("move")} aria-label={t("move")} onClick={() => setDialog({ kind: "move", entry })}>
                      <MoveRight />
                    </Button>
                    <Button size="icon-sm" variant="ghost" className="text-destructive" title={c("delete")} aria-label={c("delete")} onClick={() => void remove(entry)}>
                      <Trash2 />
                    </Button>
                  </>
                ) : null}
              </div>
            ))}
          </div>
        ) : (
          <p className="p-4 text-sm text-muted-foreground">{storage.can_write ? `${t("emptyFolder")} ${t("dropHere")}.` : t("emptyFolder")}</p>
        )}
      </div>
      <Sheet open={shown !== null} onOpenChange={(o) => !o && setShown(null)}>
        <SheetContent side="right" className="gap-0 overflow-y-auto p-0 sm:max-w-2xl">
          {shown ? <FileSheet storage={storage} path={shown} onChanged={changed} /> : null}
        </SheetContent>
      </Sheet>
      {dialog ? (
        <PathDialog
          title={dialog.kind === "folder" ? t("newFolder") : t("move")}
          label={dialog.kind === "folder" ? t("folderName") : t("moveTo")}
          initial={dialog.kind === "folder" ? "" : dialog.entry.path}
          action={dialog.kind === "folder" ? t("create") : c("save")}
          onSubmit={(value) => void submitDialog(value)}
          onClose={() => setDialog(null)}
        />
      ) : null}
    </Page>
  );
}
