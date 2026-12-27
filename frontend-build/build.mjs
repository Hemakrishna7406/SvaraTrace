import { build } from "esbuild";
import { execFileSync } from "node:child_process";
import { fileURLToPath } from "node:url";
import { rmSync } from "node:fs";
const cwd = fileURLToPath(new URL(".", import.meta.url));
try {
 await build({entryPoints:["render.tsx"], bundle:true, platform:"node", format:"esm", packages:"external", jsx:"automatic", alias:{"@":"./vendor/boardui"}, outfile:".render-build.mjs", absWorkingDir:cwd});
 execFileSync(process.execPath, [".render-build.mjs"], {cwd,stdio:"inherit"});
 execFileSync(process.execPath, ["node_modules/@tailwindcss/cli/dist/index.mjs","-i","./boardui-entry.css","-o","../frontend/boardui.css","--minify"], {cwd,stdio:"inherit"});
} finally {rmSync(new URL(".render-build.mjs",import.meta.url),{force:true});}
