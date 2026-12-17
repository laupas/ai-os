import { useQuery, useQueryClient } from "@tanstack/react-query";
import { FolderOpen, Pencil, Plus, Trash2 } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";
import { ErrorBox, Loading, Page, PageHeader } from "@/components/page";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Sheet, SheetContent } from "@/components/ui/sheet";
import { useT } from "@/i18n/i18n";
import { commonMessages } from "@/i18n/messages/common";
import { storagePageMessages } from "@/i18n/messages/storage-page";
import { api, type StorageRow, type StoragesData } from "@/lib/api";
import { useConfirm } from "@/lib/confirm";
import { href } from "@/lib/router";
import { StorageBrowser } from "./storage-browser";
import { StorageForm } from "./storage-form";
import { sizeOf, storageApi } from "./storage-paths";

/** Storages: the folders of files people and agents keep. Everyone sees the storages available to them
 * and changes those they are a writer of; administrators make and set them up. */
export function StoragePage({ storage }: { storage?: string }) {
  const t = useT(storagePageMessages);
  const c = useT(commonMessages);
  const queryClient = useQueryClient();
  const confirm = useConfirm();
  const { data, isLoading, error } = useQuery({ queryKey: ["storages"], queryFn: () => api<StoragesData>("GET", "/api/storages") });
  const [editing, setEditing] = useState<StorageRow | "new" | null>(null);
  if (isLoading) return <Loading />;
  if (error || !data) return <ErrorBox error={error} />;
  const refresh = () => void queryClient.invalidateQueries({ queryKey: ["storages"] });
  const open = storage ? data.storages.find((s) => s.name === storage) : undefined;
  if (open) return <StorageBrowser storage={open} maxFileMb={data.max_file_mb} administrator={data.administrator} onChanged={refresh} />;

  const remove = async (s: StorageRow) => {
    if (!(await confirm({ title: t("deleteStorageTitle", { name: s.name }), body: t("deleteStorageBody"), action: c("delete"), destructive: true }))) return;
    try {
      await api("DELETE", storageApi(s.name));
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
          data.administrator ? (
            <Button onClick={() => setEditing("new")}>
              <Plus /> {t("newStorage")}
            </Button>
          ) : null
        }
      />
      <div className="grid gap-3 md:grid-cols-2">
        {data.storages.length ? (
          data.storages.map((s) => (
            <div key={s.name} className="flex gap-3 rounded-lg border p-3">
              <a href={href("storage", s.name)} className="flex min-w-0 flex-1 gap-3">
                <span className="flex size-9 shrink-0 items-center justify-center rounded-lg bg-muted">
                  <FolderOpen className="size-4" />
                </span>
                <span className="min-w-0 space-y-1">
                  <span className="flex flex-wrap items-center gap-2">
                    <span className="font-medium hover:underline">{s.title}</span>
                    <code className="text-xs text-muted-foreground">{s.name}</code>
                    {s.sync ? (
                      <Badge variant="outline">{t("syncedFrom", { service: s.sync.service ?? s.sync.connector })}</Badge>
                    ) : s.can_write ? null : (
                      <Badge variant="secondary">{t("readOnly")}</Badge>
                    )}
                    {s.sync?.error ? <Badge variant="destructive">{t("syncFailed")}</Badge> : null}
                  </span>
                  {s.description ? <span className="block text-sm text-muted-foreground">{s.description}</span> : null}
                  <span className="block text-xs text-muted-foreground">
                    {s.max_mb ? t("usageOf", { size: sizeOf(s.usage), max: s.max_mb }) : t("usage", { size: sizeOf(s.usage) })}
                    {s.knowledge.length ? ` · ${t("knowledgeReads", { names: s.knowledge.join(", ") })}` : ""}
                  </span>
                </span>
              </a>
              {data.administrator ? (
                <div className="flex shrink-0 items-start gap-1">
                  <Button size="icon" variant="ghost" aria-label={c("edit")} onClick={() => setEditing(s)}>
                    <Pencil />
                  </Button>
                  <Button size="icon" variant="ghost" className="text-destructive" aria-label={t("deleteStorageTitle", { name: s.name })} onClick={() => void remove(s)}>
                    <Trash2 />
                  </Button>
                </div>
              ) : null}
            </div>
          ))
        ) : (
          <p className="text-sm text-muted-foreground">{data.administrator ? t("noStoragesAdmin") : t("noStorages")}</p>
        )}
      </div>
      <Sheet open={editing !== null} onOpenChange={(o) => !o && setEditing(null)}>
        <SheetContent side="right" className="gap-0 overflow-y-auto p-0 sm:max-w-xl">
          {editing !== null ? (
            <StorageForm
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
    </Page>
  );
}
