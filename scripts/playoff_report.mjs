// Prints every number the Playoff Race tab shows, plus the key DATA.playoffs.copy.for must equal.
// Use it to write DATA.playoffs.copy:  node scripts/playoff_report.mjs
import { readFileSync } from "node:fs";
import vm from "node:vm";

const html = readFileSync(new URL("../index.html", import.meta.url), "utf8");
const scripts = [...html.matchAll(/<script(?:\s[^>]*)?>([\s\S]*?)<\/script>/g)].map(m => m[1]);
const ctx = vm.createContext({ console, module: { exports: {} } });
for (const s of scripts) {
  if (/document\./.test(s)) continue;
  vm.runInContext(s.replace(/^\s*const DATA\s*=/m, "globalThis.DATA ="), ctx);
}
const E = ctx.module.exports, O = E.playoffOdds(), I = O.I;
// Same rounding as the page (podds in index.html).
const pc = p => p == null ? "—" : p >= 0.9995 ? ">99.9%" : p >= 0.995 ? (100 * p).toFixed(1) + "%" : p >= 0.01 ? Math.round(100 * p) + "%" : p >= 0.0005 ? (100 * p).toFixed(1) + "%" : "<0.1%";
const cell = b => b.lock ? "IN" : b.dead ? "OUT" : pc(b.p);

console.log(`copy.for must be: ${JSON.stringify(E.playoffKey())}`);
console.log(`games left: ${O.games.length} (${I.weeksLeft.join(", ")})${I.projWeek ? `, ESPN projections blended for Week ${I.projWeek}` : ""}`);
I.decided.forEach(d => console.log(`decided Week ${d.week}: ${d.win} over ${d.win === d.a ? d.h : d.a}${d.final ? "" : " (out of reach)"}`));
console.log("\nTEAM   W-L    PF        PLAYOFFS  BYE     WHAT YOU NEED (win out → lose all)");
Object.values(O.teams).sort((a, b) => b.pIn - a.pIn).forEach(t => {
  const st = t.clinched ? "CLINCHED" : t.eliminated ? "ELIMINATED" : pc(t.pIn);
  console.log(`${t.id.padEnd(6)} ${(t.W + "-" + t.L).padEnd(6)} ${t.PF.toFixed(2).padStart(8)}  ${st.padEnd(9)} ${pc(t.pBye).padEnd(7)} ${[...t.byWins].reverse().map(b => `${b.W}-${b.L} ${cell(b)}`).join(" | ")}`);
});
console.log("\nGAMES (playoff odds with a win / with a loss; ripple = others' odds gain if that side wins)");
O.games.forEach(g => {
  const s = g.swing, rp = Object.entries(s).filter(([id]) => id !== g.a && id !== g.h).map(([id, x]) => [id, x.ifA - x.ifH])
    .filter(x => Math.abs(x[1]) >= 0.02).sort((x, y) => Math.abs(y[1]) - Math.abs(x[1])).slice(0, 5)
    .map(([id, d]) => `${id} +${Math.round(100 * Math.abs(d))} if ${d > 0 ? g.a : g.h}`);
  console.log(`Wk${g.week}${g.live ? " LIVE" : ""} ${g.a} at ${g.h}: ${g.a} ${Math.round(100 * g.pA)}% to win` +
    `${g.live ? `, ${g.trail} trails by ${g.need.toFixed(2)} (proj left ${g.projLeft.map(x => x.toFixed(2)).join(" / ")})` : ""}\n` +
    `   ${g.a} ${pc(s[g.a].ifA)} / ${pc(s[g.a].ifH)} (swing ${Math.round(100 * (s[g.a].ifA - s[g.a].ifH))})   ${g.h} ${pc(s[g.h].ifH)} / ${pc(s[g.h].ifA)} (swing ${Math.round(100 * (s[g.h].ifH - s[g.h].ifA))})\n` +
    `   ripple: ${rp.join(", ") || "none ≥ 2"}`);
});
