<script lang="ts">
  /* The boards' soundtracks (v3.1): one board at a time, and in it the tracks of each moment: upload, hear, move, keep quiet, rename or delete. */
  import { onDestroy, tick } from 'svelte';
  import BoardPreview from '$lib/components/BoardPreview.svelte';
  import Icon from '$lib/components/Icon.svelte';
  import ToneBadge from '$lib/components/ToneBadge.svelte';
  import { api, API, ApiError } from '$lib/api';
  import { askConfirm } from '$lib/confirm.svelte';
  import { errorMessage, i18n, loc, t } from '$lib/i18n/index.svelte';
  import { hushMusic } from '$lib/music';
  import { UPLOAD_MOMENTS, type UploadMoment } from '$lib/soundtrack';
  import { toast } from '$lib/toast.svelte';
  import { clock, dropped, isTrackName, sendTrack, titleOf } from '$lib/tracks';
  import Filters from './Filters.svelte';

  type Track = { id: number; board_id: string; moment: UploadMoment; title: string; size: number; seconds: number; active: boolean };
  type Overview = { tracks: Track[]; used: number; max_total: number; max_bytes: number };
  type Board = { id: string; name: Record<string, string>; emblem: string | null; tone: 'all' | 'spicy' | 'adult';
    groups: { id: string; color: string }[]; squares: { type: string; group: string | null; name: Record<string, string> }[] };

  const ICON: Record<UploadMoment, string> = { game: 'dice', auction: 'gavel', jail: 'bars', pray: 'pray', night: 'lamp', end: 'trophy' };
  type Place = { board: string; moment: UploadMoment };

  let boards = $state<Board[]>([]);
  let picked = $state('');
  const board = $derived(boards.find((b) => b.id === picked) ?? boards[0]);
  let data = $state<Overview | null>(null);
  let problem = $state<string | null>(null);
  /** the files on their way, one after another */
  let queue = $state<(Place & { file: File })[]>([]);
  let percent = $state(0);
  let failed = $state<(Place & { name: string; why: string })[]>([]);
  let editing = $state<{ id: number; title: string } | null>(null);
  let working = $state<number | null>(null);
  const why = (err: unknown) => errorMessage(err instanceof ApiError ? err.code : undefined);
  const mb = (bytes: number) => (bytes / 1048576).toLocaleString(i18n.locale, { maximumFractionDigits: 1 });
  const of = (id: string) => data?.tracks.filter((x) => x.board_id === id) ?? [];

  const load = async () => { data = await api<Overview>('/admin/soundtrack'); };
  Promise.all([api<Board[]>('/boards').then((b) => (boards = b)), load()]).catch((err) => (problem = why(err)));

  const here = (p: Place, board: string, moment: UploadMoment) => p.board === board && p.moment === moment;
  /** «BoyBerry · Puja abierta»: where a file goes, when its board is not the one on screen */
  const placeOf = (p: Place) => `${loc(boards.find((b) => b.id === p.board)?.name)} · ${t(`admin.snd.m.${p.moment}`)}`;

  function chosen(board: string, moment: UploadMoment, input: HTMLInputElement) {
    const files = [...(input.files ?? [])];
    input.value = ''; // the same file can be chosen again
    add(board, moment, files);
  }

  // dragging songs onto a moment: it is marked while they are over it, and dropping them uploads them
  let over = $state<UploadMoment | null>(null);
  const carriesFiles = (e: DragEvent) => !!e.dataTransfer?.types.includes('Files');
  /** anywhere else in the page nothing happens: the browser would open the song and leave the app */
  function outside(e: DragEvent) {
    if (!carriesFiles(e)) return;
    if (!e.defaultPrevented) { e.dataTransfer!.dropEffect = 'none'; over = null; }
    e.preventDefault();
  }
  function onMoment(e: DragEvent, moment: UploadMoment) {
    if (!carriesFiles(e)) return;
    e.preventDefault();
    e.dataTransfer!.dropEffect = 'copy';
    over = moment;
  }
  function drop(e: DragEvent, board: string, moment: UploadMoment) {
    if (!carriesFiles(e)) return;
    e.preventDefault();
    over = null;
    add(board, moment, ...dropped(e.dataTransfer!));
  }

  async function add(board: string, moment: UploadMoment, all: File[], folders: string[] = []) {
    failed = failed.filter((f) => !here(f, board, moment));
    const files = all.filter((f) => isTrackName(f.name));
    for (const name of [...folders, ...all.filter((f) => !files.includes(f)).map((f) => f.name)]) failed.push({ board, moment, name, why: errorMessage('not_audio') });
    if (!files.length) return;
    const idle = !queue.length;
    queue.push(...files.map((file) => ({ board, moment, file })));
    if (!idle) return;
    let done = 0;
    while (queue.length) {
      const { file, ...to } = queue[0];
      percent = 0;
      try {
        if (data && file.size > data.max_bytes) throw new ApiError(413, 'track_too_big');
        await sendTrack(to.board, to.moment, titleOf(file.name), file, (p) => (percent = p));
        done++;
        await load();
      } catch (err) {
        failed.push({ ...to, name: file.name, why: why(err) });
      }
      queue.shift();
    }
    if (done) toast(done === 1 ? t('admin.snd.added_one') : t('admin.snd.added', { n: done }), 'good');
  }

  async function change(track: Track, body: Partial<Pick<Track, 'title' | 'active' | 'moment'>>) {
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
  /** to another moment, or quiet; the list redraws it in its new place, and the keyboard goes with it */
  async function move(track: Track, to: string) {
    await change(track, to === 'off' ? { active: false } : { moment: to as UploadMoment, active: true });
    await tick();
    document.getElementById(`snd-in-${track.id}`)?.focus();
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

<svelte:window ondragover={outside} ondrop={outside} ondragleave={(e) => { if (!e.relatedTarget) over = null; }} />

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
  {#if board}
    <Filters label={t('admin.snd.board')} value={board.id} onpick={(id) => { picked = id; editing = null; }} items={boards.map((b) => ({ key: b.id, text: loc(b.name), count: of(b.id).length }))} />
  {/if}
  {#if queue.length && queue[0].board !== board?.id}
    {@render going(queue[0], queue.length - 1, placeOf(queue[0]))}
  {/if}
  {#each failed.filter((f) => f.board !== board?.id) as f, i (i)}
    <p class="error small" role="alert">{placeOf(f)}. <strong class="name">{f.name}</strong>: {f.why}</p>
  {/each}
</section>
{#if problem}<p class="error" role="alert">{problem}</p>{/if}
{#if !data || !board}
  {#if !problem}<p class="muted">{t('common.loading')}</p>{/if}
{:else}
  <section class="card" aria-labelledby="snd-board">
    <div class="head">
      <span class="pic"><BoardPreview squares={board.squares} groups={board.groups} emblem={board.emblem} board={board.id} /></span>
      <h3 id="snd-board">{loc(board.name)}{#if board.tone === 'adult'}{' '}<ToneBadge tone="adult" />{/if}</h3>
    </div>
    {#each UPLOAD_MOMENTS as moment (moment)}
      {@const list = of(board.id).filter((x) => x.moment === moment)}
      {@const waiting = queue.filter((q) => here(q, board.id, moment))}
      <div class="moment" class:over={over === moment} role="group" aria-labelledby="snd-m-{moment}" ondragenter={(e) => onMoment(e, moment)} ondragover={(e) => onMoment(e, moment)} ondrop={(e) => drop(e, board.id, moment)}>
        <div class="mh">
          <Icon name={ICON[moment]} size="26px" />
          <div class="what">
            <h4 id="snd-m-{moment}">{t(`admin.snd.m.${moment}`)}</h4>
            <p class="small muted">{t(`admin.snd.when.${moment}`)}{list.some((x) => x.active) ? '' : ` · ${t('admin.snd.own')}`}</p>
          </div>
          <!-- the button opens the file box, which stays out of sight -->
          <button class="small secondary" onclick={(e) => (e.currentTarget.nextElementSibling as HTMLInputElement).click()}><Icon name="music" />{t('admin.snd.add')}<span class="vh">: {t(`admin.snd.m.${moment}`)}</span></button>
          <input type="file" hidden multiple accept=".mp3,.m4a,audio/mpeg,audio/mp4,audio/x-m4a" data-moment={moment} onchange={(e) => chosen(board.id, moment, e.currentTarget)} />
        </div>
        {#if over === moment}<p class="here"><Icon name="download" />{t('admin.snd.drop')}</p>{/if}
        {#if waiting.length}{@render going(waiting[0], waiting.length - 1)}{/if}
        {#each failed.filter((f) => here(f, board.id, moment)) as f, i (i)}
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
                  <label class="plays small"><span>{t('admin.snd.plays')}<span class="vh">{' '}{track.title}</span></span>
                    <select id="snd-in-{track.id}" value={track.active ? moment : 'off'} disabled={working === track.id} onchange={(e) => move(track, e.currentTarget.value)}>
                      {#each UPLOAD_MOMENTS as m (m)}<option value={m}>{t(`admin.snd.m.${m}`)}</option>{/each}
                      <option value="off">{t('admin.snd.quiet')}</option>
                    </select></label>
                  <div class="actions">
                    <button class="small secondary" onclick={() => (editing = { id: track.id, title: track.title })}>{t('admin.snd.rename')}<span class="vh">{' '}{track.title}</span></button>
                    <button class="small quiet danger" onclick={() => remove(track)}><Icon name="bin" />{t('admin.snd.delete')}<span class="vh">{' '}{track.title}</span></button>
                  </div>
                {/if}
              </li>
            {/each}
          </ul>
        {/if}
      </div>
    {/each}
  </section>
{/if}

{#snippet going(q: { file: File }, more: number, place = '')}
  <div class="going" role="status">
    <p class="small">{place ? `${place}. ` : ''}<strong class="name">{q.file.name}</strong> <span class="muted">{q === queue[0] ? t('admin.snd.sending') : t('admin.snd.waiting')}{more ? ` ${t('admin.snd.more', { n: more })}` : ''}</span></p>
    <div class="bar" aria-hidden="true"><i style="width:{q === queue[0] ? percent : 0}%"></i></div>
  </div>
{/snippet}

<style>
  h2, h3, h4, p { margin: 0; }
  h2 { font-size: 1.1rem; }
  h3 { font-size: 1.05rem; }
  h4 { font-size: 1rem; }
  section { display: grid; gap: 12px; min-width: 0; }
  .room, .going { display: grid; gap: 6px; }
  .bar { height: 10px; border: 1px solid var(--line); border-radius: var(--radius-sm); background: var(--surface-2); overflow: hidden; }
  .bar i { display: block; height: 100%; background: var(--primary); }
  .note { display: flex; gap: 8px; align-items: flex-start; }
  .head, .mh { display: flex; align-items: center; gap: 12px; }
  .moment { display: grid; gap: 8px; min-width: 0; padding-top: 12px; border-top: 1px solid var(--line); }
  /* under a song being dragged: a frame and its words, over the moment so that nothing moves */
  .moment { position: relative; }
  .moment.over { outline: 3px dashed var(--accent); outline-offset: 4px; border-radius: var(--radius-sm); }
  .here { position: absolute; inset: -2px -4px; /* the button's shadow too */ z-index: 1; display: flex; align-items: center; justify-content: center; gap: 8px; background: var(--surface); font-weight: 800; pointer-events: none; }
  .pic { flex: none; width: 56px; }
  .what { flex: 1 1 8rem; min-width: 0; }
  .name { font-weight: 700; overflow-wrap: anywhere; }
  ul { list-style: none; margin: 0; padding: 0; display: grid; gap: 8px; }
  li { display: flex; flex-wrap: wrap; align-items: center; gap: 8px 12px; padding: 10px 12px; border: 1px solid var(--line); border-radius: var(--radius-sm); background: var(--surface-2); min-width: 0; }
  li.off { border-style: dashed; }
  .play { flex: none; min-width: 44px; min-height: 44px; padding: 6px 10px; }
  .plays { display: inline-flex; align-items: center; gap: 8px; margin: 0; min-width: 0; }
  .plays select { width: auto; min-width: 0; max-width: 100%; margin: 0; }
  .vh { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); white-space: nowrap; }
  .actions { display: flex; flex-wrap: wrap; gap: 8px; }
  .edit { flex: 1 1 12rem; display: grid; gap: 6px; min-width: 0; }
  .edit label { font-weight: 700; }
  .edit input { margin: 0; min-width: 0; width: 100%; }
</style>
