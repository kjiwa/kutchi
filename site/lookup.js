// The search page's script. Its markup and its words are the page's own: templates and data attributes.

import { GUJARATI, search } from "./search.js";

// The rows a group shows before it is asked for the rest.
const SHOWN = 10;
const main = document.querySelector("main");
const status = main.querySelector('[role="status"]');

const filled = (text, values) => text.replace(/\{(\w+)\}/g, (_, name) => values[name]);
const counted = (count) => count.toLocaleString("en-US");
// As build.word() has it: the colon printed between two forms stays on the line of the form before it.
const unbroken = (text) => text.replaceAll(" :", "\u00a0:");

function copied(id) {
  return document.getElementById(id).content.cloneNode(true);
}

function fill(element, values) {
  element.textContent = filled(element.textContent, values);
}

function stretch([script, text]) {
  if (script === null) return [text];
  const quoted = copied("quoted");
  for (const span of quoted.querySelectorAll(".book")) fill(span, { script, plain: text });
  return [...quoted.childNodes];
}

function setMeaning(element, meaning) {
  if (!meaning) element.remove();
  else element.replaceChildren(...(typeof meaning === "string" ? [meaning] : meaning.flatMap(stretch)));
}

function setWord(element, script, plain) {
  fill(element.querySelector('[lang="kfr-Latn"]'), { plain: unbroken(plain) });
  const printed = element.querySelector('[lang="kfr"]');
  fill(printed, { script: unbroken(script) });
  // A book that prints its words in Latin letters has no Gujarati script to mark.
  if (!GUJARATI.test(script)) printed.lang = "kfr-Latn";
}

function row(books, [place, id, script, plain, meaning]) {
  const item = copied(script ? "row" : "row-unread").firstElementChild;
  item.querySelector("a").setAttribute("href", `/${books[place].key}/${id}/`);
  if (script) setWord(item.querySelector(".row-word"), script, plain);
  setMeaning(item.querySelector(".row-meaning"), meaning);
  fill(item.querySelector(".row-source"), { source: books[place].name });
  return item;
}

function showAll(list, count, rest) {
  const template = document.getElementById("more");
  const button = copied("more").firstElementChild;
  button.textContent = filled(template.dataset.label, { count: counted(count) });
  button.addEventListener("click", () => {
    const added = rest();
    list.append(...added);
    button.remove();
    added[0].querySelector("a").focus();
  });
  return button;
}

function group(name, books, entries) {
  const section = copied("group").firstElementChild;
  const list = section.querySelector("ol");
  const drawn = (some) => some.map((entry) => row(books, entry));
  fill(section.querySelector("h2"), { name });
  list.append(...drawn(entries.slice(0, SHOWN)));
  if (entries.length > SHOWN) section.append(showAll(list, entries.length, () => drawn(entries.slice(SHOWN))));
  return section;
}

function show(state, sentence, values, ...content) {
  main.dataset.state = state;
  status.textContent = filled(status.dataset[sentence], values);
  main.append(...content);
}

function showResults(query, books, groups) {
  const names = JSON.parse(document.getElementById("group").dataset.names);
  const count = groups.reduce((sum, entries) => sum + entries.length, 0);
  const sections = groups.flatMap((entries, place) => (entries.length ? [group(names[place], books, entries)] : []));
  show("results", count === 1 ? "one" : "many", { count: counted(count), query }, ...sections);
}

function answer(query, index) {
  const groups = search(index, query);
  if (groups.some((entries) => entries.length)) showResults(query, index.books, groups);
  else show("nothing", "nothing", { query }, copied("nothing"));
}

function showFailed(query) {
  const retry = copied("failed");
  retry.querySelector('input[name="q"]').value = query;
  show("failed", "failed", {}, retry);
}

async function fetched() {
  const response = await fetch("/search/index.json");
  if (!response.ok) throw new Error(`${response.status} ${response.url}`);
  return response.json();
}

async function lookUp(query) {
  const skeleton = copied("loading").firstElementChild;
  show("loading", "loading", {}, skeleton);
  const index = await fetched().catch(() => null);
  skeleton.remove();
  if (index) answer(query, index);
  else showFailed(query);
}

function start() {
  const query = new URLSearchParams(location.search).get("q")?.trim() ?? "";
  main.dataset.state = "waiting";
  if (!query) return;
  document.getElementById("q").value = query;
  document.title = `"${query}": ${document.title}`;
  lookUp(query);
}

start();
