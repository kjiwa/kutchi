// Search over the site's index. No DOM and no fetch, so that Node can test it.

export const GUJARATI = /[\u0a80-\u0aff]/;
const FORMS = /[:,]|(?<=^|\s)(?:athava|અથવા)(?=\s|$)/u;
const ALTERNATIVE = new Set(["athava", "અથવા"]);
const CONSONANTS = "[bcdfghjklmnpqrstvwxyz]";
const ASPIRATE = new RegExp(`(?<=${CONSONANTS})h`, "g");
const NASAL = new RegExp(`[nm](?=${CONSONANTS})`, "g");
// Where a key stands in a headword; the lower rank is listed first.
const WHOLE = 0;
const FORM = 1;
const WORD = 2;
// How close a key is to a query; the lower tier is listed first.
const STARTS = 0;
const WORD_STARTS = 1;
const LOOSE = 2;
const prepared = new WeakMap();

export function fold(text) {
  return text
    .normalize("NFD")
    .replace(/\p{M}/gu, "")
    .toLowerCase()
    .replaceAll("w", "v")
    .replaceAll("ph", "f")
    .replaceAll("ee", "i")
    .replaceAll("oo", "u")
    .replace(/(.)\1+/g, "$1")
    .replace(/[^a-z]/g, "");
}

// An aspirate and a nasal before a consonant are what a writer most often leaves out.
export function loose(folded) {
  return folded.replace(ASPIRATE, "").replace(NASAL, "");
}

function foldScript(text) {
  return text.normalize("NFC").replace(/[^\p{L}\p{M}]/gu, "");
}

export function keys(headword) {
  const forms = headword.split(FORMS);
  const words = headword.split(/[\s:,]+/).filter((word) => !ALTERNATIVE.has(word));
  return [
    ...[headword].map((text) => ({ text, rank: WHOLE })),
    ...forms.map((text) => ({ text, rank: FORM })),
    ...words.map((text) => ({ text, rank: WORD })),
  ];
}

// Each spelling once, at the best rank it has: most headwords are one word, and so their own one form.
function foldedKeys(headword, folder, loosen) {
  const ranks = new Map();
  for (const { text, rank } of keys(headword)) {
    const folded = folder(text);
    if (folded && !ranks.has(folded)) ranks.set(folded, rank);
  }
  return Array.from(ranks, ([folded, rank]) => ({ folded, rank, loose: loosen(folded) }));
}

function wordsOf(text) {
  return text.toLowerCase().match(/[\p{L}\p{M}\p{N}]+/gu) ?? [];
}

// The English of a meaning, with `gap` where it quotes Gujarati script.
function english(meaning, gap = " ") {
  if (typeof meaning === "string") return meaning;
  return meaning
    .filter(([script]) => script === null)
    .map(([, text]) => text)
    .join(gap);
}

// A text as its words, without the "to" or article a meaning or a query may open with.
function bare(text) {
  return wordsOf(text)
    .join(" ")
    .replace(/^(?:(?:to|a|an|the) )+/, "");
}

function prepare(entry) {
  const [, , script, plain, meaning] = entry;
  return {
    entry,
    plain: foldedKeys(plain, fold, loose),
    script: foldedKeys(script, foldScript, (folded) => folded),
    words: new Set(wordsOf(english(meaning))),
    // A part that quotes a word says more than the words around it: the 0 keeps it from matching them alone.
    parts: new Set(english(meaning, " 0 ").split(/[,;.]/).map(bare).filter(Boolean)),
  };
}

function preparedEntries(index) {
  if (!prepared.has(index)) prepared.set(index, index.entries.map(prepare));
  return prepared.get(index);
}

// A short word has too many neighbours one letter away for them to be worth listing.
function allowedEdits(loosened) {
  if (loosened.length < 5) return 0;
  return loosened.length < 8 ? 1 : 2;
}

// The Levenshtein distance, or limit + 1 for any distance over the limit.
function distance(one, other, limit) {
  if (Math.abs(one.length - other.length) > limit) return limit + 1;
  let above = Array.from({ length: other.length + 1 }, (_, at) => at);
  for (let row = 1; row <= one.length; row += 1) {
    const current = [row];
    for (let at = 1; at <= other.length; at += 1) {
      const changed = above[at - 1] + (one[row - 1] === other[at - 1] ? 0 : 1);
      current[at] = Math.min(changed, above[at] + 1, current[at - 1] + 1);
    }
    if (Math.min(...current) > limit) return limit + 1;
    above = current;
  }
  return Math.min(above[other.length], limit + 1);
}

function closeness(key, query) {
  if (key.folded.startsWith(query.folded)) return key.rank === WORD ? WORD_STARTS : STARTS;
  if (key.loose === query.loose) return LOOSE;
  const edits = query.edits && distance(key.loose, query.loose, query.edits);
  return edits && edits <= query.edits ? LOOSE + edits : Infinity;
}

function exactRank(found, query) {
  return Math.min(...found.filter((key) => key.folded === query.folded).map((key) => key.rank));
}

function closeTier(found, query) {
  return Math.min(...found.map((key) => closeness(key, query)));
}

// The entries of each finite rank, by rank and then in the index's order.
function ordered(ranked) {
  return ranked
    .filter(({ rank }) => rank !== Infinity)
    .sort((one, other) => one.rank - other.rank)
    .map(({ item }) => item);
}

function matched(items, field, query) {
  const exact = ordered(items.map((item) => ({ item, rank: exactRank(item[field], query) })));
  const taken = new Set(exact);
  const rest = items.filter((item) => !taken.has(item));
  const close = ordered(rest.map((item) => ({ item, rank: closeTier(item[field], query) })));
  return [exact, close];
}

// A meaning that is just what was asked for is most likely the word wanted, then one that lists it among others.
function meaningRank(parts, whole) {
  if (!parts.has(whole)) return 2;
  return parts.size === 1 ? 0 : 1;
}

function meant(items, query, found) {
  const whole = bare(query);
  const words = wordsOf(whole || query);
  if (!words.length) return [];
  const taken = new Set(found.flat());
  const held = items.filter((item) => !taken.has(item) && words.every((word) => item.words.has(word)));
  return ordered(held.map((item) => ({ item, rank: meaningRank(item.parts, whole) })));
}

function asked(text) {
  const script = GUJARATI.test(text);
  const folded = script ? foldScript(text) : fold(text);
  const loosened = script ? folded : loose(folded);
  return { script, folded, loose: loosened, edits: allowedEdits(loosened) };
}

// The entries found, as three lists: exact spelling, close spelling, found in a meaning.
export function search(index, text) {
  const query = asked(text);
  if (!query.folded) return [[], [], []];
  const items = preparedEntries(index);
  const found = matched(items, query.script ? "script" : "plain", query);
  const inMeaning = query.script ? [] : meant(items, text, found);
  return [...found, inMeaning].map((group) => group.map((item) => item.entry));
}
