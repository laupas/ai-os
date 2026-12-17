import { useQuery, useQueryClient } from "@tanstack/react-query";
import { ChevronRight, File, Folder, Link2, RefreshCw } from "lucide-react";
import { useState } from "react";
import { ErrorBox, Loading } from "@/components/page";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { locale, useT } from "@/i18n/i18n";
import { settingsFoldersMessages } from "@/i18n/messages/settings-folders";
import { api } from "@/lib/api";
import { cn } from "@/lib/utils";

type RootName = "data" | "config" | "storages";

interface DiskRoot {
  name: RootName;
  location: string;
  inside: RootName | null;
  size: number;
  files: number;
  disk_total: number;
  disk_free: number;
}

interface FolderEntry {
  name: string;
  kind: "folder" | "file" | "link";
  size: number;
  files: number;
  modified: string | null;
}

interface FolderListing {
  root: RootName;
  path: string;
  size: number;
  files: number;
  entries: FolderEntry[];
}

const ROOT_LABEL = { data: "rootData", config: "rootConfig", storages: "rootStorages" } as const;
const ROOT_HINT = { data: "rootDataHint", config: "rootConfigHint", storages: "rootStoragesHint" } as const;

/** Bytes in the largest unit that keeps a number of at least 1. */
const sizeOf = (bytes: number) => {
  const units = ["B", "kB", "MB", "GB", "TB"];
  let value = bytes;
  let unit = 0;
  while (value >= 1000 && unit < units.length - 1) {
    value /= 1000;
    unit += 1;
  }
  return `${unit === 0 ? value : value.toFixed(value < 10 ? 1 : 0)} ${units[unit]}`;
};

const day = (iso: string | null) => (iso ? new Date(iso).toLocaleDateString(locale(), { dateStyle: "medium" }) : "");

function Bar({ part, whole, className }: { part: number; whole: number; className?: string }) {
  const share = whole > 0 ? Math.max(part > 0 ? 1 : 0, Math.round((part / whole) * 100)) : 0;
  return (
    <div className={cn("h-1.5 w-full overflow-hidden rounded-full bg-muted", className)}>
      <div className="h-full rounded-full bg-primary/70" style={{ width: `${share}%` }} />
    </div>
  );
}

/** Settings → Folders: the data, config and storages folders with their sizes, and a
 * look into each. Names and sizes only; nothing here opens or changes a file. */
export function FoldersPanel() {
  const t = useT(settingsFoldersMessages);
  const queryClient = useQueryClient();
  const [place, setPlace] = useState<{ root: RootName; path: string }>({ root: "data", path: "" });
  const roots = useQuery({ queryKey: ["disk"], queryFn: () => api<DiskRoot[]>("GET", "/api/disk") });
  const refresh = () => queryClient.invalidateQueries({ queryKey: ["disk"] });
  return (
    <div className="max-w-4xl space-y-4">
      <Card>
        <CardHeader className="flex flex-row items-start justify-between gap-2 space-y-0">
          <div className="space-y-1.5">
            <CardTitle>{t("title")}</CardTitle>
            <CardDescription>{t("description")}</CardDescription>
          </div>
          <Button variant="outline" size="sm" onClick={refresh} disabled={roots.isFetching}>
            <RefreshCw className={cn(roots.isFetching && "animate-spin")} /> {t("refresh")}
          </Button>
        </CardHeader>
        <CardContent>
          {roots.isLoading ? <Loading /> : null}
          {roots.error ? <ErrorBox error={roots.error} /> : null}
          <div className="grid gap-3 sm:grid-cols-3">
            {roots.data?.map((root) => (
              <button
                key={root.name}
                type="button"
                onClick={() => setPlace({ root: root.name, path: "" })}
                className={cn(
                  "space-y-1.5 rounded-lg border p-3 text-left text-sm transition-colors hover:bg-muted/50",
                  place.root === root.name && "border-primary bg-muted/40",
                )}
              >
                <div className="flex items-baseline justify-between gap-2">
                  <span className="font-medium">{t(ROOT_LABEL[root.name])}</span>
                  <span className="tabular-nums">{sizeOf(root.size)}</span>
                </div>
                <div className="text-xs text-muted-foreground">{t(ROOT_HINT[root.name])}</div>
                <code className="block truncate text-xs text-muted-foreground">{root.location}</code>
                <div className="text-xs text-muted-foreground">
                  {t("files", { count: root.files })}
                  {root.inside ? ` · ${t("insideData")}` : null}
                </div>
                <Bar part={root.disk_total - root.disk_free} whole={root.disk_total} />
                <div className="text-xs text-muted-foreground">
                  {t("diskFree", { free: sizeOf(root.disk_free), total: sizeOf(root.disk_total) })}
                </div>
              </button>
            ))}
          </div>
        </CardContent>
      </Card>
      <Explorer root={place.root} path={place.path} open={(path) => setPlace({ root: place.root, path })} />
    </div>
  );
}

function Explorer({ root, path, open }: { root: RootName; path: string; open: (path: string) => void }) {
  const t = useT(settingsFoldersMessages);
  const { data, isLoading, error } = useQuery({
    queryKey: ["disk", root, path],
    queryFn: () => api<FolderListing>("GET", `/api/disk/${root}?path=${encodeURIComponent(path)}`),
  });
  const parts = path ? path.split("/") : [];
  return (
    <Card>
      <CardHeader>
        <nav className="flex flex-wrap items-center gap-1 text-sm" aria-label={t("where")}>
          <button type="button" className="font-medium hover:underline" onClick={() => open("")}>
            {t(ROOT_LABEL[root])}
          </button>
          {parts.map((part, i) => (
            <span key={i} className="flex items-center gap-1">
              <ChevronRight className="size-3.5 text-muted-foreground" />
              <button type="button" className="hover:underline" onClick={() => open(parts.slice(0, i + 1).join("/"))}>
                {part}
              </button>
            </span>
          ))}
          {data ? (
            <span className="ml-auto text-muted-foreground tabular-nums">
              {sizeOf(data.size)} · {t("files", { count: data.files })}
            </span>
          ) : null}
        </nav>
      </CardHeader>
      <CardContent>
        {isLoading ? <Loading /> : null}
        {error ? <ErrorBox error={error} /> : null}
        {data && data.entries.length === 0 ? <p className="text-sm text-muted-foreground">{t("empty")}</p> : null}
        {data && data.entries.length > 0 ? (
          <ul className="divide-y text-sm">
            {data.entries.map((entry) => {
              const Icon = entry.kind === "folder" ? Folder : entry.kind === "link" ? Link2 : File;
              const name =
                entry.kind === "folder" ? (
                  <button type="button" className="truncate text-left hover:underline" onClick={() => open(path ? `${path}/${entry.name}` : entry.name)}>
                    {entry.name}
                  </button>
                ) : (
                  <span className="truncate">{entry.name}</span>
                );
              return (
                <li key={entry.name} className="grid grid-cols-[1.25rem_minmax(0,1fr)_5rem] items-center gap-x-2 py-1.5 sm:grid-cols-[1.25rem_minmax(0,1fr)_8rem_5rem_5rem_7rem]">
                  <Icon className={cn("size-4", entry.kind === "folder" ? "text-primary" : "text-muted-foreground")} />
                  {name}
                  <Bar part={entry.size} whole={data.size} className="hidden sm:block" />
                  <span className="text-right tabular-nums">{entry.kind === "link" ? t("link") : sizeOf(entry.size)}</span>
                  <span className="hidden text-right text-muted-foreground tabular-nums sm:block">
                    {entry.kind === "folder" ? entry.files : ""}
                  </span>
                  <span className="hidden text-right text-muted-foreground sm:block">{day(entry.modified)}</span>
                </li>
              );
            })}
          </ul>
        ) : null}
      </CardContent>
    </Card>
  );
}
