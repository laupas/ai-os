import { Badge } from "@/components/ui/badge";
import { Hint, Input, Label } from "@/components/ui/input";
import { useT } from "@/i18n/i18n";
import { variableFieldInputMessages } from "@/i18n/messages/variable-field-input";
import type { VariableFieldRow } from "@/lib/api";

// Message keys of where a value comes from.
const SOURCE: Record<string, "sourceVariable" | "sourceEnvironment" | "sourceDefault"> = {
  variable: "sourceVariable",
  environment: "sourceEnvironment",
  default: "sourceDefault",
};

/** One value a channel or a code connector needs: where it comes from now, and a
 * field to type a new one. A secret one is never shown; empty keeps what is set. */
export function VariableFieldInput({ field: f, value, onChange }: { field: VariableFieldRow; value: string; onChange: (v: string) => void }) {
  const t = useT(variableFieldInputMessages);
  const placeholder =
    f.secret && f.source === "variable"
      ? t("secretSet")
      : f.source === "environment"
        ? f.secret
          ? t("secretEnv")
          : (f.value ?? "")
        : f.source === "default"
          ? (f.value ?? f.placeholder)
          : f.placeholder;
  return (
    <Label>
      <span className="flex items-center gap-2">
        {f.label}
        <code className="text-xs font-normal text-muted-foreground">{f.variable}</code>
        {f.source ? (
          <Badge variant={f.source === "environment" ? "warning" : f.source === "variable" ? "success" : "secondary"}>{SOURCE[f.source] ? t(SOURCE[f.source]) : f.source}</Badge>
        ) : f.required ? (
          <Badge variant="destructive">{t("notSet")}</Badge>
        ) : null}
      </span>
      <Input
        type={f.secret ? "password" : "text"}
        autoComplete="off"
        spellCheck={false}
        className="font-mono"
        placeholder={placeholder}
        value={value}
        onChange={(e) => onChange(e.target.value)}
      />
      {f.hint ? <Hint>{f.hint}</Hint> : null}
    </Label>
  );
}
