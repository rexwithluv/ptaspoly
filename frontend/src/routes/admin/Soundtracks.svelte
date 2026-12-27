<script lang="ts">
  /* The boards' soundtracks (v3.1): upload tracks, hear them, rename, keep them quiet or delete them. */
  import { onDestroy } from 'svelte';
  import BoardPreview from '$lib/components/BoardPreview.svelte';
  import Icon from '$lib/components/Icon.svelte';
  import ToneBadge from '$lib/components/ToneBadge.svelte';
  import { api, API, ApiError } from '$lib/api';
  import { askConfirm } from '$lib/confirm.svelte';
  import { errorMessage, i18n, loc, t } from '$lib/i18n/index.svelte';
  import { hushMusic } from '$lib/music';
  import { toast } from '$lib/toast.svelte';
  import { clock, sendTrack, titleOf } from '$lib/tracks';

  type Track = { id: number; board_id: string; title: string; size: number; seconds: number; active: boolean };
  type Overview = { tracks: Track[]; used: number; max_total: number; max_bytes: number };
  type Board = { id: string; name: Record<string, string>; emblem: string | null; tone: 'all' | 'spicy' | 'adult';
    groups: { id: string; color: string }[]; squares: { type: string; group: string | null; name: Record<string, string> }[] };

  let boards = $state<Board[]>([]);
  let data = $state<Overview | null>(null);
  let problem = $state<string | null>(null);
  /** the files on their way, one after another */
  let queue = $state<{ board: string; file: File }[]>([]);
  let percent = $state(0);
  let failed = $state<{ board: string; name: string; why: string }[]>([]);
  let editing = $state<{ id: number; title: string } | null>(null);
  let working = $state<number | null>(null);
  const why = (err: unknown) => errorMessage(err instanceof ApiError ? err.code : undefined);
  const mb = (bytes: number) => (bytes / 1048576).toLocaleString(i18n.locale, { maximumFractionDigits: 1 });
  const of = (id: string) => data?.tracks.filter((x) => x.board_id === id) ?? [];

  const load = async () => { data = await api<Overview>('/admin/soundtrack'); };
  Promise.all([api<Board[]>('/boards').then((b) => (boards = b)), load()]).catch((err) => (problem = why(err)));

  async function add(board: string, input: HTMLInputElement) {
    const files = [...(input.files ?? [])];
    input.value = ''; // the same file can be chosen again
    failed = failed.filter((f) => f.board !== board);
    const idle = !queue.length;
    queue.push(...files.map((file) => ({ board, file })));
    if (!idle) return;
    let done = 0;
    while (queue.length) {
      const { board: to, file } = queue[0];
      percent = 0;
      try {
        if (data && file.size > data.max_bytes) throw new ApiError(413, 'track_too_big');
        await sendTrack(to, titleOf(file.name), file, (p) => (percent = p));
        done++;
        await load();
      } catch (err) {
        failed.push({ board: to, name: file.name, why: why(err) });
      }
      queue.shift();
    }
    if (done) toast(done === 1 ? t('admin.snd.added_one') : t('admin.snd.added', { n: done }), 'good');
  }

  async function change(track: Track, body: Partial<Pick<Track, 'title' | 'active'>>) {
    if (working) return;
    working = track.id;
    problem = null;
    try {
      await api(`/admin/soundtrack/${track.id}`, { method: 'PATCH', body });
      editing = null;
    } catch (err) {
      problem = why(err);
    } finally {
      working = null;
    }
    await load().catch((err) => (problem = why(err)));
  }
  async function remove(track: Track) {
    if (!(await askConfirm({ title: t('admin.snd.delete_title', { name: track.title }), body: t('admin.snd.delete_body'), confirm: t('admin.snd.delete'), danger: true }))) return;
    if (playing === track.id) stop();
    try {
      await api(`/admin/soundtrack/${track.id}`, { method: 'DELETE' });
      toast(t('admin.snd.deleted'));
    } catch (err) {
      problem = why(err);
    }
    await load().catch((err) => (problem = why(err)));
  }

  // hearing one: a single player for all of them, and the app's own music quiet meanwhile
  let audio: HTMLAudioElement | undefined;
  let playing = $state<number | null>(null);
  let second = $state(0);
  function stop() {
    audio?.pause();
    playing = null;
    hushMusic(false);
  }
  function hear(track: Track) {
    if (playing === track.id) return stop();
    if (!audio) {
      audio = new Audio();
      audio.addEventListener('timeupdate', () => (second = audio!.currentTime));
      audio.addEventListener('ended', stop);
      audio.addEventListener('error', () => { if (playing !== null) { stop(); problem = t('admin.snd.cannot_play'); } });
    }
    problem = null;
    second = 0;
    playing = track.id;
    hushMusic(true);
    audio.src = `${API}/soundtrack/tracks/${track.id}/audio`;
    audio.play().catch((e: Error) => { if (e.name === 'NotAllowedError') stop(); });
  }
  onDestroy(stop);
</script>

<section class="card" aria-labelledby="snd-title">
  <h2 id="snd-title">{t('admin.tab.soundtrack')}</h2>
  <p class="muted small">{t('admin.snd.help')}</p>
  {#if data}
    <div class="room">
      <div class="bar" aria-hidden="true"><i style="width:{Math.min(100, (100 * data.used) / data.max_total)}%"></i></div>
      <p class="small">{t('admin.snd.used', { used: mb(data.used), max: mb(data.max_total) })}</p>
    </div>
  {/if}
  <p class="note small"><Icon name="alert" /><span>{t('admin.snd.note')}</span></p>
</section>
{#if problem}<p class="error" role="alert">{problem}</p>{/if}
{#if !data || !boards.length}
  {#if !problem}<p class="muted">{t('common.loading')}</p>{/if}
{:else}
  {#each boards as b (b.id)}
    {@const list = of(b.id)}
    {@const on = list.filter((x) => x.active).length}
    {@const waiting = queue.filter((q) => q.board === b.id)}
    <section class="card" aria-labelledby="snd-{b.id}">
      <div class="head">
        <span class="pic"><BoardPreview squares={b.squares} groups={b.groups} emblem={b.emblem} board={b.id} /></span>
        <div class="what">
          <h3 id="snd-{b.id}">{loc(b.name)}{#if b.tone === 'adult'}{' '}<ToneBadge tone="adult" />{/if}</h3>
          <p class="small muted">{list.length ? `${list.length === 1 ? t('admin.snd.one') : t('admin.snd.many', { n: list.length })}${on < list.length ? ` · ${on ? t('admin.snd.on', { n: on }) : t('admin.snd.own')}` : ''}` : t('admin.snd.own')}</p>
        </div>
        <!-- the button opens the file box, which stays out of sight -->
        <button class="small" onclick={(e) => (e.currentTarget.nextElementSibling as HTMLInputElement).click()}><Icon name="music" />{t('admin.snd.add')}<span class="vh"> {loc(b.name)}</span></button>
        <input type="file" hidden multiple accept=".mp3,.m4a,audio/mpeg,audio/mp4,audio/x-m4a" data-board={b.id} onchange={(e) => add(b.id, e.currentTarget)} />
      </div>
      {#if waiting.length}
        <div class="going" role="status">
          <p class="small"><strong class="name">{waiting[0].file.name}</strong> <span class="muted">{waiting[0] === queue[0] ? t('admin.snd.sending') : t('admin.snd.waiting')}{waiting.length > 1 ? ` ${t('admin.snd.more', { n: waiting.length - 1 })}` : ''}</span></p>
          <div class="bar" aria-hidden="true"><i style="width:{waiting[0] === queue[0] ? percent : 0}%"></i></div>
        </div>
      {/if}
      {#each failed.filter((f) => f.board === b.id) as f, i (i)}
        <p class="error small" role="alert"><strong class="name">{f.name}</strong>: {f.why}</p>
      {/each}
      {#if list.length}
        <ul>
          {#each list as track (track.id)}
            <li class:off={!track.active}>
              <button class="secondary play" aria-label={t(playing === track.id ? 'admin.snd.stop' : 'admin.snd.hear', { name: track.title })} onclick={() => hear(track)}><Icon name={playing === track.id ? 'pause' : 'play'} /></button>
              {#if editing?.id === track.id}
                <form class="edit" onsubmit={(e) => { e.preventDefault(); if (editing?.title.trim()) change(track, { title: editing.title.trim() }); }}>
                  <label for="snd-name" class="small">{t('admin.snd.name')}</label>
                  <!-- svelte-ignore a11y_autofocus -->
                  <input id="snd-name" maxlength="80" autofocus autocomplete="off" bind:value={editing.title} />
                  <div class="actions">
                    <button type="submit" class="small" disabled={working === track.id || !editing.title.trim()}>{t('common.save')}</button>
                    <button type="button" class="small secondary" onclick={() => (editing = null)}>{t('common.cancel')}</button>
                  </div>
                </form>
              {:else}
                <div class="what">
                  <p class="name">{track.title}</p>
                  <p class="small muted num">{playing === track.id ? t('admin.snd.at', { now: clock(second), end: clock(track.seconds) }) : clock(track.seconds)} · {mb(track.size)} MB</p>
                </div>
                <label class="plays small"><input type="checkbox" checked={track.active} disabled={working === track.id} aria-describedby="snd-t{track.id}" onchange={(e) => change(track, { active: e.currentTarget.checked })} /><span>{t('admin.snd.plays')}</span></label>
                <span id="snd-t{track.id}" hidden>{track.title}</span>
                <div class="actions">
                  <button class="small secondary" onclick={() => (editing = { id: track.id, title: track.title })}>{t('admin.snd.rename')}<span class="vh"> {track.title}</span></button>
                  <button class="small quiet danger" onclick={() => remove(track)}><Icon name="bin" />{t('admin.snd.delete')}<span class="vh"> {track.title}</span></button>
                </div>
              {/if}
            </li>
          {/each}
        </ul>
      {/if}
    </section>
  {/each}
{/if}

<style>
  h2, h3, p { margin: 0; }
  h2 { font-size: 1.1rem; }
  h3 { font-size: 1.05rem; }
  section { display: grid; gap: 12px; min-width: 0; }
  .room, .going { display: grid; gap: 6px; }
  .bar { height: 10px; border: 1px solid var(--line); border-radius: var(--radius-sm); background: var(--surface-2); overflow: hidden; }
  .bar i { display: block; height: 100%; background: var(--primary); }
  .note { display: flex; gap: 8px; align-items: flex-start; }
  .head { display: flex; flex-wrap: wrap; align-items: center; gap: 10px 12px; }
  .pic { flex: none; width: 56px; }
  .what { flex: 1 1 9rem; min-width: 0; }
  .name { font-weight: 700; overflow-wrap: anywhere; }
  ul { list-style: none; margin: 0; padding: 0; display: grid; gap: 8px; }
  li { display: flex; flex-wrap: wrap; align-items: center; gap: 8px 12px; padding: 10px 12px; border: 1px solid var(--line); border-radius: var(--radius-sm); background: var(--surface-2); min-width: 0; }
  li.off { border-style: dashed; }
  .play { flex: none; min-width: 44px; min-height: 44px; padding: 6px 10px; }
  .plays { display: inline-flex; align-items: center; gap: 8px; min-height: 44px; margin: 0; cursor: pointer; }
  .plays input { flex: none; width: 24px; height: 24px; margin: 0; }
  .vh { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); white-space: nowrap; }
  .actions { display: flex; flex-wrap: wrap; gap: 8px; }
  .edit { flex: 1 1 12rem; display: grid; gap: 6px; min-width: 0; }
  .edit label { font-weight: 700; }
  .edit input { margin: 0; min-width: 0; width: 100%; }
</style>
