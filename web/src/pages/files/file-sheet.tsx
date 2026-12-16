import { useQuery } from "@tanstack/react-query";
import { Download, History, Loader2, RotateCcw, Sparkles } from "lucide-react";
import { toast } from "sonner";
import { Markdown } from "@/pages/chat/markdown";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { SheetDescription, SheetHeader, SheetTitle } from "@/components/ui/sheet";
import { useT } from "@/i18n/i18n";
import { filesPageMessages } from "@/i18n/messages/files-page";
import { api, type SpaceEntry, type SpaceRow, type SpaceVersion } from "@/lib/api";
import { when } from "@/lib/utils";
import { fileUrl, parentOf, previewKind, sizeOf, spaceApi } from "./space-paths";

/** A file of a space: a preview where one is safe (a page runs sandboxed in its own origin, as an
 * artifact does), who saved it, and its earlier versions with Restore for a writer. */
export function FileSheet({ space, path, onChanged }: { space: SpaceRow; path: string; onChanged: () => void }) {
  const t = useT(filesPageMessages);
  const name = path.split("/").pop() ?? path;
  const src = fileUrl(space.name, path);
  const kind = previewKind(path);
  const entries = useQuery({
    queryKey: ["space-files", space.name, parentOf(path)],
    queryFn: () => api<{ entries: SpaceEntry[] }>("GET", `${spaceApi(space.name)}/files?folder=${encodeURIComponent(parentOf(path))}`),
  });
  const entry = entries.data?.entries.find((e) => e.path === path);
  const versions = useQuery({
    queryKey: ["space-versions", space.name, path],
    queryFn: () => api<{ versions: SpaceVersion[] }>("GET", `${spaceApi(space.name)}/versions?path=${encodeURIComponent(path)}`),
  });
  const text = useQuery({
    queryKey: ["space-text", space.name, path, entry?.updated_at],
    queryFn: async () => {
      const response = await fetch(src, { credentials: "same-origin" });
      if (!response.ok) throw new Error(await response.text());
      return response.text();
    },
    enabled: kind === "text",
  });
  const restore = async (version: SpaceVersion) => {
    try {
      await api("POST", `${spaceApi(space.name)}/restore`, { path, version: version.id });
      toast.success(t("restored"));
      void versions.refetch();
      void text.refetch();
      onChanged();
    } catch (e) {
      toast.error((e as Error).message);
    }
  };

  return (
    <div className="space-y-4 p-4 md:p-6">
      <SheetHeader className="p-0">
        <SheetTitle className="break-all">{name}</SheetTitle>
        <SheetDescription className="flex flex-wrap items-center gap-2">
          <span className="font-mono text-xs">{path}</span>
          {entry ? <span className="text-xs">{`${sizeOf(entry.size)} · ${when(entry.updated_at)}`}</span> : null}
          {entry?.updated_by ? <span className="text-xs">{t("byUser", { name: entry.updated_by })}</span> : null}
          {entry?.source_url ? (
            <a className="text-xs underline" href={entry.source_url} target="_blank" rel="noreferrer noopener">
              {t("openMaster")}
            </a>
          ) : null}
          {entry?.ai_generated ? (
            <Badge variant="outline">
              <Sparkles className="size-3" /> {t("aiGenerated")}
            </Badge>
          ) : null}
        </SheetDescription>
      </SheetHeader>
      <Button asChild variant="outline" size="sm">
        <a href={fileUrl(space.name, path, "&download=1")} download>
          <Download /> {t("download")}
        </a>
      </Button>
      {kind === "picture" ? (
        <img src={src} alt={name} className="mx-auto block max-h-[60vh] w-auto max-w-full rounded-lg border" />
      ) : kind === "page" ? (
        <iframe src={src} title={name} sandbox="allow-scripts allow-popups allow-popups-to-escape-sandbox allow-modals" className="block h-[60vh] w-full rounded-lg border bg-white" />
      ) : kind === "text" ? (
        <div className="max-h-[60vh] overflow-auto rounded-lg border px-4 py-3">
          {text.data === undefined ? (
            <Loader2 className="size-4 animate-spin" />
          ) : /\.(md|markdown)$/i.test(path) ? (
            <Markdown text={text.data} />
          ) : (
            <pre className="text-xs whitespace-pre-wrap">{text.data}</pre>
          )}
        </div>
      ) : (
        <p className="text-sm text-muted-foreground">{t("noPreview")}</p>
      )}
      <div className="space-y-2">
        <div className="flex items-center gap-2 text-sm font-medium">
          <History className="size-4" /> {t("versions")}
        </div>
        {versions.data?.versions.length ? (
          <div className="divide-y rounded-lg border">
            {versions.data.versions.map((v) => (
              <div key={v.id} className="flex items-center gap-3 px-3 py-2 text-sm">
                <span className="flex-1">{when(v.saved_at)}</span>
                <span className="text-xs text-muted-foreground">{sizeOf(v.size)}</span>
                <Button asChild size="icon-sm" variant="ghost" title={t("download")}>
                  <a href={fileUrl(space.name, path, `&version=${v.id}&download=1`)} download>
                    <Download />
                  </a>
                </Button>
                {space.can_write ? (
                  <Button size="sm" variant="outline" onClick={() => void restore(v)}>
                    <RotateCcw /> {t("restore")}
                  </Button>
                ) : null}
              </div>
            ))}
          </div>
        ) : (
          <p className="text-sm text-muted-foreground">{t("noVersions")}</p>
        )}
      </div>
    </div>
  );
}
