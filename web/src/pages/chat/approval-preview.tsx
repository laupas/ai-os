import { Maximize2 } from "lucide-react";
import { Fragment, useLayoutEffect, useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogTitle } from "@/components/ui/dialog";
import { useT } from "@/i18n/i18n";
import { approvalPreviewMessages } from "@/i18n/messages/approval-preview";
import type { ApprovalPreview, ApprovalPreviewSection } from "@/lib/api";
import { cn } from "@/lib/utils";
import { Markdown } from "./markdown";

const FORMAT_NAMES: Record<ApprovalPreviewSection["format"], string> = {
  text: "Text",
  markdown: "Markdown",
  html: "HTML",
  json: "JSON",
  yaml: "YAML",
  code: "Code",
  image: "Image",
};

/** What an approval is about: the question, short facts, and each piece of content
 * in full, in its own format. */
export function ApprovalPreviewView({ preview }: { preview: ApprovalPreview }) {
  return (
    <div className="flex min-w-0 flex-col gap-3">
      <p className="text-[15px] font-medium md:text-sm">{preview.title}</p>
      {preview.fields.length ? (
        <dl className="grid grid-cols-[auto_minmax(0,1fr)] gap-x-4 gap-y-1 text-sm">
          {preview.fields.map((f, i) => (
            <Fragment key={i}>
              <dt className="text-muted-foreground">{f.label}</dt>
              <dd className="break-words">{f.value}</dd>
            </Fragment>
          ))}
        </dl>
      ) : null}
      {preview.sections.map((section, i) => (
        <SectionView key={i} section={section} title={preview.title} />
      ))}
    </div>
  );
}

function SectionView({ section, title }: { section: ApprovalPreviewSection; title: string }) {
  const t = useT(approvalPreviewMessages);
  const [expanded, setExpanded] = useState(false);
  const [full, setFull] = useState(false);
  const [source, setSource] = useState(false);
  const [overflows, setOverflows] = useState(false);
  const box = useRef<HTMLDivElement>(null);
  useLayoutEffect(() => {
    const el = box.current;
    if (el && !expanded) setOverflows(el.scrollHeight > el.clientHeight + 4);
  }, [section.body, source, expanded]);
  const name = section.label || FORMAT_NAMES[section.format];
  return (
    <div className="min-w-0 overflow-hidden rounded-lg border bg-background">
      <div className="flex items-center gap-1 border-b bg-muted/40 py-0.5 pl-3 pr-1 text-xs text-muted-foreground">
        <span className="min-w-0 flex-1 truncate font-medium">{name}</span>
        {section.label ? <span className="shrink-0 text-[10px] uppercase">{FORMAT_NAMES[section.format]}</span> : null}
        {section.format === "html" ? (
          <Button size="sm" variant="ghost" className="h-7 px-2 text-xs" onClick={() => setSource(!source)}>
            {source ? t("rendered") : t("source")}
          </Button>
        ) : null}
        <Button size="icon-sm" variant="ghost" title={t("fullScreen")} aria-label={t("fullScreen")} onClick={() => setFull(true)}>
          <Maximize2 />
        </Button>
      </div>
      <div ref={box} className={cn("relative", expanded ? "" : "max-h-80 overflow-hidden")}>
        <SectionBody section={section} source={source} />
        {overflows && !expanded ? (
          <div className="pointer-events-none absolute inset-x-0 bottom-0 h-12 bg-gradient-to-t from-background" />
        ) : null}
      </div>
      {overflows || expanded ? (
        <button
          type="button"
          className="w-full border-t py-1.5 text-xs text-muted-foreground hover:bg-muted/40"
          onClick={() => setExpanded(!expanded)}
        >
          {expanded ? t("showLess") : t("showAll")}
        </button>
      ) : null}
      <Dialog open={full} onOpenChange={setFull}>
        <DialogContent className="flex max-h-[90vh] max-w-[min(72rem,calc(100%-2rem))] flex-col gap-3 sm:max-w-[min(72rem,calc(100%-2rem))]">
          <DialogTitle className="pr-8 text-base">{section.label ? `${title} · ${section.label}` : title}</DialogTitle>
          <div className="min-h-0 flex-1 overflow-auto rounded-lg border bg-background">
            <SectionBody section={section} source={source} tall />
          </div>
        </DialogContent>
      </Dialog>
    </div>
  );
}

function SectionBody({ section, source, tall = false }: { section: ApprovalPreviewSection; source: boolean; tall?: boolean }) {
  const t = useT(approvalPreviewMessages);
  switch (section.format) {
    case "markdown":
      return (
        <div className="p-3">
          <Markdown text={section.body} />
        </div>
      );
    case "text":
      return <div className="whitespace-pre-wrap break-words p-3 text-[15px] md:text-sm">{section.body}</div>;
    case "image":
      return section.body.startsWith("data:image/") ? (
        <img src={section.body} alt={t("image")} className={cn("mx-auto block object-contain p-2", tall ? "max-h-[75vh]" : "max-h-72")} />
      ) : (
        <p className="p-3 text-sm text-muted-foreground">{t("noImage")}</p>
      );
    case "html":
      return source ? <Code text={section.body} /> : <HtmlFrame html={section.body} tall={tall} />;
    default:
      return <Code text={section.body} />;
  }
}

function Code({ text }: { text: string }) {
  return (
    <pre className="overflow-x-auto p-3 font-mono text-xs leading-relaxed">
      <code>{text}</code>
    </pre>
  );
}

/** No scripts (an empty sandbox, so also an origin of its own) and nothing fetched:
 * only inline styles and `data:` images and fonts. The console's own policy holds
 * the frame too; this one only narrows it. */
const OFFLINE = `<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src data:; style-src 'unsafe-inline'; font-src data:">`;

function offline(html: string): string {
  for (const tag of [/<head\b[^>]*>/i, /<html\b[^>]*>/i, /<!doctype[^>]*>/i]) {
    const found = tag.exec(html);
    if (found) {
      const at = found.index + found[0].length;
      return html.slice(0, at) + OFFLINE + html.slice(at);
    }
  }
  return OFFLINE + html;
}

function HtmlFrame({ html, tall }: { html: string; tall: boolean }) {
  const t = useT(approvalPreviewMessages);
  return (
    <div>
      <iframe
        sandbox=""
        srcDoc={offline(html)}
        title={t("rendered")}
        referrerPolicy="no-referrer"
        className={cn("block w-full bg-white", tall ? "h-[75vh]" : "h-72 resize-y")}
      />
      <p className="border-t px-3 py-1 text-[11px] text-muted-foreground">{t("htmlOffline")}</p>
    </div>
  );
}
