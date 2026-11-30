import { describe, expect, it } from 'vitest';
import { es } from './es';
import { gl } from './gl';

// any parameter a text asks for gets a value (3: a number that also reads well as a name or count)
const SAMPLE = new Proxy({}, { get: () => 3 });

describe('translations', () => {
  it('Galician has exactly the same keys as Spanish', () => {
    const esKeys = Object.keys(es).sort();
    const glKeys = Object.keys(gl).sort();
    expect(glKeys.filter((k) => !(k in es))).toEqual([]);
    expect(esKeys.filter((k) => !(k in gl))).toEqual([]);
  });

  for (const [lang, dict] of Object.entries({ es, gl })) {
    it(`${lang}: every text is finished (no empty strings, undefined, NaN or drafting notes)`, () => {
      const bad: string[] = [];
      for (const [key, value] of Object.entries(dict)) {
        const text = typeof value === 'function' ? (value as (p: object) => string)(SAMPLE) : value;
        if (typeof text !== 'string' || !text.trim() || /undefined|NaN|\[object|TODO|FIXME/.test(text)) bad.push(`${key}: ${text}`);
      }
      expect(bad).toEqual([]);
    });
    it(`${lang}: amounts are always "ptas", never "N pesetas"`, () => {
      const bad = Object.entries(dict)
        .map(([key, value]) => [key, typeof value === 'function' ? (value as (p: object) => string)(SAMPLE) : value] as const)
        .filter(([, text]) => typeof text === 'string' && /\d\s*pesetas\b/.test(text));
      expect(bad).toEqual([]);
    });
  }

  // #74: texts about one person follow how they want to be addressed; no gender when unknown
  it('texts about a person follow their form of address', () => {
    const fn = (dict: object, key: string) => (dict as Record<string, (p: object) => string>)[key];
    expect(['f', 'm', 'n', undefined].map((g) => fn(es, 'game.dormant')({ g }))).toEqual(['Dormida 💤', 'Dormido 💤', 'En pausa 💤', 'En pausa 💤']);
    expect(['f', 'm', 'n'].map((g) => fn(gl, 'game.dormant')({ g }))).toEqual(['Durmida 💤', 'Durmido 💤', 'En pausa 💤']);
    const standing = (g?: string) => fn(es, 'games.standing')({ cash: 1500, rank: 2, of: 4, g });
    expect(standing('f')).toMatch(/vas 2\.ª de 4$/);
    expect(standing('m')).toMatch(/vas 2\.º de 4$/);
    expect(standing()).toMatch(/puesto 2 de 4$/);
  });

  it('own numbers read well in singular and plural', () => {
    const fn = (key: string) => (es as unknown as Record<string, (p: object) => string>)[key];
    expect(fn('stats.games')({ played: 1, active: 1 })).toBe('Has jugado 1 partida y 1 sigue en curso.');
    expect(fn('stats.games')({ played: 4, active: 0 })).toBe('Has jugado 4 partidas.');
    expect(fn('stats.wins')({ won: 1, finished: 1 })).toBe('Ganaste la única que terminó.');
    expect(fn('stats.wins')({ won: 2, finished: 5 })).toBe('Ganaste 2 de las 5 terminadas.');
    expect(fn('stats.rent')({ total: 0, week: 0 })).toBe('Todavía no has cobrado ningún alquiler.');
    expect(fn('stats.streak')({ n: 1 })).toBe('Jugaste a tiempo tu último turno.');
  });

  // #74: generic texts follow the reader's form of address; with "no gender" none is left feminine
  it('generic texts follow how the reader is addressed', () => {
    const fn = (dict: object, key: string) => (dict as Record<string, (p: object) => string>)[key];
    expect(['f', 'm', 'n'].map((me) => fn(es, 'games.invite_friend')({ me }))).toEqual([
      'Invitar a una amiga a la app', 'Invitar a un amigo a la app', 'Invitar a alguien a la app']);
    expect(['f', 'm', 'n'].map((me) => fn(gl, 'game.players')({ me }))).toEqual(['Xogadoras', 'Xogadores', 'Participantes']);
    expect(fn(es, 'games.players')({ n: 4, me: 'm' })).toBe('4 jugadores');
  });
  for (const [lang, dict] of Object.entries({ es, gl })) {
    it(`${lang}: with no gender, no text keeps a generic feminine`, () => {
      const WATCH = /\b(jugadoras?|xogadoras?|amigas?|administradoras|usuarias|cada una|cada unha|somos todas|respondáis todas|respondades todas|para todas|de otras|doutras)\b/i;
      const NEUTRAL = new Proxy({}, { get: (_t, k) => (k === 'me' || k === 'g' ? 'n' : 3) });
      const bad = Object.entries(dict)
        .map(([key, v]) => [key, typeof v === 'function' ? (v as (p: object) => string)(NEUTRAL) : v] as const)
        .filter(([, text]) => typeof text === 'string' && WATCH.test(text));
      expect(bad).toEqual([]);
    });
  }

  it('home and paper texts (#78) read well in singular, plural and every form of address', () => {
    const fn = (key: string) => (es as unknown as Record<string, (p: object) => string>)[key];
    expect(fn('home.your_turn')({ n: 1 })).toBe('Te toca en 1 partida');
    expect(fn('home.your_turn')({ n: 3 })).toBe('Te toca en 3 partidas');
    expect(fn('paper.more')({ n: 1 })).toBe('Y te esperan en otra partida más.');
    expect(fn('paper.more')({ n: 2 })).toBe('Y te esperan en 2 partidas más.');
    expect(['f', 'm', 'n'].map((me) => fn('home.start')({ me }))).toEqual([
      'Para empezar, crea una partida o invita a tus amigas.',
      'Para empezar, crea una partida o invita a tus amigos.',
      'Para empezar, crea una partida o invita a tu gente.']);
    expect(fn('paper.head_ruin')({ name: 'Ana', game: 'Domingos', time: '5 h' })).toBe('Ana, a un paso de la ruina en «Domingos»: le toca jugar y le quedan 5 h');
  });
});
