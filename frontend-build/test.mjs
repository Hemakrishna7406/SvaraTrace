import { readFileSync } from "node:fs";
import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { createHash } from "node:crypto";
const read = path => readFileSync(new URL(path, import.meta.url), "utf8");
const source = read("./index.template.html");
const output = read("../frontend/index.html");
const css = read("../frontend/boardui.css");
const ids = html => [...html.matchAll(/\bid="([^"]+)"/g)].map(m=>m[1]);
assert.deepEqual(ids(output).sort(),ids(source).sort(),"every original element ID is preserved exactly once");
assert.equal(new Set(ids(output)).size,ids(output).length,"unique DOM IDs");
for(const id of ["hero-open","run-button","signin-submit","history-refresh","document-submit","document-status","voice-import","advisory-analysis","advisory-translation","advisory-prism","advisory-dictate"]) {
  const tag=output.match(new RegExp("<(?:button|a)[^>]+\\bid=\"" + id + "\"[^>]*>"))?.[0];
  assert(tag?.includes("boardui-control"), id+" is a generated BoardUI control");
  if(id.startsWith("advisory-")) assert(tag.includes('aria-pressed="false"') && tag.includes('aria-describedby='));
}
assert.match(output,/class="[^"]*boardui-counter[^"]*"[^>]*id="queue-count"/);
assert.match(output,/class="[^"]*boardui-divider/);
assert.match(output,/lucide lucide-languages/);
assert.match(css,/text-body-medium/);
assert.match(css,/bg-button-primary/);
assert.doesNotMatch(output,/<script[^>]+src="https?:/);
const hash = () => createHash("sha256").update(read("../frontend/index.html")).update(read("../frontend/boardui.css")).update(read("../frontend/dashboard-runtime.js")).digest("hex");
const before = hash();
execFileSync(process.execPath, ["build.mjs"], {cwd:new URL(".",import.meta.url),stdio:"inherit"});
assert.equal(hash(),before,"generated artifacts are reproducible");
console.log("BoardUI generated controls, IDs, accessibility attributes, Lucide source and deterministic build passed.");
