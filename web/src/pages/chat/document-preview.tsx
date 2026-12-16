import { useQuery } from "@tanstack/react-query";
import { Loader2 } from "lucide-react";
import { useState } from "react";

import { useT } from "@/i18n/i18n";
import { chatMessageViewsMessages } from "@/i18n/messages/chat-message-views";
import { api, type DocumentPreview } from "@/lib/api";
import { cn } from "@/lib/utils";

import { Markdown } from "./markdown";

/** Column letters as Excel names them: A … Z, AA, AB, … */
function column(index: number): string {
  let name = "";
  for (let n = index + 1; n > 0; n = Math.floor((n - 1) / 26)) name = String.fromCharCode(65 + ((n - 1) % 26)) + name;
  return name;
}

/** The preview of a document in its card: a workbook or CSV as tables (one tab per
 * sheet), a Word or PowerPoint file as its outline, a text file as itself. Data
 * only, read by the server, so nothing in the file runs here. */
export function DocumentPreviewView({ id }: { id: string }) {
  const t = useT(chatMessageViewsMessages);
  const { data, error } = useQuery({
    queryKey: ["artifact-preview", id],
    queryFn: () => api<DocumentPreview>("GET", `/api/artifacts/${encodeURIComponent(id)}/preview`),
    staleTime: Infinity,
  });
  if (error) return <div className="border-t px-4 py-3 text-sm text-destructive">{(error as Error).message}</div>;
  if (!data) return <div className="border-t px-4 py-3"><Loader2 className="size-4 animate-spin" /></div>;
  if (data.kind === "sheets") return <Sheets preview={data} />;
  if (data.kind === "none") return <div className="border-t px-4 py-3 text-sm text-muted-foreground">{t("noPreview")}</div>;
  return (
    <div className="max-h-[70vh] overflow-auto border-t px-4 py-3">
      {data.kind === "markdown" ? <Markdown text={data.text} /> : <pre className="whitespace-pre-wrap break-words font-mono text-xs">{data.text}</pre>}
    </div>
  );
}

function Sheets({ preview }: { preview: DocumentPreview }) {
  const t = useT(chatMessageViewsMessages);
  const [current, setCurrent] = useState(0);
  const sheet = preview.sheets[Math.min(current, preview.sheets.length - 1)];
  if (!sheet) return <div className="border-t px-4 py-3 text-sm text-muted-foreground">{t("emptySheet")}</div>;
  const width = Math.max(0, ...sheet.rows.map((r) => r.length));
  return (
    <div className="border-t">
      {preview.sheets.length > 1 ? (
        <div className="flex gap-1 overflow-x-auto border-b bg-muted/20 px-2 py-1">
          {preview.sheets.map((s, i) => (
            <button
              key={`${s.name}-${i}`}
              type="button"
              onClick={() => setCurrent(i)}
              className={cn("shrink-0 rounded-md px-2 py-1 text-xs", i === current ? "bg-background font-medium shadow-sm" : "text-muted-foreground hover:text-foreground")}
            >
              {s.name}
            </button>
          ))}
        </div>
      ) : null}
      {sheet.rows.length === 0 ? (
        <div className="px-4 py-3 text-sm text-muted-foreground">{t("emptySheet")}</div>
      ) : (
        <div className="max-h-[60vh] overflow-auto">
          <table className="border-collapse text-xs">
            <thead className="sticky top-0 bg-muted">
              <tr>
                <th className="border px-2 py-1 font-normal text-muted-foreground" />
                {Array.from({ length: width }, (_, c) => (
                  <th key={c} className="border px-2 py-1 font-normal text-muted-foreground">{column(c)}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {sheet.rows.map((row, r) => (
                <tr key={r}>
                  <td className="border bg-muted/40 px-2 py-1 text-right text-muted-foreground">{r + 1}</td>
                  {Array.from({ length: width }, (_, c) => (
                    <td key={c} className={cn("max-w-64 truncate border px-2 py-1", /^-?[\d.,]+$/.test(row[c] ?? "") && "text-right tabular-nums")} title={row[c] ?? ""}>
                      {row[c] ?? ""}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {sheet.more_rows || sheet.more_columns ? <div className="border-t px-3 py-1.5 text-[11px] text-muted-foreground">{t("previewCut")}</div> : null}
    </div>
  );
}
