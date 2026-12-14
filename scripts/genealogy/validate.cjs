const fs = require('node:fs');
const vm = require('node:vm');
const assert = require('node:assert/strict');

function inspect(file) {
  const script = fs.readFileSync(file, 'utf8');
  new vm.Script(script);
  const marker = 'let selected=';
  assert(script.includes(marker));
  const element = () => ({append(){}, setAttribute(){}});
  const document = {documentElement:{lang:'en'},createElement:element,querySelector:element};
  return vm.runInNewContext(script.slice(0,script.indexOf(marker)) +
    'return JSON.stringify({nodes:nodes.map(n=>n[0]),edges,candidates});})();', {document,URL});
}

const [before,after] = process.argv.slice(2).map(file=>JSON.parse(inspect(file)));
assert.deepEqual(before.edges,after.edges);
const ids = new Set(after.nodes);
assert.equal(ids.size,after.nodes.length);
for (const id of before.nodes) assert(ids.has(id));
for (const [from,to] of after.edges) assert(ids.has(from) && ids.has(to));
for (const c of after.candidates) assert(ids.has(c.child) && (!c.parent || ids.has(c.parent)));
console.log(after.edges.length,'documented edges preserved;',after.candidates.length,'review candidates');
