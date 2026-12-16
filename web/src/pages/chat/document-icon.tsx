import { FileSpreadsheet, FileText, Presentation } from "lucide-react";

import { cn } from "@/lib/utils";

import { documentKind } from "./document-files";

const STYLES = {
  pdf: { Icon: FileText, color: "text-muted-foreground" },
  sheet: { Icon: FileSpreadsheet, color: "text-emerald-600" },
  word: { Icon: FileText, color: "text-blue-600" },
  slides: { Icon: Presentation, color: "text-orange-600" },
  text: { Icon: FileText, color: "text-muted-foreground" },
} as const;

/** The icon of a document, by its file name or artifact format, in the colour of
 * the program it belongs to. */
export function DocumentIcon({ of, className }: { of: string; className?: string }) {
  const { Icon, color } = STYLES[documentKind(of)];
  return <Icon className={cn("shrink-0", color, className)} />;
}
