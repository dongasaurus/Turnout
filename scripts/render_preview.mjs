// Render assets/preview.png: the app icon and sample phone notifications.
//   node scripts/render_preview.mjs
import { writeFileSync } from "node:fs";
import { createRequire } from "node:module";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const require = createRequire(import.meta.url);
const { chromium } = require("playwright");
const root = join(dirname(fileURLToPath(import.meta.url)), "..");
const s = (f) => `file://${join(root, "custom_components/turnout/static", f)}`;

const notes = [
  { badge: "badge_cfa_fire.png", app: "TurnOut CFA", colour: "#D7282F", title: "🔴 CFA: Grass Fire (Going)", body: "Smiths Rd, Invermay<br>4.9 km NE of Home<br>3 resources, Small" },
  { badge: "badge_ses_storm.png", app: "TurnOut VICSES", colour: "#F47B20", title: "🟠 VICSES: Tree Down (Request For Assistance)", body: "Sturt St, Ballarat Central<br>3.0 km S of Home" },
  { badge: "badge_cfa_warning.png", app: "TurnOut Warnings", colour: "#D7282F", title: "⚠️ Watch and Act: Bushfire", body: "Ballarat and surrounds<br>Prepare to leave<br>Includes Home" },
  { badge: "badge_ses_flood.png", app: "TurnOut VICSES", colour: "#F47B20", title: "⏫🟠 VICSES: Flooding now Request For Assistance", body: "Yarrowee River, Sebastopol<br>2.2 km SW of Home<br>was Under Control" },
];

const card = (n) => `
<div class="n"><img class="b" src="${s(n.badge)}"><div class="t">
<div class="app" style="color:${n.colour}">● ${n.app} · now</div>
<div class="h">${n.title}</div><div class="m">${n.body}</div>
<div class="a"><span>VICEMERGENCY</span><span>MAP</span></div></div></div>`;

const html = `<html><head><style>
body{margin:0;font-family:Inter,sans-serif;background:linear-gradient(135deg,#0B2E6F 0 50%,#D7282F 50% 100%);}
.wrap{display:flex;gap:40px;padding:40px;align-items:flex-start}
.left{display:flex;flex-direction:column;align-items:center;gap:16px;color:#fff;width:260px}
.left img{width:220px;filter:drop-shadow(0 8px 18px rgba(0,0,0,.35))}
.left h1{margin:0;font-size:44px;font-weight:800;letter-spacing:-1px}
.left p{margin:0;font-size:15px;text-align:center;opacity:.9}
.phone{width:440px;background:#1f1f24;border-radius:28px;padding:18px;box-shadow:0 12px 30px rgba(0,0,0,.4)}
.n{display:flex;gap:12px;background:#2c2c33;border-radius:18px;padding:14px;margin-bottom:12px;color:#eee}
.b{width:48px;height:48px;flex:none}
.app{font-size:12px;font-weight:600}
.h{font-size:15px;font-weight:700;margin:3px 0}
.m{font-size:13px;color:#c9c9d0;line-height:1.35}
.a{display:flex;gap:22px;margin-top:8px;font-size:12px;font-weight:700;color:#8ab4f8}
</style></head><body><div class="wrap">
<div class="left"><img src="file://${join(root, "assets/turnout_icon_1024.png")}"><h1>TurnOut</h1>
<p>VicEmergency alerts for CFA and VICSES volunteers and their families</p></div>
<div class="phone">${notes.map(card).join("")}</div></div></body></html>`;

const tmp = join(root, "scripts", ".preview.html");
writeFileSync(tmp, html);
const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 820, height: 640 }, deviceScaleFactor: 2 });
await page.goto(`file://${tmp}`);
await page.evaluate(() => document.fonts.ready);
const wrap = await page.$(".wrap");
await wrap.screenshot({ path: join(root, "assets/preview.png") });
await browser.close();
(await import("node:fs")).unlinkSync(tmp);
console.log("Wrote assets/preview.png");
