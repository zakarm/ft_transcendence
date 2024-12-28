// Compares the words of every language with the English ones: the same keys, and the same "{names}" in each text.
import { readdirSync, readFileSync } from 'node:fs';

const folder = new URL('../src/text/', import.meta.url);
const read = (file) => JSON.parse(readFileSync(new URL(file, folder), 'utf8'));
const isPlural = (value) => typeof value === 'object' && 'other' in value;

function flatten(group, path = '') {
  return Object.entries(group).flatMap(([key, value]) =>
    typeof value === 'string' || isPlural(value) ? [[path + key, value]] : flatten(value, `${path}${key}.`),
  );
}

const namesIn = (text) => new Set([...text.matchAll(/\{(\w+)\}/g)].map(([, name]) => name));
const formsOf = (value) => (typeof value === 'string' ? [value] : Object.values(value));

const english = new Map(flatten(read('en.json')));
const problems = [];

for (const file of readdirSync(folder)) {
  const texts = new Map(flatten(read(file)));
  for (const key of english.keys()) if (!texts.has(key)) problems.push(`${file}: "${key}" is missing`);

  for (const [key, value] of texts) {
    if (!english.has(key)) {
      problems.push(`${file}: "${key}" is not in en.json`);
      continue;
    }
    const wanted = new Set(formsOf(english.get(key)).flatMap((text) => [...namesIn(text)]));
    for (const text of formsOf(value)) {
      if (!text.trim()) problems.push(`${file}: "${key}" is empty`);
      for (const name of namesIn(text))
        if (!wanted.has(name)) problems.push(`${file}: "${key}" has an unknown {${name}}`);
      // A plural form may say the number in words, such as "two hits"
      for (const name of wanted)
        if (!namesIn(text).has(name) && !(name === 'count' && isPlural(value)))
          problems.push(`${file}: "${key}" has no {${name}}`);
    }
  }
}

if (problems.length) {
  console.error(problems.join('\n'));
  process.exit(1);
}
console.log(`${english.size} texts are complete in every language.`);
