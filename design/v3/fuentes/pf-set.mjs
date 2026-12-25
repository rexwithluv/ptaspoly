import { chromium, register, api, writeFileSync } from './base.mjs';
import { execFileSync } from 'node:child_process';
const sql = (q) => execFileSync('docker', ['exec', '-i', 'ptaspoly-mariadb-1', 'mariadb', '-uptaspoly', '-pptaspoly-dev-password', 'ptaspoly', '-N', '-e', q]).toString().trim();
const b = await chromium.launch(), P = [];
sql('DELETE FROM rate_limit_hits');
for (const [n, h] of [['Ana', /En femenino/], ['Bea', /En femenino/], ['Cris', /masculino/]]) P.push(await register(b, n, h));
const [A, Be, C] = P.map((p) => p.page), me = (x) => api(x, 'GET', '/me');
const st = String(Date.now()).slice(-6);
await api(A, 'PATCH', '/me', { username: `ana_${st}`, pronouns: 'ella', piece: 'octopus', avatar_color: '#0072b2', motto: 'Tranquila, que esta la gano yo.', cover: 'ria' });
await api(Be, 'PATCH', '/me', { username: `bea_${st}`, pronouns: 'ella', piece: 'empanada', avatar_color: '#d55e00', motto: 'Compro primero y pregunto después.' });
const ids = [(await me(A)).id, (await me(Be)).id];
const r = await api(A, 'POST', '/friends/requests', { nick: `bea_${st}` }); await api(Be, 'POST', `/friends/requests/${r.friendship_id}/accept`);
sql(`UPDATE users SET created_at = '2026-11-08 12:00:00' WHERE id IN (${ids})`);
const games = [['Revancha', 'default', 1, [1, 0, 2]], ['Os martes', 'usc', 6, [1, 0, 2]], ['Campus de inverno', 'usc', 12, [0, 2, 1]], ['Os xoves', 'default', 20, [0, 1, 2]]];
for (const [name, board_id, days, order] of games) {
  const { id } = await api(A, 'POST', '/games', { name, board_id }); for (const x of [Be, C]) await api(x, 'POST', `/games/${id}/join`, {});
  const g = await api(A, 'POST', `/games/${id}/start`);
  const gid = sql(`SELECT id FROM games WHERE public_id='${id}'`), s = ['Ana', 'Bea', 'Cris'].map((n) => g.participants.find((p) => p.name === n));
  let seq = 1000; const ev = (p, kind, pl) => sql(`INSERT INTO game_events (game_id,seq,turn_number,participant_id,kind,payload,auto,created_at) VALUES (${gid},${++seq},9,${p.id},'${kind}','${JSON.stringify(pl)}',0,NOW() - INTERVAL ${days} DAY)`);
  const street = g.board.squares.filter((q) => q.type === 'street');
  const rent = (f, t, amount, i) => ev(f, 'paid', { player: f.engine_id, to: t.engine_id, reason: 'rent', amount, square: street[i].id });
  rent(s[1], s[0], 1080, 9); rent(s[0], s[1], 1276, 14); rent(s[2], s[0], 340, 9);
  for (const q of [0, 1]) ev(s[q], 'auction_won', { player: s[q].engine_id, square: street[q].id, price: 60, bids: [] });
  if (days % 12 === 0) { ev(s[1], 'bankrupt', { creditor: s[0].engine_id }); sql(`UPDATE game_participants SET status='bankrupt' WHERE id=${s[1].id}`); }
  const worth = Object.fromEntries(order.map((k, i) => [k, 3000 - i * 700]).filter(([k]) => !(days % 12 === 0 && k === 1)).map(([k, v]) => [s[k].engine_id, v]));
  ev(s[order[0]], 'game_finished', { net_worth: worth });
  sql(`UPDATE games SET status='finished', winner_participant_id=${s[order[0]].id}, finished_at=NOW() - INTERVAL ${days} DAY WHERE id=${gid}`);
}
writeFileSync('../pf-shots/set.json', JSON.stringify({ ids, st: await Promise.all(P.map((p) => p.ctx.storageState())) }));
console.log(ids); await b.close();
