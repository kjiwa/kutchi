// node --test site/search.test.mjs

import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";

import { fold, search } from "./search.js";

const cases = JSON.parse(readFileSync(new URL("fold-cases.json", import.meta.url), "utf8"));
const GROUPS = ["exact", "close", "meaning"];

const found = (query) => search(cases.index, query).map((group) => group.map(([, id]) => id));

test("spellings of one word fold alike", () => {
  for (const [written, folded] of cases.folds) assert.equal(fold(written), folded, written);
});

for (const { name, query, ...expected } of cases.searches) {
  test(`search: ${name}`, () => {
    const groups = found(query);
    GROUPS.forEach((group, place) => {
      if (group in expected) assert.deepEqual(groups[place], expected[group], `${query}: ${group}`);
    });
  });
}

test("no entry is in two groups", () => {
  for (const { query } of cases.searches) {
    const ids = found(query).flat();
    assert.equal(new Set(ids).size, ids.length, query);
  }
});
