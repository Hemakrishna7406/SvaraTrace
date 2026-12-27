import React from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { readFileSync, writeFileSync } from "node:fs";
import { Button, ButtonLink } from "./vendor/boardui/components/base/buttons/button";
import { Divider } from "./vendor/boardui/components/base/divider/divider";
import { DashboardFrame, DashboardNavItem } from "./vendor/boardui/components/application/dashboard/workbench-shell";
import { Breadcrumb, BreadcrumbItem } from "./vendor/boardui/components/base/breadcrumb/breadcrumb";
import { Spinner } from "./vendor/boardui/components/base/spinner/spinner";
import { Counter } from "./vendor/boardui/components/base/badges/counter";
import { Activity, ArrowRight, AudioLines, ClipboardCheck, Languages, ShieldCheck, FlaskConical, ChartNoAxesCombined, Download, History, Layers3, LockKeyhole, RefreshCw, PanelsTopLeft, GitCompareArrows, ClipboardList, Boxes } from "lucide-react";
const render = (node: React.ReactNode) => renderToStaticMarkup(node);
let html = readFileSync(new URL("./index.template.html", import.meta.url), "utf8");
const controls: Record<string, React.ComponentType<any> | null> = {
  "run-button": null, "signin-submit": null, "signin-retry": RefreshCw,
  "signout-button": null, "export-button": null, "return-current": History,
  "jump-observation-detail": AudioLines, "jump-comparison-detail": Layers3,
  "history-refresh": RefreshCw, "suite-refresh": RefreshCw,
  "document-submit": null, "document-status": null, "voice-import": null,
  "advisory-analysis": ChartNoAxesCombined, "advisory-translation": Languages,
  "advisory-prism": ShieldCheck, "advisory-dictate": AudioLines,
  "specimen-prev": null, "specimen-next": null, "recent-history-open": History,
  "jump-case": null, "jump-evidence": null, "jump-compare": null, "jump-history": null, "jump-suites": null,
};
const navIcons: Record<string, React.ComponentType<any>> = {"jump-case":FlaskConical,"jump-evidence":AudioLines,"jump-compare":GitCompareArrows,"jump-history":ClipboardList,"jump-suites":Boxes};
const seen = new Set<string>();
function attributes(markup: string): Record<string, any> {
  const result: Record<string, any> = {};
  for (const m of markup.matchAll(/([\w:-]+)(?:="([^"]*)")?/g)) {
    const name = m[1] === "class" ? "className" : m[1];
    result[name] = m[2] === undefined ? true : m[2];
  }
  return result;
}
html = html.replace(/<button\s+([^>]+)>([\s\S]*?)<\/button>/g,(original,raw,inner)=>{
  const props = attributes(raw);
  const id = props.id;
  if (!(id in controls)) return original;
  seen.add(id);
  if (id in navIcons) {
    return render(<DashboardNavItem {...props} icon={navIcons[id]} label={inner} isSelected={id === "jump-case"}/>);
  }
  const oldClass = props.className || "";
  const variant = oldClass.includes("primary-button") ? "primary" : id.startsWith("jump-") && !oldClass.includes("secondary-button") || id === "signout-button" ? "ghost" : "secondary";
  const Icon = controls[id] ?? undefined;
  // The source template is controlled at build time; no user/provider input is rendered here.
  return render(<Button {...props} variant={variant} className={oldClass + " boardui-control"} leadingIcon={Icon}>
    <span className="boardui-label" dangerouslySetInnerHTML={{__html:inner}} />
  </Button>);
});
if (seen.size !== Object.keys(controls).length) throw new Error("Missing BoardUI controls: " + Object.keys(controls).filter(k=>!seen.has(k)).join(", "));
html = html.replace(/<a href="#workspace" id="hero-open" class="primary-button">[\s\S]*?<\/a>/,render(<ButtonLink id="hero-open" href="#workspace" className="primary-button boardui-control" trailingIcon={ArrowRight}>Open workbench</ButtonLink>));
html = html.replace('<span class="count" id="queue-count">—</span>',render(<Counter id="queue-count" className="count boardui-counter">—</Counter>));
html = html.replace('<h2 id="signin-form-heading">Workspace access</h2>',render(<div className="boardui-auth-heading"><span className="boardui-auth-mark"><LockKeyhole size={22} aria-hidden="true"/></span><h2 id="signin-form-heading">Workspace access</h2></div>));
html = html.replace('<form id="signin-form" hidden>',render(<Divider variant="single" align="start" className="boardui-divider">Operator authentication</Divider>)+'<form id="signin-form" hidden>');
html = html.replace('<section class="landing-process" id="how-it-works" aria-labelledby="process-title">','<section class="landing-process" id="how-it-works" aria-labelledby="process-title">'+render(<Divider variant="single" align="start" className="boardui-divider">Evaluation workflow</Divider>));
html = html.replace('<li><span class="process-index">01</span>', '<li>'+render(<span className="process-icon"><FlaskConical size={22} aria-hidden="true"/></span>)+'<span class="process-index">01</span>');
html = html.replace('<li><span class="process-index">02</span>', '<li>'+render(<span className="process-icon"><Activity size={22} aria-hidden="true"/></span>)+'<span class="process-index">02</span>');
html = html.replace('<li><span class="process-index">03</span>', '<li>'+render(<span className="process-icon"><ClipboardCheck size={22} aria-hidden="true"/></span>)+'<span class="process-index">03</span>');
html = html.replace('<link rel="stylesheet" href="/styles.css">','<link rel="stylesheet" href="/boardui.css">\n  <link rel="stylesheet" href="/styles.css">\n  <link rel="stylesheet" href="/product-design.css">');
html = html.replace(/<div class="workspace-breadcrumb" id="workspace-breadcrumb">[\s\S]*?<\/div>/,render(<div className="workspace-breadcrumb" id="workspace-breadcrumb"><Breadcrumb><BreadcrumbItem href="#home" icon={PanelsTopLeft}>SvaraTrace</BreadcrumbItem><BreadcrumbItem current><span id="workspace-breadcrumb-label">Benchmark runner</span></BreadcrumbItem></Breadcrumb></div>));
html = html.replace('<template id="advisory-spinner-template"></template>', '<template id="advisory-spinner-template">'+render(<Spinner size="xs" aria-hidden className="boardui-loading-glyph"/>)+'</template>');
html = html.replace(/<!-- dashboard frame start -->\s*<!-- sidebar start -->([\s\S]*?)<!-- sidebar end -->\s*<!-- content start -->([\s\S]*?)<!-- content end -->\s*<!-- dashboard frame end -->/,(_match,sidebar,content)=>render(<DashboardFrame sidebar={<div dangerouslySetInnerHTML={{__html:sidebar}}/>}><div dangerouslySetInnerHTML={{__html:content}}/></DashboardFrame>));
writeFileSync(new URL("../frontend/index.html", import.meta.url), html);
