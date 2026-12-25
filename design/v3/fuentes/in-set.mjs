import { chromium, register, api, writeFileSync } from './base.mjs'; import { execFileSync } from 'node:child_process';
const sql = (q) => execFileSync('docker', ['exec', '-i', 'ptaspoly-mariadb-1', 'mariadb', '-uptaspoly', '-pptaspoly-dev-password', 'ptaspoly', '-N', '-e', q]).toString().trim();
const b = await chromium.launch(), P = {}; const st = String(Date.now()).slice(-6);
const L = [['Ana', /femenino/, 'octopus', '#0072b2'], ['Bea', /femenino/, 'empanada', '#d55e00'], ['Cris', /masculino/, 'queimada', '#009e73'], ['Dani', /masculino/, 'lighthouse', '#cc79a7'], ['Iria', /femenino/, 'scallop', '#e69f00'], ['Roi', /masculino/, 'bagpipes', '#5b4b9e'], ['Olalla', /femenino/, 'crab', '#a3192d']];
sql('DELETE FROM rate_limit_hits');
for (const [n, h, piece, avatar_color] of L) { sql('DELETE FROM rate_limit_hits'); P[n] = await register(b, n, h); try { await api(P[n].page, 'PATCH', '/me', { username: `${n.toLowerCase()}_${st}`, piece, avatar_color }); } catch (e) { console.log(String(e).slice(0, 300)); await api(P[n].page, 'PATCH', '/me', { username: `${n.toLowerCase()}_${st}`, avatar_color }); } P[n].id = (await api(P[n].page, 'GET', '/me')).id; }
const A = P.Ana.page;
for (const n of ['Bea', 'Cris', 'Dani', 'Iria', 'Roi', 'Olalla']) { const r = await api(A, 'POST', '/friends/requests', { nick: `${n.toLowerCase()}_${st}` }); await api(P[n].page, 'POST', `/friends/requests/${r.friendship_id}/accept`); }
async function game(host, others, name, board_id) {
  const { id } = await api(P[host].page, 'POST', '/games', { name, board_id }); for (const x of others) await api(P[x].page, 'POST', `/games/${id}/join`, {});
  const g = await api(P[host].page, 'POST', `/games/${id}/start`), gid = sql(`SELECT id FROM games WHERE public_id='${id}'`), s = Object.fromEntries(g.participants.map((p) => [p.name, p]));
  let seq = 1000; const street = g.board.squares.filter((q) => q.type === 'street');
  return { id, gid, s, g, street, ev: (n, kind, pl, min) => { sql(`INSERT INTO game_events (game_id,seq,turn_number,participant_id,kind,payload,auto,created_at) VALUES (${gid},${++seq},9,${s[n].id},'${kind}','${JSON.stringify({ player: s[n].engine_id, ...pl })}',0,UTC_TIMESTAMP() - INTERVAL ${min} MINUTE)`); return sql(`SELECT id FROM game_events WHERE game_id=${gid} AND seq=${seq}`); } };
}
const x = await game('Ana', ['Bea', 'Cris'], 'Os xoves', 'default'), c = await game('Iria', ['Ana', 'Roi'], 'Campus', 'usc'), o = await game('Dani', ['Olalla'], 'Domingo en familia', 'default');
// Ana's turn in both
for (const [k, h] of [[x, 2.2], [c, 24.4]]) sql(`UPDATE games SET current_participant_id=${k.s.Ana.id}, turn_deadline=UTC_TIMESTAMP() + INTERVAL ${Math.round(h * 60)} MINUTE WHERE id=${k.gid}`);
const e1 = x.ev('Bea', 'built', { square: x.street[14].id, level: 5, cost: 100 }, 20);
c.ev('Iria', 'paid', { to: c.s.Ana.engine_id, reason: 'rent', amount: 640, square: c.street[9].id }, 70);
const e2 = o.ev('Dani', 'bankrupt', { creditor: o.s.Olalla.engine_id }, 185);
x.ev('Cris', 'trade_executed', { to: x.s.Bea.engine_id }, 300);
const put = (n, e, kind) => api(P[n].page, 'PUT', `/me/news/${e}/reaction`, { kind });
await put('Ana', e1, 'viva'); await put('Cris', e1, 'viva'); await put('Ana', e2, 'pesame'); await put('Olalla', e2, 'jaja');
writeFileSync('../pf-shots/home.json', JSON.stringify({ st: Object.fromEntries(await Promise.all(Object.entries(P).map(async ([n, p]) => [n, await p.ctx.storageState()]))), id: x.id }));
console.log(JSON.stringify(await api(A, 'GET', '/me/home')).slice(0, 1500)); await b.close();
