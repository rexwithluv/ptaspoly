import { describe, expect, it } from 'vitest';
import { serialQueue } from './serial';

const tick = (ms: number) => new Promise((r) => setTimeout(r, ms));

describe('serialQueue', () => {
  it('never runs two jobs at the same time, and keeps their order', async () => {
    const q = serialQueue();
    const log: string[] = [];
    let inside = 0;
    let most = 0;
    const job = (name: string, ms: number) => async () => {
      inside++;
      most = Math.max(most, inside);
      log.push(`start ${name}`);
      await tick(ms);
      log.push(`end ${name}`);
      inside--;
      return name;
    };
    const results = await Promise.all([q.run(job('a', 30)), q.run(job('b', 5)), q.run(job('c', 1))]);
    expect(results).toEqual(['a', 'b', 'c']);
    expect(most).toBe(1);
    expect(log).toEqual(['start a', 'end a', 'start b', 'end b', 'start c', 'end c']);
    expect(q.busy).toBe(false);
  });

  it('goes on after a job fails', async () => {
    const q = serialQueue();
    const failed = q.run(async () => { throw new Error('no'); });
    const after = q.run(async () => 'ok');
    expect(q.busy).toBe(true);
    await expect(failed).rejects.toThrow('no');
    await expect(after).resolves.toBe('ok');
  });
});
