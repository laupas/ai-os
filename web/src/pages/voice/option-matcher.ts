// Which of a question's options a spoken answer means. A transcript is rarely the
// option verbatim: "Ja, Carol." for "Carol", "Karol" for a name it has not seen,
// "die zweite" for the second. When it is not clear, the answer is null and the
// question is asked again: guessing would answer for the user.
//
// The words below are those of every console language (de, en, fr, it, pl), written
// as `words()` leaves them: lower case, accents removed ("fünfte" is "funfte", "sì"
// is "si", "piąty" is "piaty"). Articles that double as "one" ("un", "une", "una")
// are left out: they start half of all sentences.

const ORDINALS: string[][] = [
  ["erste", "ersten", "eins", "first", "one", "premier", "premiere", "primo", "prima", "uno", "pierwszy", "pierwsza", "pierwsze", "pierwszego", "jeden", "jedna", "jedynka"],
  ["zweite", "zweiten", "zwei", "second", "two", "deuxieme", "seconde", "deux", "secondo", "seconda", "due", "drugi", "druga", "drugie", "drugiego", "dwa", "dwie", "dwojka"],
  ["dritte", "dritten", "drei", "third", "three", "troisieme", "trois", "terzo", "terza", "tre", "trzeci", "trzecia", "trzecie", "trzeciego", "trzy", "trojka"],
  ["vierte", "vierten", "vier", "fourth", "four", "quatrieme", "quatre", "quarto", "quarta", "quattro", "czwarty", "czwarta", "czwarte", "czwartego", "cztery", "czworka"],
  ["funfte", "funften", "funf", "fifth", "five", "cinquieme", "cinq", "quinto", "quinta", "cinque", "piaty", "piata", "piate", "piatego", "piec", "piatka"],
];
const YES = new Set([
  ...["ja", "genau", "richtig", "korrekt", "jawohl", "gerne"],
  ...["yes", "yeah", "yep", "sure", "correct", "ok", "okay"],
  ...["oui", "ouais", "exactement", "voila", "daccord", "volontiers"],
  ...["si", "esatto", "esattamente", "certo", "giusto", "bene"],
  ...["tak", "dokladnie", "jasne", "zgadza", "pewnie", "dobrze"],
]);
const NO = new Set([
  ...["nein", "falsch"],
  ...["no", "nope", "wrong"],
  ...["non", "faux"],
  ...["sbagliato"],
  ...["nie", "zle"],
]);

function words(text: string): string[] {
  return text
    .toLowerCase()
    .normalize("NFKD")
    .replace(/[̀-ͯ]/g, "")
    .replace(/ł/g, "l") // the one letter of these languages that has no decomposed form
    .replace(/'/g, "") // "d'accord" is one word
    .split(/[^a-z0-9ß]+/)
    .filter(Boolean);
}

/** 1 for equal, towards 0 the more edits it takes. */
function similarity(a: string, b: string): number {
  const d = Array.from({ length: a.length + 1 }, (_, i) => [i, ...Array(b.length).fill(0)]);
  for (let j = 1; j <= b.length; j++) d[0][j] = j;
  for (let i = 1; i <= a.length; i++) {
    for (let j = 1; j <= b.length; j++) {
      d[i][j] = Math.min(d[i - 1][j] + 1, d[i][j - 1] + 1, d[i - 1][j - 1] + (a[i - 1] === b[j - 1] ? 0 : 1));
    }
  }
  return 1 - d[a.length][b.length] / Math.max(a.length, b.length, 1);
}

/** How well the spoken words cover the option's words, 0..1. */
function coverage(spoken: string[], option: string[]): number {
  if (option.length === 0) return 0;
  const best = option.map((w) => Math.max(0, ...spoken.map((s) => similarity(s, w))));
  return best.reduce((a, b) => a + b, 0) / option.length;
}

/** `question` lets a plain yes pick the one option it names: "Meinst du Carol?" "Ja." */
export function matchOption(transcript: string, options: string[], question = ""): string | null {
  const spoken = words(transcript);
  if (spoken.length === 0) return null;

  const ordinal = ORDINALS.findIndex((forms) => spoken.some((w) => forms.includes(w)));
  if (ordinal >= 0 && ordinal < options.length && !options.some((o) => words(o).some((w) => ORDINALS[ordinal].includes(w)))) {
    return options[ordinal];
  }

  const scored = options
    .map((option) => ({ option, score: coverage(spoken, words(option)) }))
    .sort((a, b) => b.score - a.score);
  const [best, second] = scored;
  if (best && best.score >= 0.75 && (!second || best.score - second.score >= 0.15)) return best.option;

  // A bare yes or no, for options that are yes and no in other words.
  const optionWords = options.map(words);
  const sayYes = spoken.some((w) => YES.has(w));
  const sayNo = spoken.some((w) => NO.has(w));
  if (sayYes !== sayNo) {
    const set = sayYes ? YES : NO;
    const hits = options.filter((_, i) => optionWords[i].some((w) => set.has(w)));
    if (hits.length === 1) return hits[0];
    const asked = words(question.split(/[.!?]\s+/).filter((s) => s.trim()).at(-1) ?? ""); // the question itself
    const named = options.filter((_, i) => optionWords[i].length > 0 && optionWords[i].every((w) => asked.includes(w)));
    if (sayYes && named.length === 1) return named[0];
  }
  return null;
}
