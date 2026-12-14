import { Plus, Split, Trash2, Wand2 } from "lucide-react";
import { useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import { Hint, Input, NativeSelect, Textarea } from "@/components/ui/input";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { useT } from "@/i18n/i18n";
import { workflowsAnswerFormatMessages } from "@/i18n/messages/workflows-answer-format";
import { schemaOf } from "./data-paths";

type Mode = "text" | "choice" | "fields" | "json";
type Schema = Record<string, any> | undefined;

const TYPES = [
  ["string", "typeString"],
  ["number", "typeNumber"],
  ["integer", "typeInteger"],
  ["boolean", "typeBoolean"],
  ["array", "typeArray"],
  ["object", "typeObject"],
] as const;

function modeOf(schema: Schema): Mode {
  if (!schema) return "text";
  if (Array.isArray(schema.enum)) return "choice";
  const props = schema.properties as Record<string, Record<string, any>> | undefined;
  if (
    schema.type === "object" &&
    props &&
    Object.keys(schema).every((k) => ["type", "properties", "required"].includes(k)) &&
    Object.values(props).every((p) => Object.keys(p).every((k) => k === "type") && TYPES.some(([type]) => type === p.type))
  )
    return "fields";
  return "json";
}

/** How an agent step answers: free text, one of a few answers, fields, or JSON of
 * a schema; the schema is written from the choice, so nobody has to. */
export function AnswerFormat({
  schema,
  sample,
  onChange,
  onBranch,
}: {
  schema: Schema;
  /** What the step answered in a test or run, to take the fields from. */
  sample: unknown;
  onChange: (schema: Schema) => void;
  /** Adds an If after the step that goes by the answer. */
  onBranch: (choices: string[]) => void;
}) {
  const t = useT(workflowsAnswerFormatMessages);
  const [mode, setMode] = useState<Mode>(modeOf(schema));
  useEffect(() => setMode(modeOf(schema)), [schema]);
  const choices: string[] = Array.isArray(schema?.enum) ? schema!.enum.map(String) : [];
  const fields = Object.entries((schema?.properties ?? {}) as Record<string, { type?: string }>);
  // The choices as typed: an empty line being started is not a choice yet.
  const [choiceText, setChoiceText] = useState(choices.join("\n"));
  useEffect(() => {
    const typed = choiceText.split("\n").map((c) => c.trim()).filter(Boolean);
    if (typed.join("\n") !== choices.join("\n")) setChoiceText(choices.join("\n"));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [choices.join("\n")]);
  const [json, setJson] = useState(schema ? JSON.stringify(schema, null, 2) : "");
  const [problem, setProblem] = useState<string | null>(null);
  useEffect(() => setJson(schema ? JSON.stringify(schema, null, 2) : ""), [schema]);
  const setFields = (entries: [string, { type?: string }][]) =>
    onChange({ type: "object", properties: Object.fromEntries(entries), required: entries.map(([k]) => k) });
  const fromSample = () => {
    const guessed = schemaOf(sample);
    onChange(guessed.type ? guessed : undefined);
  };
  const hasSample = sample !== undefined && sample !== null && typeof sample === "object";
  return (
    <div className="space-y-2">
      <div className="flex items-center justify-between gap-2">
        <span className="text-sm font-medium">{t("answerIs")}</span>
        {hasSample ? (
          <Button type="button" size="sm" variant="ghost" onClick={fromSample} title={t("fromExampleTitle")}>
            <Wand2 /> {t("fromExample")}
          </Button>
        ) : null}
      </div>
      <Tabs
        value={mode}
        onValueChange={(next) => {
          setMode(next as Mode);
          if (next === "text") onChange(undefined);
          if (next === "choice") onChange({ enum: choices.length ? choices : ["yes", "no"] });
          if (next === "fields") setFields(fields.length ? fields : [["result", { type: "string" }]]);
        }}
      >
        <TabsList>
          <TabsTrigger value="text">{t("modeText")}</TabsTrigger>
          <TabsTrigger value="choice">{t("modeChoice")}</TabsTrigger>
          <TabsTrigger value="fields">{t("modeFields")}</TabsTrigger>
          <TabsTrigger value="json">{t("modeJson")}</TabsTrigger>
        </TabsList>
      </Tabs>
      {mode === "text" ? <Hint>{t("textHint")}</Hint> : null}
      {mode === "choice" ? (
        <>
          <Textarea
            rows={3}
            value={choiceText}
            onChange={(e) => {
              setChoiceText(e.target.value);
              onChange({ enum: e.target.value.split("\n").map((c) => c.trim()).filter(Boolean) });
            }}
            placeholder={"test1\ntest2"}
          />
          <Hint>{t("choiceHint")}</Hint>
          {choices.length > 1 ? (
            <Button type="button" size="sm" variant="outline" onClick={() => onBranch(choices)}>
              <Split /> {t("branch")}
            </Button>
          ) : null}
        </>
      ) : null}
      {mode === "fields" ? (
        <div className="space-y-2">
          {fields.map(([name, spec], i) => (
            <div key={i} className="grid grid-cols-[1fr_8rem_auto] gap-2">
              <Input
                value={name}
                onChange={(e) => setFields(fields.map((f, j) => (j === i ? [e.target.value.replace(/[^A-Za-z0-9_]/g, "_"), f[1]] : f)))}
              />
              <NativeSelect value={spec.type ?? "string"} onChange={(e) => setFields(fields.map((f, j) => (j === i ? [f[0], { type: e.target.value }] : f)))}>
                {TYPES.map(([value, label]) => (
                  <option key={value} value={value}>
                    {t(label)}
                  </option>
                ))}
              </NativeSelect>
              <Button type="button" size="icon" variant="ghost" aria-label={t("removeField", { name })} onClick={() => setFields(fields.filter((_, j) => j !== i))}>
                <Trash2 />
              </Button>
            </div>
          ))}
          <Button type="button" size="sm" variant="outline" onClick={() => setFields([...fields, [`field_${fields.length + 1}`, { type: "string" }]])}>
            <Plus /> {t("field")}
          </Button>
          <Hint>{t("fieldsHint")}</Hint>
        </div>
      ) : null}
      {mode === "json" ? (
        <>
          <Textarea
            rows={6}
            className="font-mono text-xs"
            value={json}
            onChange={(e) => setJson(e.target.value)}
            onBlur={() => {
              if (!json.trim()) return onChange(undefined);
              try {
                onChange(JSON.parse(json));
                setProblem(null);
              } catch (e) {
                setProblem((e as Error).message);
              }
            }}
          />
          {problem ? <span className="text-xs text-destructive">{t("notJson", { problem })}</span> : <Hint>{t("jsonHint")}</Hint>}
        </>
      ) : null}
    </div>
  );
}
