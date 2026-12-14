import { tr } from "@/i18n/i18n";
import { workflowsConditionsMessages } from "@/i18n/messages/workflows-conditions";

/** Conditions as rows the editor shows, and the expression they stand for. Only
 * expressions the editor wrote itself are read back into rows; anything else stays
 * an expression to edit as text. */

export type Operator = "eq" | "ne" | "contains" | "gt" | "lt" | "ge" | "le" | "empty" | "set";

export const OPERATORS: { value: Operator; needsValue: boolean }[] = [
  { value: "eq", needsValue: true },
  { value: "ne", needsValue: true },
  { value: "contains", needsValue: true },
  { value: "gt", needsValue: true },
  { value: "lt", needsValue: true },
  { value: "ge", needsValue: true },
  { value: "le", needsValue: true },
  { value: "empty", needsValue: false },
  { value: "set", needsValue: false },
];

/** How a comparison reads, in the console's language ("is", "is not", ...). */
export const operatorLabel = (op: Operator): string => tr(workflowsConditionsMessages)(op);

const SYMBOL: Partial<Record<Operator, string>> = { eq: "==", ne: "!=", gt: ">", lt: "<", ge: ">=", le: "<=" };

export interface Row {
  left: string;
  op: Operator;
  /** As typed: a number or true/false is read as such, anything else as text. */
  right: string;
}

export interface Condition {
  join: "and" | "or";
  rows: Row[];
}

const PATH = /^[A-Za-z_][\w]*(?:\.[A-Za-z_]\w*|\[\d+\]|\["[^"]*"\])*$/;

/** A typed value as an expression: a number or true/false as it is, text quoted. */
export function literal(value: string): string {
  const v = value.trim();
  if (/^-?\d+(\.\d+)?$/.test(v) || v === "true" || v === "false") return v;
  return `'${v.replace(/\\/g, "\\\\").replace(/'/g, "\\'")}'`;
}

function unliteral(text: string): string | null {
  const t = text.trim();
  if (/^-?\d+(\.\d+)?$/.test(t) || t === "true" || t === "false") return t;
  const quoted = /^'((?:[^'\\]|\\.)*)'$/.exec(t) ?? /^"((?:[^"\\]|\\.)*)"$/.exec(t);
  return quoted ? quoted[1].replace(/\\(.)/g, "$1") : null;
}

function rowExpression(row: Row): string {
  const left = row.left.trim();
  if (row.op === "empty") return `not ${left}`;
  if (row.op === "set") return left;
  if (row.op === "contains") return `${literal(row.right)} in ${left}`;
  return `${left} ${SYMBOL[row.op]} ${literal(row.right)}`;
}

export function toExpression(condition: Condition): string {
  const rows = condition.rows.filter((r) => r.left.trim());
  if (!rows.length) return "true";
  return rows.map(rowExpression).join(` ${condition.join} `);
}

/** Splits at ` and ` / ` or ` outside quotes. */
function split(expression: string): { parts: string[]; joins: string[] } {
  const parts: string[] = [];
  const joins: string[] = [];
  let quote: string | null = null;
  let start = 0;
  for (let i = 0; i < expression.length; i++) {
    const c = expression[i];
    if (quote) {
      if (c === "\\") i++;
      else if (c === quote) quote = null;
      continue;
    }
    if (c === "'" || c === '"') {
      quote = c;
      continue;
    }
    for (const word of [" and ", " or "]) {
      if (expression.startsWith(word, i)) {
        parts.push(expression.slice(start, i));
        joins.push(word.trim());
        start = i + word.length;
        i += word.length - 1;
        break;
      }
    }
  }
  parts.push(expression.slice(start));
  return { parts, joins };
}

function parseRow(text: string): Row | null {
  const t = text.trim();
  let m = /^not\s+(\S+)$/.exec(t);
  if (m && PATH.test(m[1])) return { left: m[1], op: "empty", right: "" };
  m = /^(.+?)\s+in\s+(\S+)$/.exec(t);
  if (m && PATH.test(m[2])) {
    const value = unliteral(m[1]);
    if (value !== null) return { left: m[2], op: "contains", right: value };
  }
  m = /^(\S+)\s*(==|!=|>=|<=|>|<)\s*(.+)$/.exec(t);
  if (m && PATH.test(m[1])) {
    const value = unliteral(m[3]);
    const op = (Object.entries(SYMBOL).find(([, s]) => s === m![2])?.[0] ?? "eq") as Operator;
    if (value !== null) return { left: m[1], op, right: value };
  }
  if (PATH.test(t) && t !== "true" && t !== "false") return { left: t, op: "set", right: "" };
  return null;
}

/** The rows an expression is made of; null when it is not one the editor wrote. */
export function fromExpression(expression: string | undefined): Condition | null {
  const text = (expression ?? "").trim().replace(/^\{\{\s*([\s\S]*?)\s*\}\}$/, "$1");
  if (!text || text === "true") return { join: "and", rows: [] };
  const { parts, joins } = split(text);
  if (new Set(joins).size > 1) return null;
  const rows = parts.map(parseRow);
  if (rows.some((r) => r === null)) return null;
  return { join: (joins[0] as "and" | "or") ?? "and", rows: rows as Row[] };
}
