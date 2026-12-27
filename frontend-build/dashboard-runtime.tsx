import React, { useLayoutEffect } from "react";
import { createRoot, type Root } from "react-dom/client";
import { StatCards, type Stat } from "./vendor/boardui/components/application/dashboard/stat-cards";
import { Table, TableBody, TableHeader, TableColumn, TableRow, TableCell } from "./vendor/boardui/components/base/table/table";
import { Button } from "./vendor/boardui/components/base/buttons/button";
import { Select, SelectItem } from "./vendor/boardui/components/base/select/select";
import { Chip } from "./vendor/boardui/components/base/badges/chip";
import { StatusDot } from "./vendor/boardui/components/base/badges/status-dot";
import { Languages, FlaskConical, AudioLines, ClipboardList, Gauge, ShieldCheck, Timer } from "lucide-react";

type RunRow = {key:string; caseId:string; mode:"fixture"|"live"; model:string; time:string; wer:string; entities:string; source:string};
type Summary = {cases:string; categories:string; fixture:string; live:string; historyPartial:boolean};
type Evidence = {wer:string; entities:string; latency:string; fixture:boolean};
const roots = new Map<HTMLElement, Root>();
const stat = (icon:Stat["icon"],label:string,value:string,delta:string):Stat => ({icon,label,value,delta,deltaColor:"neutral"});
function Mounted({host,children,onReady}: {host:HTMLElement;children:React.ReactNode;onReady?:()=>void}) {
  useLayoutEffect(()=>{host.hidden=false;host.dataset.ready="true";onReady?.();},[host,onReady]);
  return <>{children}</>;
}
function mount(id:string, children:React.ReactNode, onReady?:()=>void) {
  const host=document.getElementById(id);
  if(!host)return;
  let root=roots.get(host);
  if(!root){root=createRoot(host);roots.set(host,root);}
  root.render(<Mounted host={host} onReady={onReady}>{children}</Mounted>);
}
function Ledger({rows,busy,inspect}: {rows:RunRow[];busy:boolean;inspect:(key:string)=>void}) {
  return <Table aria-label="Evaluation evidence ledger" size="sm" className="svara-ledger">
    <TableHeader>
      <TableColumn isRowHeader>Case</TableColumn><TableColumn>Mode / model</TableColumn>
      <TableColumn>Completed</TableColumn><TableColumn>WER</TableColumn>
      <TableColumn>Entities</TableColumn><TableColumn>Evidence source</TableColumn><TableColumn>Actions</TableColumn>
    </TableHeader>
    <TableBody items={rows} renderEmptyState={()=> <p className="dashboard-empty">No completed runs. Choose a curated case and run a fixture or a configured model evaluation.</p>}>
      {row=><TableRow id={row.key} textValue={row.caseId}>
        <TableCell><strong className="svara-case-key">{row.caseId}</strong></TableCell>
        <TableCell><div className="run-model-cell"><Chip color={row.mode==="live"?"lime":"yellow"} variant="caption"><StatusDot color={row.mode==="live"?"green":"yellow"} halo={false}/>{row.mode==="live"?"Live API":"Fixture"}</Chip><span>{row.model}</span></div></TableCell>
        <TableCell>{row.time}</TableCell><TableCell>{row.wer}</TableCell><TableCell>{row.entities}</TableCell>
        <TableCell>{row.source}</TableCell>
        <TableCell><Button size="small" variant="secondary" disabled={busy} aria-label={"Inspect "+row.caseId+" "+row.mode+" run"} onClick={()=>inspect(row.key)}>Inspect</Button></TableCell>
      </TableRow>}
    </TableBody>
  </Table>;
}

const bridge = {
  summary(data:Summary) {
    mount("boardui-dashboard-overview",<StatCards variant="plain" stats={[
      stat(FlaskConical,"Curated test cases",data.cases,"Catalog"),
      stat(Languages,"Language categories",data.categories,"Catalog"),
      stat(AudioLines,"Completed live runs",data.live,data.historyPartial?"Known runs":"Saved + session"),
      stat(ClipboardList,"Completed fixtures",data.fixture,data.historyPartial?"Known runs":"Saved + session")
    ]} className="svara-dashboard-kpis"/>);
  },
  history(rows:RunRow[],recent:RunRow[],busy:boolean,scope:string,selectScope:(key:string)=>void,inspect:(key:string)=>void) {
    mount("boardui-recent-runs",<Ledger rows={recent} busy={busy} inspect={inspect}/>);
    mount("boardui-history-table",<Ledger rows={rows} busy={busy} inspect={inspect}/>,()=>document.getElementById("run-history")?.setAttribute("data-boardui-table","ready"));
    mount("boardui-history-scope",<Select aria-label="Filter run history" selectedKey={scope} onSelectionChange={key=>{if(key==="all"||key==="selected")selectScope(String(key));}} size="sm">
      <SelectItem id="all">All cases</SelectItem><SelectItem id="selected">Selected case</SelectItem>
    </Select>,()=>document.getElementById("run-history")?.setAttribute("data-boardui-filter","ready"));
  },
  evidence(data:Evidence|null) {
    const host=document.getElementById("boardui-evidence-metrics");
    if (!data) { if(host){host.hidden=true;delete host.dataset.ready;} return; }
    mount("boardui-evidence-metrics",<StatCards variant="plain" stats={[
      stat(Gauge,"Word error rate",data.wer,"Lexical"),
      stat(ShieldCheck,"Entities matched",data.entities,"Exact checks"),
      stat(Timer,"Measured latency",data.latency,data.fixture?"Fixture only":"Engine report")
    ]} className="svara-evidence-kpis"/>,()=>document.getElementById("result")?.setAttribute("data-boardui-metrics","ready"));
  }
};
(window as any).SvaraTraceDashboard=bridge;
