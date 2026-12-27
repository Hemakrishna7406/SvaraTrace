// Offline contract test of the actual workspace advisory renderer and request handler.
// Run: node tests/test_advisory_ui.js
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const source = fs.readFileSync(require("node:path").join(__dirname, "../frontend/app.js"), "utf8");
const start = source.indexOf("  const advisoryLabels =");
const end = source.indexOf("  function renderAudio(", start);
assert(start >= 0 && end > start);
class Element {
  constructor(tag, cls, text) { this.tag = tag; this.className = cls; this.textContent = text || ""; this.dataset = {}; this.attrs = {}; this.children = []; this.hidden = false; }
  append(...children) { this.children.push(...children); }
  replaceChildren(...children) { this.children = children; }
  setAttribute(name, value) { this.attrs[name] = value; }
  querySelector(selector) { return this.children.find(child => "." + child.className === selector); }
  closest() { return this.parent; }
}
const element = (...args) => new Element(...args);
const actions = ["analysis", "translation", "prism", "dictate"];
const buttons = Object.fromEntries(actions.map(action => {
  const card = element("div"); const button = element("button"); button.parent = card;
  card.append(element("div", "advisory-state"), element("p", "advisory-hint"), button);
  return [action, button];
}));
const refs = {advisorySection: element("section"), advisoryStatus: element("p"), advisoryResult: element("div"), advisoryButtons: buttons};
const state = {advisoryAvailable: Object.fromEntries(actions.map(a => [a, true])), advisoryRecords:new Map(), advisorySelected:new Map(), advisoryBusy:null};
const sample = id => ({key:id,source:"session",data:{mode:"live",history_saved:true,run_id:id,audio_url:"/audio"}});
let record = sample("a".repeat(32));
let pending, called = [];
const context = vm.createContext({state, refs, session:{required:true,authenticated:true}, workspaceVersion:0, isPreview:false,
  viewedRun:() => record, element, expireSession:()=>{throw Error("unexpected expiry");},
  api:(url,options)=>{called.push(url);assert.equal(options.method,"POST"); return new Promise((resolve,reject)=>{pending={resolve,reject};});}});
vm.runInContext(source.slice(start,end),context);
const render = () => vm.runInContext("renderAdvisory()",context);
const run = action => vm.runInContext("runAdvisory("+JSON.stringify(action)+")",context);
const phase = action => buttons[action].parent.dataset.phase;
const payload = (action,result) => ({run_id:record.data.run_id,action,advisory:true,result});
(async()=>{
  render(); for(const a of actions) assert.equal(phase(a),"ready");
  const analysis = run("analysis"); assert.equal(phase("analysis"),"running"); assert.equal(buttons.analysis.attrs["aria-pressed"],"true"); assert.equal(buttons.prism.disabled,true);
  pending.resolve(payload("analysis",{summary:"Actual analysis",differences:[],possible_causes:[],next_steps:[]}));
  await analysis; assert.equal(phase("analysis"),"success"); assert.equal(refs.advisoryResult.children.length,1);
  const translate = run("translation"); assert.equal(phase("analysis"),"success"); assert.equal(phase("translation"),"running");
  pending.resolve(payload("translation",{status:"unsupported",notes:"Code mixed skipped; no provider call."}));
  await translate; assert.equal(phase("translation"),"skipped"); assert.equal(refs.advisoryResult.children.length,2);
  assert.equal(buttons.analysis.attrs["aria-pressed"],"false");assert.equal(buttons.translation.attrs["aria-pressed"],"true");
  const prism = run("prism"); pending.reject(Error("Invalid provider evidence")); await prism;
  assert.equal(phase("prism"),"error"); assert.equal(refs.advisoryResult.children.length,3);
  const dictate = run("dictate"); pending.resolve(payload("dictate",{status:"degraded",transcript:"abc",text:"abc",usage:{audio_duration_s:2,words:null,llm_input_tokens:null,llm_output_tokens:null}}));
  await dictate; assert.equal(phase("dictate"),"degraded"); assert.equal(refs.advisoryResult.children.length,4);
  const saved = record; record = sample("b".repeat(32));render();assert.equal(refs.advisoryResult.hidden,true);assert.equal(phase("analysis"),"ready");
  record = saved;render();assert.equal(refs.advisoryResult.children.length,4);record = {...sample("c".repeat(32)),source:"history"};render();
  assert.equal(phase("dictate"),"unavailable"); assert.equal(buttons.dictate.disabled,true);assert.match(buttons.dictate.parent.querySelector(".advisory-hint").textContent,/audio/);
  assert.equal(called.length,4);
  console.log("Advisory UI: ready/running/success/skipped/error/degraded, per-run retention and action gating passed");
})().catch(error=>{console.error(error);process.exitCode=1;});
