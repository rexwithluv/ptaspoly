import { readFileSync } from 'node:fs'; import { execFileSync } from 'node:child_process';
const sql = (q) => execFileSync('docker', ['exec', '-i', 'ptaspoly-mariadb-1', 'mariadb', '-uptaspoly', '-pptaspoly-dev-password', 'ptaspoly', '-N', '-e', q]).toString().trim();
const { ids: [a, b] } = JSON.parse(readFileSync('../pf-shots/set.json'));
const row = (u, key, level = 1, o = {}) => `(${u},'${key}',${level},NOW() - INTERVAL ${o.h ?? 90} HOUR,${o.at ? `'${o.at}'` : 'NULL'},${o.d ? `'${JSON.stringify(o.d)}'` : 'NULL'},${o.q ? 1 : 0},${o.c === false ? 'NULL' : `NOW() - INTERVAL ${o.h ?? 90} HOUR`})`;
sql(`DELETE FROM achievements WHERE user_id IN (${a},${b})`);
const mine = ['table_hours', 'late_nights', 'on_time', 'first_deed', 'whole_street', 'houses', 'church', 'council', 'utilities', 'rents', 'madrid_rent', 'trades', 'close_win', 'streetlights', 'taxi', 'winner', 'ruined', 'just_visiting', 'penniless', 'streak', 'six_seven'];
const rows = [...mine.map((k) => row(a, k)), row(a, 'table_hours', 2), row(a, 'night_owl', 1, { c: false, h: 1, at: '2026-12-24 02:12:00', d: { time: '3:12' } }), row(a, 'at_once', 1, { c: false, h: 2, at: '2026-12-23 12:00:00' }), row(a, 'prayer', 1, { c: false, h: 3, at: '2026-12-23 12:00:00' }),
  ...['night_owl', 'church', 'winner', 'first_deed', 'whole_street', 'trades', 'gift', 'samain', 'bad_night', 'council', 'landowner'].map((k) => row(b, k)), row(b, 'streak', 1, { h: 1 }), row(b, 'vip', 1, { h: 2 })];
sql(`INSERT INTO achievements (user_id,\`key\`,level,reached_at,happened_at,detail,quiet,claimed_at) VALUES ${rows.join(',')}`);
sql(`UPDATE users SET feats_rev=1, frame=NULL, title=NULL, cover='ria', showcase='["church","streak","winner"]' WHERE id=${a}`);
sql(`UPDATE users SET feats_rev=1, frame='flames', title='landlord', cover='catedral', showcase=NULL WHERE id=${b}`);
// counts, in one of her games
const [gid, eng] = sql(`SELECT g.game_id, CONCAT('p', p.id) FROM game_feats g JOIN game_participants p ON p.game_id=g.game_id WHERE p.user_id=${a} ORDER BY g.game_id LIMIT 1`).split('\t');
const f = JSON.parse(sql(`SELECT data FROM game_feats WHERE game_id=${gid}`).replace(/\\\\/g, '\\')), s = f.seats[eng];
Object.assign(s.n, { seconds: 111600, trades: 8, siesta: 4, houses: 31, rent: 12480, taxi: 11, turns: 71 }); s.top = { ...s.top, cash: 2600, churches: 3 }; s.all = { ...s.all, nights: Array.from({ length: 7 }, (_, i) => `2026-12-0${i + 1}`), landed: f.board ? Array.from({ length: 28 }, (_, i) => 's' + i) : [] };
s.turns = Array.from({ length: 141 }, (_, i) => new Date(Date.UTC(2026, 11, 1, 0, i)).toISOString().slice(0, 19)); s.late = [];
sql(`UPDATE game_feats SET data='${JSON.stringify(f).replace(/'/g, "''")}' WHERE game_id=${gid}`); console.log('ok', a, b, gid);
