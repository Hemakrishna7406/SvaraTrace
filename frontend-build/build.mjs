import { build } from "esbuild";
import { execFileSync } from "node:child_process";
import { fileURLToPath } from "node:url";
import { rmSync, readFileSync, writeFileSync } from "node:fs";
import { createHash } from "node:crypto";
const cwd = fileURLToPath(new URL(".", import.meta.url));
try {
 await build({entryPoints:["render.tsx"], bundle:true, platform:"node", format:"esm", packages:"external", jsx:"automatic", alias:{"@":"./vendor/boardui"}, outfile:".render-build.mjs", absWorkingDir:cwd});
 execFileSync(process.execPath, [".render-build.mjs"], {cwd,stdio:"inherit"});
 execFileSync(process.execPath, ["node_modules/@tailwindcss/cli/dist/index.mjs","-i","./boardui-entry.css","-o","../frontend/boardui.css","--minify"], {cwd,stdio:"inherit"});
 await build({entryPoints:["dashboard-runtime.tsx"],bundle:true,platform:"browser",format:"iife",jsx:"automatic",alias:{"@":"./vendor/boardui"},outfile:"../frontend/dashboard-runtime.js",absWorkingDir:cwd,minify:true,legalComments:"eof",define:{"process.env.NODE_ENV":'"production"'}});
 const assets = ["app.js", "dashboard-runtime.js", "styles.css", "boardui.css", "product-design.css"];
 const digest = name => createHash("sha256").update(readFileSync(new URL("../frontend/" + name, import.meta.url))).digest("hex").slice(0,16);
 const target = new URL("../frontend/index.html",import.meta.url);
 let html = readFileSync(target,"utf8");
 const versions = assets.map(name => {
   const version = digest(name);
   const before = '"/' + name + '"';
   if (!html.includes(before)) throw new Error("Missing asset: " + name);
   html = html.replace(before, '"/' + name + '?v=' + version + '"');
   return version;
 });
 const revision = createHash("sha256").update(versions.join(":")).digest("hex").slice(0,16);
 html = html.replace("<head>", '<head>\n  <meta name="svaratrace-build" content="' + revision + '">');
 writeFileSync(target,html);
} finally {rmSync(new URL(".render-build.mjs",import.meta.url),{force:true});}
