<script lang="ts">
  import { adminBack } from '$lib/back';
  import { closeAsk, pauseAsk, startAsk } from '$lib/adminasks';
  import { APP_NAME } from '$lib/brand';
  import { onMount, tick, untrack } from 'svelte';
  import { goto } from '$app/navigation';
  import { base } from '$app/paths';
  import { page } from '$app/state';
  import { api, ApiError } from '$lib/api';
  import { AUTO_END_SECONDS, endByHand, endsByHand, nothingLeft, takesOver } from '$lib/autoend';
  import { gameKey, PAUSE_MS, pressFor, withKey } from '$lib/keys';
  import { unsent } from '$lib/unsent';
  import AuctionList from '$lib/components/AuctionList.svelte';
  import Board from '$lib/components/Board.svelte';
  import BotBadge from '$lib/components/BotBadge.svelte';
  import BankruptNotice from '$lib/components/BankruptNotice.svelte';
  import StreetlightsCard from '$lib/components/StreetlightsCard.svelte';
  import StreetlightsResult from '$lib/components/StreetlightsResult.svelte';
  import PrayerCard from '$lib/components/PrayerCard.svelte';
  import PrayingCard from '$lib/components/PrayingCard.svelte';
  import PrayerResult from '$lib/components/PrayerResult.svelte';
  import { found, idolOf, idolsHere, prayerEventIcon, prayerIcon, saying, type Idol } from '$lib/prayer';
  import CardReveal from '$lib/components/CardReveal.svelte';
  import KeyHint from '$lib/components/KeyHint.svelte';
  import EncounterReveal from '$lib/components/EncounterReveal.svelte';
  import CatchUp from '$lib/components/CatchUp.svelte';
  import Dice from '$lib/components/Dice.svelte';
  import RulesSheet from '$lib/components/RulesSheet.svelte';
  import Piece from '$lib/components/Piece.svelte';
  import GroupBuild from '$lib/components/GroupBuild.svelte';
  import PropsView from '$lib/components/PropsView.svelte';
  import SquareActions from '$lib/components/SquareActions.svelte';
  import SquareHints from '$lib/components/SquareHints.svelte';
  import SquareSheet from '$lib/components/SquareSheet.svelte';
  import TitleDeed from '$lib/components/TitleDeed.svelte';
  import TradePanel from '$lib/components/TradePanel.svelte';
  import Wall from '$lib/components/Wall.svelte';
  import Sheet from '$lib/components/Sheet.svelte';
  import MineRow from '$lib/components/MineRow.svelte';
  import { describeEvent, HIGHLIGHT_KINDS, QUIET_KINDS } from '$lib/events';
  import { historyTurns } from '$lib/history';
  import { narrate } from '$lib/narrator';
  import { errorMessage, formatDateTime, i18n, loc, t } from '$lib/i18n/index.svelte';
  import Icon from '$lib/icons/Icon.svelte';
  import { dressPage } from '$lib/board-page';
  import { cardText } from '$lib/boards';
  import NeonCentre from '$lib/components/NeonCentre.svelte';
  import { deckIcon } from '$lib/icons/square-icon';
  import { askConfirm, confirmState } from '$lib/confirm.svelte';
  import RichText from '$lib/components/RichText.svelte';
  import { CHIP, groupColor as groupColorOf, provideSquareOpener, unmortgageCost } from '$lib/squares';
  import { liveUpdates } from '$lib/live';
  import { groupThousands, ptas } from '$lib/money';
  import { clearGameNotifications } from '$lib/push';
  import { play, playOnce } from '$lib/sound';
  import { setMusic } from '$lib/music';
  import { situationOf, songsFor, trackFor, type UploadMoment } from '$lib/soundtrack';
  import { serialQueue } from '$lib/serial';
  import { reducedMotion, ui } from '$lib/theme.svelte';
  import { toast } from '$lib/toast.svelte';
  import type { Board as BoardT, Game, GameEvent, GameState } from '$lib/types';
  import GameEnd from '$lib/components/GameEnd.svelte';
  import PracticeEnd from '$lib/components/PracticeEnd.svelte';
  import PracticeTip from '$lib/components/PracticeTip.svelte';
  import { memory, outcomeOf, tipFor, type Tip } from '$lib/practice';
  import Lobby from './Lobby.svelte';
  import { clearGameBar, flashGameBar, setGameBar } from '$lib/gamebar.svelte';

  const id = page.params.id ?? '';
  /** the administration looking at any game (#116): same screen, read-only, never the chat */
  const spectating = page.url.searchParams.has('admin');
  const from = page.url.searchParams.get('admin');
  const statsHref = `${base}/games/${id}/stats${spectating ? `?admin=${encodeURIComponent(from ?? '')}` : ''}`;
  /** the administration goes back to its panel, everybody else to their games */
  const backHref = base + (spectating ? adminBack(from) : '/games');
  const src = spectating ? `/admin/games/${id}` : `/games/${id}`;
  let game = $state<Game | null>(null);
  let board = $state<BoardT | null>(null);
  /** the debt card: «Que lo haga el banco» (first) or «Lo hago yo» */
  let debtTab = $state<'bank' | 'me'>('bank');
  // the board's voice (#109) and colours for everything on this page; back to the default when leaving
  $effect(() => dressPage(board, true));
  // the header tells which game this is and whose turn it is (proposal A, «La barra lo cuenta»)
  $effect(() => {
    if (!game || !board || !gs || game.status === 'lobby') {
      clearGameBar();
      return;
    }
    const who = game.my_turn ? me : current;
    setGameBar({
      name: game.name,
      sub: t('game.bar_sub', { n: game.standings?.round ?? gs.round, board: loc(board.name) }),
      round: t('game.round', { n: game.standings?.round ?? gs.round }),
      cash: game.status === 'active' && myPlayer && !myPlayer.bankrupt ? myPlayer.cash : null,
      active: game.status === 'active',
      mine: game.my_turn,
      who: who ? { name: who.name, piece: who.piece, color: who.color, bot: !!who.is_bot } : null,
      deadline: game.turn_deadline,
      timeoutMs: (game.settings.turn_timeout_minutes ?? 0) * 60_000,
      tools
    });
  });
  $effect(() => () => clearGameBar());
  let events = $state<GameEvent[]>([]);
  let notFound = $state(false);
  let loadError = $state<string | null>(null);
  let busy = $state(false);
  let selected = $state<number | null>(null);
  const ALL_TABS = ['board', 'players', 'props', 'trades', 'wall', 'history'] as const;
  type TabKey = (typeof ALL_TABS)[number];
  /*
   * A desktop shows the board and a column of sections side by side. A phone (proposal A of the
   * mobile study, #151) has one screen per tab: «Tablero» is a tab of its own and «Jugadoras» is
   * the money under the board, which opens the detail. A spectator has no trades and never sees the chat.
   */
  const hidden = (k: TabKey) => spectating && (k === 'trades' || k === 'wall');
  const DESK_TABS = ALL_TABS.filter((k) => k !== 'board' && !hidden(k));
  const PHONE_TABS = ALL_TABS.filter((k) => k !== 'players' && !hidden(k));
  const PHONE_QUERY = '(max-width: 899px)';
  let phone = $state(typeof matchMedia === 'function' && matchMedia(PHONE_QUERY).matches);
  onMount(() => {
    const mq = matchMedia(PHONE_QUERY);
    const update = () => (phone = mq.matches);
    mq.addEventListener('change', update);
    return () => mq.removeEventListener('change', update);
  });
  const TABS = $derived(phone ? PHONE_TABS : DESK_TABS);
  const TAB_LABEL = { board: 'game.tab_board', players: 'game.players', props: 'game.tab_props', trades: 'game.tab_trades', wall: 'wall.title', history: 'game.history' } as const;
  /** the big moments get an icon in the history (#105: icons, not emoji) */
  const EVENT_ICON: Record<string, string> = {
    bankrupt: 'broke', resigned: 'broke', streetlights_offered: 'night', streetlights_visited: 'night', streetlights_picked: 'night', prayer_offered: 'pray', prayer_started: 'pray', prayer_declined: 'pray', prayer_answered: 'pray', prayer_unanswered: 'pray', game_finished: 'trophy', auction_opened: 'gavel', auction_won: 'gavel',
    auction_no_sale: 'gavel', trade_executed: 'swap', turn_timed_out: 'clock'
  };
  const TAB_ICON = { board: 'board', players: 'people', props: 'house', trades: 'swap', wall: 'chat', history: 'list' } as const;
  /** on a phone every tab is a screen of its own, seen from its top */
  function chooseTab(key: TabKey) {
    tab = key;
    if (phone) scrollTo({ top: 0, behavior: 'auto' });
  }
  let tab = $state<TabKey>('players');
  // each layout opens on its own first tab, and keeps the choice when it makes sense in both
  $effect(() => {
    if (phone && tab === 'players') tab = 'board';
    else if (!phone && tab === 'board') tab = 'players';
  });
  /** phones: the players' detail, opened from the money under the board */
  let playersOpen = $state(false);
  /** arrow keys move between tabs (WAI-ARIA tabs pattern) */
  function tabKeys(e: KeyboardEvent) {
    const i = TABS.indexOf(tab);
    const next = e.key === 'ArrowRight' ? i + 1 : e.key === 'ArrowLeft' ? i - 1 : e.key === 'Home' ? 0 : e.key === 'End' ? TABS.length - 1 : null;
    if (next === null) return;
    e.preventDefault();
    tab = TABS[(next + TABS.length) % TABS.length];
    document.getElementById(`tab-${tab}`)?.focus();
  }
  let rulesOpen = $state(false);
  // animation state
  let positions = $state<Record<string, number>>({});
  let hopping = $state<string | null>(null);
  let flash = $state<string | null>(null);
  let lastRoll = $state<[number, number] | null>(null);
  let rolling = $state(0);
  let card = $state<{ deck: string; deckName: string; icon: string; text: string; who: string; note?: string | null } | null>(null);
  /** your bankruptcy, explained with its figures (BankruptNotice) */
  let bankruptcy = $state<{ owed: number; had: number; to: string | null; transferred: number; hospital: boolean } | null>(null);
  /** «Noche de farolas»: a client paid your debt (StreetlightsResult) */
  let nightOut = $state<{ outcome: 'generous' | 'vip' | 'fair' | 'beaten' | 'robbed'; tip: number; free?: boolean; amount?: number; lost?: number; mortgaged?: number } | null>(null);
  /** «Perdón divino»: what God answered (PrayerResult) */
  let encounter = $state<{ text: string; drink: boolean } | null>(null);
  let prayed = $state<{ heard: boolean; amount: number; find: string; to: string | null; idol: Idol | null; two: boolean; quip: string | null } | null>(null);
  let stamped = $state<string | null>(null);
  let floats = $state<{ id: number; player: string; amount: number }[]>([]);
  let catchUp = $state<GameEvent[] | null>(null);
  let animating = $state(false);
  let floatSeq = 0;

  const gs = $derived(game?.state ?? null);
  const me = $derived(game?.participants.find((p) => p.is_me) ?? null);
  const myId = $derived(me?.engine_id ?? null);
  const myPlayer = $derived(gs && myId ? gs.players.find((p) => p.id === myId) : null);
  /*
   * Background music (off unless chosen in Ajustes, and silent with the sounds off): the board's
   * piece, or the moment's while it lasts (soundtrack.ts). It follows what the screen shows, so it
   * changes when the animation gets there, not before. Leaving the game fades it out.
   * If the administration has uploaded tracks for that moment of the board, those (null: still asking which).
   */
  const musicOn = $derived(ui.music && ui.sound);
  const musicBoard = $derived(game ? board?.id ?? game.board_id : null);
  const situation = $derived(situationOf(game, myId));
  let songs = $state<{ id: number; moment: UploadMoment }[] | null>(null);
  $effect(() => {
    if (!musicOn || !musicBoard) return;
    const id = musicBoard;
    songs = null;
    api<{ tracks: { id: number; moment: UploadMoment }[] }>(`/soundtrack/${id}`).then((r) => r.tracks, () => [])
      .then((list) => { if (musicBoard === id) songs = list; });
  });
  const musicTrack = $derived(musicOn && songs ? trackFor(musicBoard, situation) : null);
  $effect(() => setMusic(musicTrack, ui.music_volume / 100, songsFor(songs ?? [], situation), !!songs?.length));
  $effect(() => () => setMusic(null));
  /** «Lo mío» under the board (#151): someone still playing, not a spectator */
  const mine = $derived(me && myPlayer && !myPlayer.bankrupt && !spectating && board ? me : null);
  const current = $derived(game?.participants.find((p) => p.id === game?.current_participant_id) ?? null);
  const winner = $derived(game?.participants.find((p) => p.id === game?.winner_participant_id) ?? null);
  const winnerText = $derived(!winner ? t('game.finished') : winner.is_me ? t('game.winner_you') : t('game.winner', { name: winner.name }));
  const allowed = $derived(new Set(game?.allowed_actions ?? []));
  const lastSeq = $derived(events.length ? events[events.length - 1].seq : 0);
  /** phones, on another tab: something waits for you on the board (your move, a debt, an auction) */
  const boardWaiting = $derived(!!game && game.status === 'active' && !spectating && (game.my_turn || (game.auctions.length > 0 && !game.paused_at)));
  /** phones: the main move goes in a bar fixed above the sections bar */
  const actionBar = $derived(
    !!game && game.status === 'active' && game.my_turn && gs?.phase !== 'raising_funds' &&
      (allowed.has('roll') || allowed.has('end_turn') || allowed.has('buy'))
  );
  /**
   * Phones: a debt, the farolas, a prayer or an auction are answered in a card under the board, which can
   * start below the screen (always on a tablet). Until it is in view, the bar says so and takes you there.
   */
  const task = $derived.by(() => {
    if (!phone || !game || !gs || spectating) return null;
    // it ended while you were in the chat or the history: how, and the next one
    if (game.status === 'finished') return { text: t('game.task_end'), icon: 'trophy', auctions: false };
    if (game.status !== 'active' || actionBar) return null;
    const bids = game.paused_at || me?.autopilot || !myPlayer || myPlayer.bankrupt ? 0 : game.auctions.filter((a) => a.my_bid == null).length;
    const auctions = bids ? { text: t('auction.waiting', { n: bids }), icon: 'gavel', auctions: true } : null;
    if (!game.my_turn) return auctions;
    if (gs.phase === 'raising_funds' && gs.debt) return { text: t('game.task_debt', { n: gs.debt.amount }), icon: 'coins', auctions: false };
    if (gs.phase === 'streetlights') return { text: t('game.task_lamps'), icon: 'night', auctions: false };
    if (gs.phase === 'prayer' && gs.prayer?.player === myId) return { text: t('game.task_prayer'), icon: prayerIcon(idolsHere().length ? ui.idol : null), auctions: false };
    return auctions;
  });
  let taskSeen = $state(false);
  $effect(() => {
    if (!task || !taskEl || typeof IntersectionObserver !== 'function') { taskSeen = false; return; }
    // seen once it rises well above the bars at the bottom, and still seen when you scroll past its start
    const watch = new IntersectionObserver(([e]) => (taskSeen = e.isIntersecting || e.boundingClientRect.top < 0), { rootMargin: '0px 0px -260px 0px' });
    watch.observe(taskEl);
    return () => watch.disconnect();
  });
  let taskEl = $state<HTMLElement | null>(null);
  const taskBar = $derived(!!task && !taskSeen);
  async function goToTask() {
    if (tab !== 'board') { tab = 'board'; await tick(); }
    taskEl?.scrollIntoView({ behavior: reducedMotion() ? 'auto' : 'smooth', block: 'start' });
    taskEl?.focus({ preventScroll: true });
  }
  /**
   * The practice game (v3): advice the first time each thing happens. Read once: «Entendido», or going
   * on with the game without it. Not while something moves (the screen still shows the state of before)
   * nor before the history is here: another piece of advice would take its place, and it would count as read.
   */
  const learnt = memory.read(id);
  let tipsOff = $state(learnt.off);
  let tipsSeen = $state<Tip[]>(learnt.seen);
  const tip = $derived(!game?.practice || !board || !events.length || tipsOff || busy || animating || me?.autopilot ? null : tipFor(game, board, events, new Set(tipsSeen)));
  let barHeight = $state(0);
  let shownTip: Tip | null = null;
  $effect(() => {
    const before = shownTip;
    shownTip = tip;
    if (before && before !== tip) untrack(() => readTip(before));
  });
  function readTip(which: Tip, off = tipsOff) {
    tipsOff = off;
    if (!tipsSeen.includes(which)) tipsSeen = [...tipsSeen, which];
    memory.write(id, tipsOff, tipsSeen);
  }
  // notices (toasts) appear above the bars fixed at the bottom, never over their buttons
  $effect(() => {
    // on the chat tab the box for writing sits above the bars too
    const lift = !phone ? 0 : (actionBar || taskBar ? 140 : 68) + (tab === 'wall' ? 124 : 0);
    document.documentElement.style.setProperty('--toast-lift', `${lift}px`);
    return () => document.documentElement.style.removeProperty('--toast-lift');
  });
  const pendingSquare = $derived(board && gs?.pending_buy ? board.squares.find((s) => s.id === gs.pending_buy) ?? null : null);
  const highlight = $derived.by(() => {
    if (!board || !game) return null;
    for (let i = events.length - 1; i >= 0; i--) {
      // (who won is already said, in big)
      if (events[i].kind === 'game_finished' && game.status === 'finished') continue;
      if (HIGHLIGHT_KINDS.has(events[i].kind)) {
        return ui.narrator ? narrate(events[i], board, game.participants, myId, true) : describeEvent(events[i], board, game.participants, myId, true);
      }
    }
    return null;
  });
  // narrator mode with voice: read each new highlight aloud, once (#57)
  let spokenSeq = -1;
  $effect(() => {
    if (!ui.narrator || !ui.narrator_voice || !board || !game || typeof speechSynthesis === 'undefined') return;
    const ev = [...events].reverse().find((e) => HIGHLIGHT_KINDS.has(e.kind));
    if (!ev || ev.seq <= spokenSeq) return;
    const first = spokenSeq < 0;
    spokenSeq = ev.seq;
    if (first) return; // not what was already on screen when the game opened
    const text = narrate(ev, board, game.participants, myId, false);
    if (!text) return;
    const say = new SpeechSynthesisUtterance(text.replace(/\p{Extended_Pictographic}/gu, ''));
    say.lang = i18n.locale === 'gl' ? 'gl-ES' : 'es-ES';
    speechSynthesis.cancel();
    speechSynthesis.speak(say);
  });
  let propFilter = $state<'mine' | 'free' | 'others'>(spectating ? 'others' : 'mine');
  
  const auctioned = $derived(new Set(Object.values(gs?.auctions ?? {}).map((a) => a.square)));
  /** a trade asked for from «Propiedades»: the trade form opens with it */
  let proposing = $state<{ to: number; square: string } | null>(null);
  const propLists = $derived.by(() => {
    const ownable = board && gs ? board.squares.filter((s) => gs.properties[s.id]) : [];
    return {
      mine: ownable.filter((s) => myId && gs?.properties[s.id]?.owner === myId),
      free: ownable.filter((s) => !gs?.properties[s.id]?.owner),
      others: ownable.filter((s) => gs?.properties[s.id]?.owner && gs.properties[s.id].owner !== myId)
    };
  });
  /** «Libres» goes away once everything has an owner (and comes back if a bankruptcy leaves some free) */
  const PROP_FILTERS = $derived((spectating ? (['others', 'free'] as const) : (['mine', 'free', 'others'] as const)).filter((f) => f !== 'free' || propLists.free.length > 0));
  const propShown = $derived(PROP_FILTERS.some((f) => f === propFilter) ? propFilter : 'others');
  const myProperties = $derived(board && gs && myId ? board.squares.filter((s) => gs.properties[s.id]?.owner === myId) : []);
  const nameOf = (engineId: string | null | undefined) => (engineId ? game?.participants.find((p) => p.engine_id === engineId)?.name ?? null : null);
  const debtTo = $derived(gs?.debt?.creditor ? game?.participants.find((p) => p.engine_id === gs.debt?.creditor)?.name : null);
  /** the history (H1): turns newest first, each told in order, related events in one line (lib/history.ts) */
  const historyGroups = $derived(board && game ? historyTurns(events, board, game.participants, myId) : []);

  const wait = (ms: number) =>
    new Promise((r) => setTimeout(r, reducedMotion() || skipping ? Math.min(ms, 40) : ms * pace()));
  const statePositions = (s: GameState) => Object.fromEntries(s.players.map((p) => [p.id, p.position]));

  // ------------------------------------------------------------------ loading and polling

  /** add events once each, in seq order (the first load and the first live update can overlap) */
  function mergeEvents(current: GameEvent[], incoming: GameEvent[]): GameEvent[] {
    const seen = new Set(current.map((e) => e.seq));
    const fresh = incoming.filter((e) => !seen.has(e.seq));
    if (!fresh.length) return current;
    return [...current, ...fresh].sort((a, b) => a.seq - b.seq);
  }

  async function loadAll() {
    try {
      const g = await api<Game>(src);
      board = g.board ?? board;
      game = g;
      if (g.state) {
        positions = statePositions(g.state);
        lastRoll = g.state.last_roll;
      }
      if (g.status !== 'lobby') {
        events = mergeEvents(events, await api<GameEvent[]>(`${src}/events?before=2147483647&limit=300`));
        const unseen = events.filter((e) => e.seq > g.last_seen_seq && e.player !== g.participants.find((p) => p.is_me)?.engine_id && !QUIET_KINDS.has(e.kind));
        if (g.last_seen_seq > 0 && unseen.length > 0) catchUp = events.filter((e) => e.seq > g.last_seen_seq);
        markSeen();
      }
    } catch (err) {
      const why = errorMessage(err instanceof ApiError ? err.code : undefined);
      if (err instanceof ApiError && err.status === 404) notFound = true;
      // nothing on the screen yet: say it there, with a way to try again, instead of «Cargando…» for ever
      else if (!game || !board) loadError = why;
      else toast(why, 'error');
    }
  }
  async function retryLoad() {
    loadError = null;
    await loadAll();
  }

  function markSeen() {
    if (spectating) return;
    if (document.visibilityState === 'visible') clearGameNotifications(id);
    if (lastSeq && document.visibilityState === 'visible') {
      api(`/games/${id}/seen`, { method: 'POST', body: { seq: lastSeq } }).catch(() => {});
    }
  }

  /** every change to what the screen shows goes through here, one at a time and in order */
  const updates = serialQueue();

  async function poll() {
    if (!game || document.visibilityState !== 'visible') return;
    if (busy || animating || updates.busy) {
      pollAgain = true; // check again once the current action, update or animation ends
      return;
    }
    try {
      await updates.run(async () => {
        if (!game) return;
        const g = await api<Game | null>(`${src}/state?since=${game.activity}`);
        if (!g) return;
        if (game.status === 'lobby' && g.status !== 'lobby') {
          await loadAll();
          return;
        }
        await applyUpdate(g);
      });
    } catch {
      /* transient: the next poll catches up */
    } finally {
      flushPoll();
    }
  }

  /**
   * Show a new server state. The screen keeps showing the previous state (money, owners,
   * history, actions) while the new events are animated one by one, so nobody learns where
   * a piece lands before it gets there; the new state appears when the animation ends.
   */
  async function applyUpdate(g: Game, known: GameEvent[] | null = null) {
    const before = game?.state ?? null;
    const fresh = known ?? (g.status !== 'lobby' ? await api<GameEvent[]>(`${src}/events?after=${lastSeq}`) : []);
    const newOnes = fresh.filter((e) => e.seq > lastSeq);
    // an answer that left the server before one already shown: nothing in it is new
    if (game && g.activity < game.activity && !newOnes.length) return;
    const away = cameBack;
    cameBack = false;
    if (!newOnes.length || !before || !g.state || !board) {
      game = { ...g, board: undefined };
      events = mergeEvents(events, newOnes);
      if (g.state) positions = statePositions(g.state);
      markSeen();
      return;
    }
    // back after a while (or a lot happened): a summary instead of replaying every move
    const others = newOnes.filter((e) => e.player !== myId && !QUIET_KINDS.has(e.kind));
    if ((away && others.length) || newOnes.length > (g.practice ? REPLAY_PRACTICE : REPLAY_MAX)) {
      events = mergeEvents(events, newOnes);
      game = { ...g, board: undefined };
      positions = statePositions(g.state);
      lastRoll = g.state.last_roll;
      if (others.length) catchUp = newOnes;
      markSeen();
      return;
    }
    await playEvents(newOnes, before, g.state);
    game = { ...g, board: undefined };
    markSeen();
    if (before) moneyFloats(before, g.state);
  }

  let pollAgain = false;
  /** more events than this in one update are summarised, not replayed */
  const REPLAY_MAX = 24;
  /** in a practice game, both bots' turns come with your move, and they are there to be watched */
  const REPLAY_PRACTICE = 120;
  /** away from the tab for a while: the next update is a summary (set below) */
  let cameBack = false;
  const AWAY_MS = 20_000;
  onMount(() => {
    let hiddenAt = 0;
    const onVisibility = () => {
      if (document.visibilityState === 'hidden') {
        hiddenAt = Date.now();
        skipping = true; // whatever is animating ends at once: nothing moves or sounds unseen
        stepResolve?.();
      } else if (hiddenAt && Date.now() - hiddenAt >= AWAY_MS) {
        cameBack = true;
      }
    };
    document.addEventListener('visibilitychange', onVisibility);
    const stopVisibility = () => document.removeEventListener('visibilitychange', onVisibility);
    loadAll();
    if (spectating) {
      // not in this game's live stream: look again every few seconds
      const every = setInterval(poll, 10_000);
      return () => { clearInterval(every); stopVisibility(); };
    }
    clearGameNotifications(id);
    // live while on screen: the stream says when this game changed; poll() then fetches it
    const stopLive = liveUpdates((changed) => {
      if (changed === null || changed.includes(id)) poll();
    }, id);
    return () => { stopLive(); stopVisibility(); };
  });

  // ------------------------------------------------------------------ animations

  // pace: "slow" stretches every pause, "step" also waits for a tap after each move
  const pace = () => (ui.speed === 'slow' ? 1.8 : 1);
  let skipping = false;
  let stepWaiting = $state(false);
  let stepResolve: (() => void) | null = null;
  const STEP_KINDS = new Set(['moved', 'card_drawn', 'jail_encounter', 'paid', 'bought', 'went_to_jail', 'auction_opened', 'auction_won', 'built', 'group_built', 'bankrupt']);

  function nextStep() {
    stepResolve?.();
  }
  function skipAnimation() {
    skipping = true;
    stepResolve?.();
  }
  async function stepPause(ev: GameEvent) {
    if (ui.speed !== 'step' || skipping || reducedMotion() || !STEP_KINDS.has(ev.kind)) return;
    stepWaiting = true;
    await new Promise<void>((resolve) => (stepResolve = resolve));
    stepResolve = null;
    stepWaiting = false;
  }

  async function playEvents(list: GameEvent[], before: GameState | null, after: GameState | null) {
    if (!board || !after) return;
    animating = true;
    skipping = document.visibilityState === 'hidden';
    try {
      for (const ev of list) {
        // your own bankruptcy is always explained, even when skipping to the end
        if (ev.kind === 'bankrupt' && ev.player === myId && ev.data.owed != null && ev.data.had != null) {
          bankruptcy = { owed: ev.data.owed, had: ev.data.had, transferred: ev.data.cash_transferred ?? 0, hospital: !!ev.data.streetlights,
            to: ev.data.creditor ? game?.participants.find((p) => p.engine_id === ev.data.creditor)?.name ?? null : null };
        }
        if ((ev.kind === 'prayer_answered' || ev.kind === 'prayer_unanswered') && ev.player === myId) {
          const heard = ev.kind === 'prayer_answered', amount = ev.data.amount ?? 0, idol = idolOf(ev.data.idol), two = !!ev.data.at_once;
          prayed = { heard, amount, find: found(ev.player ?? '', amount, true), idol, two, quip: saying(ev.player ?? '', amount, heard, two, idol),
            to: ev.data.to ? game?.participants.find((p) => p.engine_id === ev.data.to)?.name ?? null : null };
        }
        if (ev.kind === 'streetlights_picked' && ev.player === myId && (ev.data.free || ev.data.outcome !== 'beaten')) {
          nightOut = { outcome: ev.data.tip >= 2500 ? 'vip' : ev.data.outcome, tip: ev.data.tip ?? 0, free: !!ev.data.free,
            amount: ev.data.amount ?? 0, lost: ev.data.lost ?? 0, mortgaged: (ev.data.mortgaged ?? []).length };
        }
        if (skipping) {
          events = mergeEvents(events, [ev]);
          continue;
        }
        if (ev.kind === 'dice_rolled') {
          lastRoll = [ev.data.dice[0], ev.data.dice[1]];
          rolling++;
          play('dice');
          await wait(1050);
        } else if (ev.kind === 'moved' && ev.player) {
          await animateMove(ev.player, ev.data.to, ev.data.steps);
        } else if (ev.kind === 'card_drawn') {
          const deck = board.decks[ev.data.deck];
          const text = cardText(deck?.cards.find((c) => c.id === ev.data.card), ev.seq);
          card = { deck: ev.data.deck, deckName: loc(deck?.name), icon: deckIcon(board.squares, ev.data.deck), text: loc(text), who: game?.participants.find((p) => p.engine_id === ev.player)?.name ?? '' };
          await wait(1200);
        } else if (ev.kind === 'jail_encounter' && game) {
          encounter = { text: describeEvent(ev, board, game.participants, myId) ?? '', drink: !!ev.data.drink };
          await wait(1200);
        } else if (ev.kind === 'repairs' && card && game) {
          // what the repairs card costs, on the card itself: also when it is nothing (#160)
          card = { ...card, note: describeEvent(ev, board, game.participants, myId) };
        } else if (ev.kind === 'bought' || ev.kind === 'auction_won') {
          flash = ev.data.square;
          play('stamp');
        } else if (ev.kind === 'turn_started' && ev.player === myId) {
          flashGameBar();
          playOnce('chime', `turn:${id}:${ev.seq}`); // once, even with the game open in two tabs
        }
        // the history and the board centre only learn about an event once it has been shown
        events = mergeEvents(events, [ev]);
        await stepPause(ev);
      }
    } finally {
      positions = statePositions(after);
      hopping = null;
      animating = false;
      stepWaiting = false;
      flushPoll();
    }
  }

  async function animateMove(player: string, to: number, steps: number | null) {
    const from = positions[player] ?? 0;
    const size = board?.squares.length ?? 40;
    const forward = (to - from + size) % size;
    const count = steps && steps > 0 ? steps : forward > 0 && forward <= 12 ? forward : 0;
    if (!count || reducedMotion()) {
      positions[player] = to;
      await wait(250);
      return;
    }
    for (let k = 1; k <= count; k++) {
      positions[player] = (from + k) % size;
      hopping = null;
      await tick();
      hopping = player;
      play('step');
      await wait(200);
    }
    hopping = null;
    flash = board?.squares[to]?.id ?? null;
  }

  function moneyFloats(before: GameState, after: GameState) {
    for (const p of after.players) {
      const old = before.players.find((x) => x.id === p.id);
      if (!old || old.cash === p.cash) continue;
      const item = { id: ++floatSeq, player: p.id, amount: p.cash - old.cash };
      floats = [...floats, item];
      if (item.amount > 0) play('coin');
      setTimeout(() => (floats = floats.filter((f) => f.id !== item.id)), 1500);
    }
  }

  // ------------------------------------------------------------------ actions

  /** «Noche de farolas» by choice (streetlights_anytime): once per game, on your turn */
  async function goStreetlights() {
    const ok = await askConfirm({ title: t('lamps.go_title'), body: t('lamps.go_body', { salary: gs?.rules.salary ?? 200 }), confirm: t('lamps.go_confirm') });
    if (ok) await act('go_streetlights');
  }

  async function act(type: string, square: string | null = null, choice: number | null = null, extra: Record<string, unknown> = {}) {
    if (!game || busy) return;
    if (gs && takesOver(type, gs)) handEnd();
    busy = true;
    try {
      const r = await api<{ game: Game; events: GameEvent[] }>(`/games/${id}/actions`, {
        method: 'POST',
        body: { type, square, choice, ...extra, version: game.version }
      });
      if (type === 'buy' && pendingSquare) {
        stamped = pendingSquare.id;
        play('stamp');
        await wait(650);
        stamped = null;
      }
      await updates.run(() => applyUpdate(r.game, r.events));
    } catch (err) {
      const code = err instanceof ApiError ? err.code : undefined;
      play('error');
      toast(code === 'stale_version' ? t('err.stale_version') : errorMessage(code), 'error');
      if (code === 'stale_version') await updates.run(loadAll);
    } finally {
      busy = false;
      clearGameNotifications(id); // you just played: the "your turn" notice is stale
      flushPoll();
    }
  }

  // «Terminar el turno solo»: once nothing is left to decide, whatever you did last, it ends in 3 s (lib/autoend.ts)
  let autoEndIn = $state<number | null>(null);
  let ownEnd = $state<number | null>(endsByHand(id));
  const turnDone = $derived(ui.auto_end && game?.status === 'active' && game.my_turn && !me?.autopilot && gs && nothingLeft(gs, allowed) && game.turn_number !== ownEnd ? game.turn_number : null);
  /** something is open on top: the countdown waits until you have read it */
  const reading = $derived(!!(catchUp || card || bankruptcy || nightOut || prayed || rulesOpen || playersOpen || stepWaiting || confirmState.request) || selected !== null);
  $effect(() => {
    if (turnDone === null || busy || animating || reading) return;
    const turn = turnDone;
    let left = AUTO_END_SECONDS;
    autoEndIn = left;
    const timer = setInterval(async () => {
      if (tab === 'trades' && unsent('trade', id)) return; // not while you are writing a trade
      if (--left > 0) { autoEndIn = left; return; }
      clearInterval(timer);
      await act('end_turn');
      // it did not go through (no network...): from here on it is your button, not a try every three seconds
      if (game?.my_turn && game.turn_number === turn) ownEnd = turn;
    }, 1000);
    return () => { clearInterval(timer); autoEndIn = null; };
  });
  /** this turn you end it yourself: you cancelled the countdown or went on with your properties */
  function handEnd() {
    if (!game) return;
    ownEnd = game.turn_number;
    endByHand(id, game.turn_number);
  }

  // playing with the keyboard (lib/keys.ts); not in the chat, where it is easy to think you are already writing
  const keysOn = $derived(ui.shortcuts && !!game?.my_turn && tab !== 'wall' && (!phone || tab === 'board'));
  const sc = (key: string) => (keysOn ? key : undefined);
  let mouse = false; // how the focus got where it is
  let pausedUntil = 0; // a new question waits a little for its answer
  let asked = '';
  $effect(() => {
    const now = [gs?.phase, game?.turn_number, debtTab, busy || animating || reading, game?.auctions.filter((a) => a.my_bid != null).length].join();
    if (asked && now !== asked) pausedUntil = performance.now() + PAUSE_MS;
    if (game) asked = now;
  });
  function onKey(e: KeyboardEvent) {
    const at = document.activeElement;
    const key = gameKey(e, at, mouse);
    if (e.key !== ' ') mouse = false;
    if (!key || !keysOn || busy || animating || reading) return;
    if (tab === 'trades' && unsent('trade', id)) return; // not while you are writing a trade
    const button = document.querySelector<HTMLButtonElement>(`[aria-keyshortcuts="${key}"]:not(:disabled)`);
    if (!button) return;
    e.preventDefault(); // neither scroll nor press again the button clicked last
    if (performance.now() < pausedUntil) return;
    document.documentElement.dataset.keyboard = ''; // a tablet with a keyboard: from now on the keys show
    if (at instanceof HTMLElement) at.blur();
    pressFor(button);
  }

  /** the square whose bid opens by itself: you sent it to auction with the keyboard, and go on with it */
  let bidOn = $state<string | null>(null);
  let bidOpen = $state(false);
  /** Enter is the bid's while one is open: never two buttons with the same key */
  const enterOn = $derived(keysOn && !bidOpen);
  function decline() {
    if (withKey() && gs?.rules.auction_mode !== 'off') bidOn = pendingSquare?.id ?? null;
    act('decline');
  }

  function flushPoll() {
    if (pollAgain && !busy && !animating) {
      pollAgain = false;
      poll();
    }
  }

  // the rematch is set up in «Nueva partida», filled in with this game: rules and who comes can change
  function rematch() {
    goto(`${base}/games/new?revancha=${encodeURIComponent(id)}`);
  }

  async function setAutopilot(on: boolean) {
    if (busy) return;
    busy = true;
    try {
      game = await api<Game>(`/games/${id}/autopilot`, { method: 'POST', body: { on } });
    } catch (err) {
      toast(errorMessage(err instanceof ApiError ? err.code : undefined), 'error');
    } finally {
      busy = false;
    }
  }

  /** on hold: coming back sets it going again, and from here on you play your own turns */
  async function comeBack() {
    if (busy) return;
    busy = true;
    try {
      game = await api<Game>(`/games/${id}/resume`, { method: 'POST' });
    } catch (err) {
      toast(errorMessage(err instanceof ApiError ? err.code : undefined), 'error');
    } finally {
      busy = false;
      flushPoll();
    }
  }

  async function resign() {
    const ok = await askConfirm({ title: t('confirm.resign.title'), body: t('game.resign_confirm'), confirm: t('game.resign'), danger: true });
    if (ok) act('resign');
  }

  async function leavePractice() {
    const ok = await askConfirm({ title: t('practice.leave_title'), body: t('practice.leave_body'), confirm: t('practice.leave'), danger: true });
    if (!ok) return;
    try {
      await api(`/games/${id}/practice`, { method: 'DELETE' });
      goto(`${base}/`);
    } catch (err) {
      toast(errorMessage(err instanceof ApiError ? err.code : undefined), 'error');
    }
  }

  /** the keys of «Lo hago yo»: a number for each thing you can sell or mortgage, in the order of the list */
  const debtKeys = $derived.by(() => {
    let n = 0;
    return Object.fromEntries(myProperties.filter((s) => !gs?.properties[s.id]?.mortgaged)
      .map((s) => [s.id, (game?.square_actions[s.id] ?? []).map(() => (++n <= 9 ? String(n) : undefined))]));
  });
  async function autoLiquidate() {
    const ok = await askConfirm({ title: t('confirm.liquidate.title'), body: t('confirm.liquidate.body'), confirm: t('debt.auto'), danger: true });
    if (ok) act('auto_liquidate');
  }

  const cashOf = (engineId: string) => gs?.players.find((p) => p.id === engineId)?.cash ?? 0;
  const ownedBy = (engineId: string) => (board && gs ? board.squares.filter((s) => gs.properties[s.id]?.owner === engineId) : []);
  const groupColor = (gid?: string | null) => groupColorOf(board, gid);
  // ------------------------------------------------------------------ the administration (#116)

  let adminBusy = $state(false);
  async function adminAction(kind: 'pass-turn' | 'end' | 'archive' | 'unarchive' | 'autopilot-after-timeout' | 'pause' | 'resume' | 'start') {
    if (!game) return;
    const ask = {
      'pass-turn': { title: t('admin.spec.pass_title', { who: current?.name ?? '' }), body: t('admin.spec.pass_body'), confirm: t('admin.spec.pass') },
      end: { title: t('admin.spec.end_title', { name: game.name }), body: t('admin.spec.end_body'), confirm: t('admin.spec.end'), danger: true },
      archive: { title: t('admin.spec.archive_title', { name: game.name }), body: t('admin.spec.archive_body'), confirm: t('admin.spec.archive') },
      unarchive: null,
      resume: null,
      pause: pauseAsk(game.name),
      start: startAsk(game.name),
      'autopilot-after-timeout': { title: t('admin.spec.autopilot_title', { name: game.name }), body: t('admin.spec.autopilot_body'), confirm: t('admin.spec.autopilot') }
    }[kind];
    if (ask && !(await askConfirm(ask))) return;
    adminBusy = true;
    try {
      const g = await api<Game>(`${src}/${kind}`, { method: 'POST' });
      if (g.board) board = g.board;
      await applyUpdate(g);
      const done = { 'pass-turn': 'admin.spec.done_pass', end: 'admin.spec.done_end', archive: 'admin.spec.done_archive', unarchive: 'admin.spec.done_unarchive', 'autopilot-after-timeout': 'admin.spec.done_autopilot', pause: 'admin.pause.done', resume: 'admin.resume.done', start: 'admin.start.done' }[kind];
      toast(t(done), 'good');
    } catch (err) {
      toast(errorMessage(err instanceof ApiError ? err.code : undefined), 'error');
    } finally {
      adminBusy = false;
    }
  }

  async function closeRoom() {
    if (!game || !(await askConfirm(closeAsk(game.name)))) return;
    adminBusy = true;
    try {
      await api(src, { method: 'DELETE' });
      toast(t('admin.close.done'), 'good');
      goto(backHref);
    } catch (err) {
      toast(errorMessage(err instanceof ApiError ? err.code : undefined), 'error');
      adminBusy = false;
    }
  }

  provideSquareOpener((squareId) => {
    if (!board) return;
    catchUp = null;
    selected = board.squares.findIndex((s) => s.id === squareId);
  });
</script>

{#snippet tools()}
  <!-- «Reglas»: what is special about this game, and the way to the manual. On a phone it is an icon in the header -->
  <button class="plain tool rules-btn" onclick={() => (rulesOpen = true)} aria-haspopup="dialog" title={t('game.rules')}>
    <Icon name="book" /><span class="tool-label">{t('game.rules')}</span>
  </button>
{/snippet}

{#snippet stripItem(p: NonNullable<typeof game>['participants'][number])}
  {@const pl = gs?.players.find((x) => x.id === p.engine_id)}
  <span class="strip-item" class:current={p.id === game?.current_participant_id} class:out={pl?.bankrupt}>
    <Piece piece={p.piece} color={p.color} size={22} />
    <span class="strip-name" class:me={p.is_me}>{p.name}</span>
    <span class="num strip-cash">{ptas(cashOf(p.engine_id))}</span>
  </span>
{/snippet}

{#snippet ending()}
  {#if game}<GameEnd {game} title={winnerText} stats={statsHref} onrematch={spectating ? undefined : rematch} />{/if}
{/snippet}

{#snippet playersList()}
  {#if game && gs}
    <ul class="card players">
      {#each game.participants as p (p.id)}
        {@const pl = gs.players.find((x) => x.id === p.engine_id)}
        {@const owned = ownedBy(p.engine_id)}
        <li class:current={p.id === game.current_participant_id} class:out={pl?.bankrupt}>
          <Piece piece={p.piece} color={p.color} size={30} />
          <div class="who">
            <span>{#if p.friend_id != null}<a href="{base}/friends/{p.friend_id}">{p.name}</a>{:else}{p.name}{/if}{p.is_me ? ` (${t('common.you')})` : ''}{#if p.pronouns}<span class="muted small">{' · '}{p.pronouns}</span>{/if}{#if p.username}<span class="muted small">{' · '}@{p.username}</span>{/if}</span>
            <span class="tags">
              {#if p.status === 'dormant'}<span class="badge"><Icon name="moon" /> {t('game.dormant', { g: p.address })}</span>{/if}
              {#if p.is_bot}<BotBadge />{/if}
              {#if p.autopilot}<span class="badge">{t('game.autopilot_badge')}</span>{/if}
              {#if pl?.bankrupt}<span class="badge">{p.status === 'left' ? t('game.left') : t('game.bankrupt')}</span>{/if}
              {#if pl?.in_jail}<span class="badge">{t('game.in_jail')}</span>{/if}
              {#if gs.drinks?.includes(p.engine_id)}<span class="badge" title={t('game.drink_help')}><Icon name="cubata" /> {t('game.drink')}</span>{/if}
              {#if pl?.jail_cards.length}<span class="badge" title={t('game.cards_held', { n: pl.jail_cards.length })}><Icon name="ticket" /> {pl.jail_cards.length}</span>{/if}
            </span>
            <span class="dots">{#each owned as sq (sq.id)}<i style="--c:{groupColor(sq.group)}" class:mort={gs.properties[sq.id]?.mortgaged} title={loc(sq.name)}></i>{/each}</span>
          </div>
          <span class="cash num">{ptas(cashOf(p.engine_id))}
            {#each floats.filter((f) => f.player === p.engine_id) as f (f.id)}
              <span class="float" class:neg={f.amount < 0}>{f.amount > 0 ? '+' : '−'}{Math.abs(f.amount)}</span>
            {/each}
          </span>
        </li>
      {/each}
    </ul>
    {#if game.status === 'active' && !game.paused_at && myPlayer && !myPlayer.bankrupt && me}
      <button class="quiet danger resign" onclick={game.practice ? leavePractice : resign}><Icon name="alert" />{t(game.practice ? 'practice.leave' : 'game.resign')}</button>
    {/if}
  {/if}
{/snippet}

<svelte:window onkeydown={onKey} onpointerdown={() => (mouse = true)} />
<svelte:head><title>{game ? `${game.my_turn && !me?.autopilot ? '● ' : ''}${game.name} · ${APP_NAME}` : APP_NAME}</title></svelte:head>

{#if spectating && game}
  <div class="container">
    <div class="card admin-bar" role="region" aria-label={t('admin.title')}>
      <p class="row"><Icon name="zoom" /> <span>{t('admin.spec.banner')}</span></p>
      {#if game.archived_at}<p class="small">{t('admin.spec.archived')}</p>{/if}
      {#if game.paused_at}<p class="row"><Icon name="pause" /> <span>{t('admin.pause.since', { when: formatDateTime(game.paused_at) })}</span></p>{/if}
      <div class="row wrap">
        <a class="btn small secondary" href={backHref}>{t('admin.spec.back')}</a>
        {#if game.status === 'active'}
          {#if game.paused_at}
            <button class="small" disabled={adminBusy} onclick={() => adminAction('resume')}><Icon name="play" />{t('admin.resume')}</button>
          {:else}
            <button class="small" disabled={adminBusy || animating} onclick={() => adminAction('pass-turn')}>{t('admin.spec.pass')}</button>
            <button class="small secondary" disabled={adminBusy || animating} onclick={() => adminAction('pause')}><Icon name="pause" />{t('admin.pause')}</button>
          {/if}
          {#if !game.settings.autopilot_after_timeout}
            <button class="small secondary" disabled={adminBusy || animating} onclick={() => adminAction('autopilot-after-timeout')}>{t('admin.spec.autopilot')}</button>
          {/if}
          <button class="small quiet danger" disabled={adminBusy || animating} onclick={() => adminAction('end')}><Icon name="alert" />{t('admin.spec.end')}</button>
        {:else if game.status === 'lobby' && !game.archived_at}
          <button class="small" disabled={adminBusy || game.participants.length < 2} onclick={() => adminAction('start')}><Icon name="play" />{t('admin.start')}</button>
          <button class="small quiet danger" disabled={adminBusy} onclick={closeRoom}><Icon name="alert" />{t('admin.close')}</button>
          {#if game.participants.length < 2}<span class="muted small">{t('admin.start.alone')}</span>{/if}
        {:else if game.archived_at}
          <button class="small secondary" disabled={adminBusy} onclick={() => adminAction('unarchive')}>{t('admin.spec.unarchive')}</button>
        {:else}
          <button class="small secondary" disabled={adminBusy} onclick={() => adminAction('archive')}>{t('admin.spec.archive')}</button>
        {/if}
      </div>
    </div>
  </div>
{/if}

{#if game?.paused_at && !spectating}
  <div class="container">
    <div class="card paused" role="status">
      <p class="row"><Icon name="pause" /> <strong>{t('game.paused')}</strong></p>
      <p>{t(me && myPlayer && !myPlayer.bankrupt ? 'game.paused_text' : 'game.paused_out')}</p>
      {#if me && myPlayer && !myPlayer.bankrupt}<button disabled={busy} onclick={comeBack}><Icon name="play" />{t('game.come_back')}</button>{/if}
    </div>
  </div>
{/if}

{#if notFound}
  <div class="narrow stack center missing">
    <h1>{t('game.gone')}</h1>
    <p>{t('game.gone_text')}</p>
    <p><a class="btn secondary" href={backHref}><Icon name="back" />{t(spectating ? 'admin.spec.back' : 'notfound.home')}</a></p>
  </div>
{:else if loadError && (!game || !board)}
  <div class="narrow stack center missing">
    <h1>{t('game.load_failed')}</h1>
    <p role="alert">{loadError}</p>
    <p class="row"><button onclick={retryLoad}>{t('common.retry')}</button><a class="btn secondary" href={backHref}><Icon name="back" />{t(spectating ? 'admin.spec.back' : 'notfound.home')}</a></p>
  </div>
{:else if !game || !board}
  <p class="center muted" style="margin-top:20vh">{t('common.loading')}</p>
{:else if game.status === 'lobby' && spectating}
  <div class="narrow"><div class="card stack">
    <h1>{game.name}</h1>
    <ul class="plain-list">{#each game.participants as p (p.id)}<li class="row"><Piece piece={p.piece} color={p.color} size={24} /> {p.name}</li>{/each}</ul>
  </div></div>
{:else if game.status === 'lobby'}
  <Lobby {game} {board} onchange={(g) => { board = g.board ?? board; game = g; if (g.status !== 'lobby') loadAll(); }} />
{:else if gs}
  <div class="layout container" class:has-bar={actionBar || !!task} class:has-tip={!!tip} class:on-board={phone && tab === 'board'} class:on-panel={phone && tab !== 'board'} data-animating={animating} inert={playersOpen && phone}>
    <section class="board-col" id="board-col">
      <!-- on a phone it goes first: under the board nobody would see it -->
      {#if game.status === 'finished' && !game.practice && phone}<div class="ending" tabindex="-1" bind:this={taskEl} role="group" aria-label={t('game.finished')}>{@render ending()}</div>{/if}
      <div class="head">
        <div class="row">{@render tools()}</div>
      </div>
      {#snippet dice()}<Dice roll={lastRoll} {rolling} />{/snippet}
      {#snippet neonNote()}
        {#if game?.status === 'finished'}<p class="big">{winnerText}</p>{/if}
        {#if highlight && board}<p><RichText text={highlight} {board} /></p>{/if}
      {/snippet}
      <Board {board} state={gs} participants={game.participants} {positions} activeId={gs.players[gs.current]?.id ?? null}
        {hopping} {flash} onselect={(i) => (selected = i)}>
        {#snippet center()}
          {#if board?.id === 'boyberry'}
            <NeonCentre decks={[deckIcon(board.squares, 'chance'), deckIcon(board.squares, 'community')]} dice={lastRoll ? dice : undefined}
              children={highlight || game?.status === 'finished' ? neonNote : undefined} />
          {:else}
            <div class="logo"><svg class="seal" aria-hidden="true"><use href="#i-seal" /></svg>{APP_NAME}</div>
            {#if game?.status === 'finished'}
              <p class="big">{winnerText}</p>
            {/if}
            {#if lastRoll}
              <!-- the dice take the decks' place, so they never cover the texts around them -->
              <div class="dice-inline"><Dice roll={lastRoll} {rolling} /></div>
            {:else}
              <div class="decks" aria-hidden="true">
                <span class="deck a"><Icon name={deckIcon(board?.squares ?? [], 'chance')} size="2.2em" /></span>
                <span class="deck b"><Icon name={deckIcon(board?.squares ?? [], 'community')} size="2.2em" /></span>
              </div>
            {/if}
            {#if highlight && board}<p class="highlight"><RichText text={highlight} {board} /></p>{/if}
          {/if}
        {/snippet}
      </Board>
      <!-- under the board: what is yours (#151) and, on a phone, everyone else's money; a tap opens the detail -->
      {#if mine}
        <button type="button" class="strip has-mine" aria-haspopup={phone ? 'dialog' : undefined}
          onclick={() => (phone ? (playersOpen = true) : chooseTab('players'))}>
          <MineRow board={board!} state={gs} player={mine.engine_id} name={mine.name} piece={mine.piece} color={mine.color}
            cash={cashOf(mine.engine_id)} cards={myPlayer?.jail_cards.length ?? 0} />
          <span class="others">
            {#each game.participants.filter((p) => !p.is_me) as p (p.id)}
              {@render stripItem(p)}
            {/each}
          </span>
        </button>
      {:else}
        <button type="button" class="strip" aria-haspopup="dialog" onclick={() => (playersOpen = true)}>
          {#each game.participants as p (p.id)}
            {@render stripItem(p)}
          {/each}
        </button>
      {/if}
    </section>

    <section class="side" class:chat={tab === 'wall'}>
      {#if tip}<PracticeTip {tip} over={phone && (actionBar || taskBar) ? barHeight + 4 : 0} onread={() => readTip(tip)} onoff={() => readTip(tip, true)} />{/if}
      {#if task && !task.auctions && !(game.status === 'finished' && !game.practice)}<div class="task-mark" tabindex="-1" bind:this={taskEl} role="group" aria-label={task.text}></div>{/if}
      {#if game.status === 'finished' && game.practice && !spectating}
        <PracticeEnd how={outcomeOf(game, events)} />
      {:else if game.status === 'finished' && !phone}
        {@render ending()}
      {/if}

      {#if game.my_turn && gs.phase === 'prayer' && gs.prayer && gs.prayer.player === myId}
        {@const pr = gs.prayer}
        <PrayerCard questions={pr.questions} amount={pr.debt.amount} to={nameOf(pr.debt.creditor)} busy={busy || animating}
          onpray={(answers, idol) => { play('pray'); act('pray', null, null, idol ? { answers, idol } : { answers }); }} ondecline={() => act('decline_prayer')} />
      {/if}
      {#if gs.prayer?.status === 'praying' && !game.paused_at}
        {@const pr = gs.prayer}
        <PrayingCard mine={pr.player === myId} who={nameOf(pr.player) ?? ''} idol={idolOf(pr.idol)} until={pr.until} amount={pr.debt.amount} to={nameOf(pr.debt.creditor)}
          questions={pr.questions} answers={pr.answers} />
      {/if}

      {#if game.my_turn && gs.phase === 'streetlights' && gs.debt}
        <StreetlightsCard amount={gs.debt.amount} free={false} missing={Math.max(0, gs.debt.amount - (myPlayer?.cash ?? 0))} to={debtTo ?? null}
          busy={busy || animating} onpick={(n) => act('pick_streetlight', null, n)} />
      {/if}

      {#if game.my_turn && gs.phase === 'streetlights' && !gs.debt}
        <StreetlightsCard amount={0} missing={0} to={null} free salary={gs.rules.salary}
          busy={busy || animating} onpick={(n) => act('pick_streetlight', null, n)} />
      {/if}

      {#if game.my_turn && gs.phase === 'raising_funds' && gs.debt}
        {@const preview = game.liquidation_preview}
        {@const cash = myPlayer?.cash ?? 0}
        <div class="card stack debt">
          <h2>{t('debt.title')}</h2>
          <p>{t('debt.head', { amount: gs.debt.amount, to: debtTo, cash })}{#if cash < gs.debt.amount}{' · '}<strong class="short">{t('debt.short_inline', { n: gs.debt.amount - cash })}</strong>{/if}</p>
          <!-- two ways to pay: the bank does it (first, with exactly what it would do) or you choose -->
          <div class="debt-tabs tabline" role="tablist" data-slides aria-label={t('debt.how')}>
            {#each ['bank', 'me'] as const as d (d)}
              <button role="tab" id="debt-tab-{d}" aria-controls="debt-panel" aria-selected={debtTab === d} onclick={() => (debtTab = d)} aria-keyshortcuts={debtTab === d ? undefined : sc(t(`key.debt_${d}`))}>{t(`debt.tab_${d}`)}{#if keysOn && debtTab !== d}<KeyHint k={t(`key.debt_${d}`)} />{/if}</button>
            {/each}
          </div>
          <div class="debt-panel" id="debt-panel" role="tabpanel" aria-labelledby="debt-tab-{debtTab}">
            {#if debtTab === 'bank'}
              {#if preview}
                <p class="small muted">{t('debt.preview_note')}</p>
                <ol class="steps">
                  {#each preview.steps as st, i (i)}
                    <li><span><RichText text={t(st.kind === 'mortgage' ? 'debt.step_mortgage' : 'debt.step_sell', { sq: CHIP(st.square) })} board={board!} /></span><b class="plus num">+{groupThousands(st.amount)}</b></li>
                  {/each}
                </ol>
                <dl class="sum num">
                  <dt>{t('debt.sum_have')}</dt><dd>{groupThousands(preview.cash)}</dd>
                  <dt>{t('debt.sum_raised')}</dt><dd class="plus">+{groupThousands(preview.raised)}</dd>
                  <dt>{debtTo ? t('debt.sum_pay_to', { to: debtTo }) : t('debt.sum_pay')}</dt><dd class="minus">−{groupThousands(preview.debt)}</dd>
                  <dt class="total">{t('debt.sum_left')}</dt><dd class="total">{t('common.pesetas', { n: preview.left })}</dd>
                </dl>
                <ul class="consequences small">
                  {#if preview.mortgaged.length}
                    <li><RichText text={t('debt.no_rent', { list: preview.mortgaged.map((id) => CHIP(id)).join(', ') })} board={board!} /></li>
                    <li>{t('debt.get_back', { n: preview.unmortgage_cost })}</li>
                  {/if}
                  {#if !preview.steps.some((st) => st.kind === 'sell')}<li>{t('debt.houses_kept')}</li>{/if}
                </ul>
              {:else}
                <p class="small">{t('confirm.liquidate.body')}</p>
              {/if}
              <button disabled={busy || animating} onclick={autoLiquidate} aria-keyshortcuts={sc(t('key.debt_bank'))}>{t('debt.auto')}{#if keysOn}<KeyHint k={t('key.debt_bank')} />{/if}</button>
            {:else}
              <div class="progress" aria-hidden="true"><i style="width:{Math.min(100, (cash / gs.debt.amount) * 100)}%"></i></div>
              <p class="small">{t('debt.progress', { have: cash, of: gs.debt.amount })}</p>
              {#each myProperties.filter((s) => !gs?.properties[s.id]?.mortgaged) as sq (sq.id)}
                {@const acts = game.square_actions[sq.id] ?? []}
                <div class="prop-row">
                  <span class="row"><i class="dot" style="--c:{groupColor(sq.group)}"></i><RichText text={CHIP(sq.id)} board={board!} />{#if gs.properties[sq.id]?.level}<span class="muted small">{t('game.level', { n: gs.properties[sq.id].level })}</span>{/if}</span>
                  {#if acts.length}
                    <SquareActions {board} state={gs} squareId={sq.id} actions={acts} keys={keysOn ? debtKeys[sq.id] : undefined} busy={busy || animating} onact={(a, s) => act(a, s)} />
                  {:else}
                    <p class="small muted">{t('debt.locked')}</p>
                  {/if}
                </div>
              {/each}
              {#if allowed.has('pay_debt')}<button disabled={busy || animating} onclick={() => act('pay_debt')} aria-keyshortcuts={enterOn ? 'Enter' : undefined}>{t('debt.pay', { amount: gs.debt.amount })}{#if enterOn}<KeyHint k="Enter" />{/if}</button>{/if}
            {/if}
          </div>
          {#if game.turn_deadline}<p class="muted small">{t('debt.deadline', { when: formatDateTime(game.turn_deadline) })}</p>{/if}
        </div>
      {:else if game.my_turn}
        <div class="card stack actions">
          {#if gs.phase === 'in_jail'}<p class="small">{t('game.in_jail_hint')}</p>{/if}
          {#if stamped && board}
            <TitleDeed {board} square={board.squares.find((s) => s.id === stamped)!} stamped />
          {:else if allowed.has('buy') && pendingSquare}
            <TitleDeed {board} square={pendingSquare} />
            <SquareHints {board} state={gs} me={myId} squareId={pendingSquare.id} participants={game.participants} rent={false} />
            <div class="two cta">
              <button class="big" disabled={busy || animating || (myPlayer?.cash ?? 0) < (pendingSquare.price ?? 0)} onclick={() => act('buy')} aria-keyshortcuts={sc('1')}>
                {t('game.buy_short', { price: pendingSquare.price })}{#if keysOn}<KeyHint k="1" />{/if}
              </button>
              <button class="big secondary" disabled={busy || animating} onclick={decline} aria-keyshortcuts={sc('2')}>
                {gs.rules.auction_mode === 'off' ? t('game.decline') : t('game.auction_it')}{#if keysOn}<KeyHint k="2" />{/if}
              </button>
            </div>
          {/if}
          {#if allowed.has('roll')}
            <button class="big cta" disabled={busy || animating} onclick={() => act('roll')} aria-keyshortcuts={sc('Space')}>
              <Icon name="dice" /> {gs.extra_roll ? t('game.roll_again') : t('game.roll')}{#if keysOn}<KeyHint k="Space" />{/if}
            </button>
          {/if}
          {#if allowed.has('pay_jail_fine')}<button class="secondary" disabled={busy || animating} onclick={() => act('pay_jail_fine')} aria-keyshortcuts={sc('1')}>{t('game.pay_fine', { n: gs.rules.jail_fine })}{#if keysOn}<KeyHint k="1" />{/if}</button>{/if}
          {#if allowed.has('use_jail_card')}<button class="secondary" disabled={busy || animating} onclick={() => act('use_jail_card')} aria-keyshortcuts={sc('2')}>{t('game.use_card')}{#if keysOn}<KeyHint k="2" />{/if}</button>{/if}
          {#if autoEndIn !== null && !phone}
            <p class="row auto-end" role="status">
              {t('game.auto_end_in', { n: autoEndIn })}
              <button class="small secondary" onclick={handEnd}>{t('common.cancel')}</button>
            </p>
          {/if}
          {#if allowed.has('end_turn')}<button class="ria cta" disabled={busy || animating} onclick={() => act('end_turn')} aria-keyshortcuts={enterOn ? 'Enter' : undefined}>{t('game.end_turn')} <Icon name="next" />{#if enterOn}<KeyHint k="Enter" />{/if}</button>{/if}
          {#if allowed.has('go_streetlights')}
            <button class="secondary lamps-go" disabled={busy || animating} onclick={goStreetlights}><Icon name="night" /> {t('lamps.go')}</button>
          {/if}
          {#if !game.practice}<p class="muted small">{t('game.auto_soon')}</p>{/if}
        </div>
      {/if}

      <!-- what waits for an answer goes before the settings -->
      {#if task?.auctions}<div class="task-mark" tabindex="-1" bind:this={taskEl} role="group" aria-label={task.text}></div>{/if}
      {#if !game.paused_at}<AuctionList {game} {board} bind:go={bidOn} bind:bid={bidOpen} onchanged={(g) => applyUpdate(g)} />{/if}

      <!-- one line, on or off, always here: what it does in a few words, the rest in the manual -->
      {#if game.status === 'active' && !game.paused_at && myPlayer && !myPlayer.bankrupt && me && (!game.practice || me.autopilot)}
        <div class="autopilot" class:auto-on={me.autopilot}>
          <label class="check">
            <input type="checkbox" checked={me.autopilot} disabled={busy} onchange={(e) => setAutopilot(e.currentTarget.checked)} aria-describedby="autopilot-help" />
            <span>{t('game.autopilot')}</span>
          </label>
          <span id="autopilot-help" class="muted small">{t(me.autopilot_reason === 'timeout' ? 'game.autopilot_timeout' : 'game.autopilot_help')}</span>
        </div>
      {/if}

      <div class="tabs" data-dock role="tablist" aria-label={t('game.sections')} tabindex="-1" onkeydown={tabKeys}>
        {#each TABS as key (key)}
          <button class="tab" role="tab" id="tab-{key}" aria-controls={key === 'board' ? 'board-col' : 'tabpanel'} class:active={tab === key} aria-selected={tab === key}
            tabindex={tab === key ? 0 : -1} onclick={() => chooseTab(key)}>
            <Icon name={TAB_ICON[key]} /><span class="tab-label">{t(TAB_LABEL[key])}</span>{#if key === 'board' && boardWaiting && tab !== 'board'}<span class="count dot" aria-label={t('game.board_waiting')}></span>{/if}{#if key === 'trades' && game.trades_pending.incoming}<span class="count">{game.trades_pending.incoming}</span>{/if}{#if key === 'wall' && game.unread_messages}<span class="count" aria-label={t('games.messages', { n: game.unread_messages })}>{game.unread_messages}</span>{/if}
          </button>
        {/each}
      </div>

      <div role="tabpanel" id="tabpanel" aria-labelledby="tab-{tab}">
      {#if tab === 'players'}
        {@render playersList()}
      {:else if tab === 'props'}
        <div class="card stack">
          {#if PROP_FILTERS.length > 1}<div class="seg" role="radiogroup" aria-label={t('props.filter')}>
            {#each PROP_FILTERS as f (f)}
              <button type="button" role="radio" aria-checked={propShown === f} class="choice" class:on={propShown === f} onclick={() => (propFilter = f)}>
                {t(`props.${f}`)} <span class="muted">({propLists[f].length})</span>
              </button>
            {/each}
          </div>{/if}
          {#if propShown === 'mine'}
            {#if gs.rules.off_turn_management !== false && !game.my_turn}<p class="muted small">{t('game.off_turn_hint')}</p>{/if}
            {#if myProperties.length === 0}
              <p class="muted">{t('game.no_properties')}</p>
            {:else}
              {@const mortgaged = myProperties.filter((sq) => gs?.properties[sq.id]?.mortgaged)}
              <p class="small props-summary">{t('props.summary', { n: myProperties.length, m: mortgaged.length, cost: mortgaged.reduce((sum, sq) => sum + unmortgageCost(sq, gs!.rules), 0) })}</p>
              {#if myId && ui.props_view && ui.props_view !== 'list'}
                <PropsView {game} board={board!} me={myId} view={ui.props_view} busy={busy || animating} cantrade={game.status === 'active' && !!myPlayer && !myPlayer.bankrupt}
                  onact={(a, s) => act(a, s)} onopen={(id) => (selected = board!.squares.findIndex((x) => x.id === id))}
                  onpropose={(to, square) => { proposing = { to, square }; chooseTab('trades'); }} />
              {:else}
              {#each myProperties as sq (sq.id)}
                {@const prop = gs.properties[sq.id]}
                {@const step = sq.group && myProperties.find((x) => x.group === sq.group) === sq ? game.group_builds?.[sq.group] : undefined}
                {#if step}<GroupBuild {board} named group={sq.group!} {step} busy={busy || animating} onact={(a, s) => act(a, s)} />{/if}
                <div class="prop-row" class:mortgaged-row={prop.mortgaged}>
                  <button class="plain sq-row" onclick={() => (selected = board!.squares.indexOf(sq))}>
                    <span class="sq-text"><i class="dot" class:hollow={prop.mortgaged} style="--c:{groupColor(sq.group)}"></i>{loc(sq.name)}
                    {#if prop.mortgaged}<span class="mort-tag"><Icon name="coins" size="1em" />{t('game.mortgaged')}</span>{:else if prop.level}<span class="muted small">{t('game.level', { n: prop.level })}</span>{/if}</span>
                    <Icon name="next" />
                  </button>
                  {#if (game.square_actions[sq.id] ?? []).length}
                    <SquareActions {board} state={gs} squareId={sq.id} actions={game.square_actions[sq.id]} busy={busy || animating} onact={(a, s) => act(a, s)} />
                  {/if}
                </div>
              {/each}
              {/if}
            {/if}
          {:else}
            {#if propLists[propShown].length === 0}
              <p class="muted">{t('props.none_others')}</p>
            {/if}
            <ul class="plain-list">
              {#each propLists[propShown] as sq (sq.id)}
                {@const prop = gs.properties[sq.id]}
                {@const owner = game.participants.find((p) => p.engine_id === prop?.owner)}
                <li class:mortgaged-row={prop?.mortgaged}>
                  <button class="plain sq-row" onclick={() => (selected = board!.squares.indexOf(sq))}>
                    <span class="sq-text"><i class="dot" class:hollow={prop?.mortgaged} style="--c:{groupColor(sq.group)}"></i>{loc(sq.name)}
                    <span class="muted small">
                      {#if propShown === 'free'}{t('game.price', { n: sq.price ?? 0 })}{:else}{owner?.name ?? '—'}{#if prop?.level && !prop.mortgaged}{' · '}{t('game.level', { n: prop.level })}{/if}{/if}
                    </span>
                    {#if prop?.mortgaged}<span class="mort-tag"><Icon name="coins" size="1em" />{t('game.mortgaged')}</span>{/if}
                    {#if auctioned.has(sq.id)}<span class="badge warn">{t('auction.title')}</span>{/if}</span>
                    <Icon name="next" />
                  </button>
                </li>
              {/each}
            </ul>
          {/if}
        </div>
      {:else if tab === 'wall'}
        <Wall {game} board={board!} visible={tab === 'wall'} onread={() => game && (game = { ...game, unread_messages: 0 })} />
      {:else if tab === 'trades'}
        <div class="card"><TradePanel {game} {board} propose={proposing} onproposed={() => (proposing = null)} onchanged={(g) => (g ? applyUpdate(g) : poll())} /></div>
      {:else}
        <div class="card history">
          {#if !game.practice}<a class="btn secondary to-stats" href={statsHref}><Icon name="spark" />{t('gs.short')}</a>{/if}
          {#each historyGroups as group, gi (gi)}
            {@const whose = game.participants.find((p) => p.engine_id === group.player)}
            <section class:my-turn={group.mine}>
              <div class="turn-head">
                <h3>{#if whose}<Piece piece={whose.piece} color={whose.color} size={20} />{/if}{group.title}</h3>
                {#if group.balances.length}
                  <p class="balances">
                    {#each group.balances as b (b.me)}
                      {@const text = t('hist.balance', { n: b.n, abs: groupThousands(Math.abs(b.n)) })}
                      <span class="balance" class:me={b.me} title={t('hist.balance_label', { text: `${b.who} ${text}` })}><span class="whose">{b.who}</span> <b class="num" class:plus={b.n > 0} class:minus={b.n < 0}>{text}</b></span>
                    {/each}
                  </p>
                {/if}
              </div>
              <ul>
                {#each group.lines as { ev, text, money, mine } (ev.seq)}
                  <li class:mine class:marked={EVENT_ICON[ev.kind]} title={formatDateTime(ev.at)}>
                    {#if EVENT_ICON[ev.kind]}<span class="ev-icon"><Icon name={ev.kind.startsWith('prayer_') ? prayerEventIcon(ev.kind, ev.data.idol) : EVENT_ICON[ev.kind]} size={ev.data.idol ? '1.6em' : undefined} /></span>{/if}<RichText {text} board={board!} />{#if money != null}{' '}<b class="money num" class:plus={money > 0} class:minus={money < 0}>{money > 0 ? '+' : money < 0 ? '−' : '±'}{groupThousands(Math.abs(money))}</b>{/if}{#if ev.auto}{' '}<span class="badge warn">{t('ev.auto')}</span>{/if}
                  </li>
                {/each}
              </ul>
            </section>
          {/each}
        </div>
      {/if}
      </div>
    </section>
  </div>

  {#if actionBar}
    <!-- phones: the main move always at hand, right above the sections bar (proposal A, #24) -->
    <div class="actionbar" bind:offsetHeight={barHeight} role="group" aria-label={t('game.your_turn')} inert={playersOpen && phone}>
      {#if allowed.has('buy') && pendingSquare && !stamped}
        <button disabled={busy || animating || (myPlayer?.cash ?? 0) < (pendingSquare.price ?? 0)} onclick={() => act('buy')}>{t('game.buy_short', { price: pendingSquare.price })}</button>
        <button class="secondary" disabled={busy || animating} onclick={decline}>{gs.rules.auction_mode === 'off' ? t('game.decline') : t('game.auction_it')}</button>
      {:else if allowed.has('roll')}
        <button disabled={busy || animating} onclick={() => act('roll')}><Icon name="dice" /> {gs.extra_roll ? t('game.roll_again') : t('game.roll')}</button>
      {:else if allowed.has('end_turn')}
        <button class="ria" disabled={busy || animating} onclick={() => act('end_turn')}>{t('game.end_turn')} {#if autoEndIn !== null}<span class="num" aria-hidden="true">({autoEndIn})</span>{:else}<Icon name="next" />{/if}</button>
        {#if autoEndIn !== null}<button class="secondary stop" onclick={handEnd}>{t('common.cancel')}</button>{#if phone}<span class="for-reader" role="status">{t('game.auto_end_in', { n: AUTO_END_SECONDS })}</span>{/if}{/if}
      {/if}
    </div>
  {/if}
  {#if taskBar && task}
    <div class="actionbar" bind:offsetHeight={barHeight} role="group" aria-label={task.auctions ? t('auction.many', { n: game.auctions.length }) : game.status === 'finished' ? t('game.finished') : t('game.your_turn')} inert={playersOpen && phone}>
      <button onclick={goToTask}><Icon name={task.icon} /> {task.text}</button>
    </div>
  {/if}
  {#if stepWaiting}
    <div class="stepbar" role="group" aria-label={t('game.step_label')} inert={playersOpen && phone}>
      <!-- svelte-ignore a11y_autofocus -->
      <button autofocus onclick={nextStep}>{t('game.step_next')} ▸</button>
      <button class="secondary" onclick={skipAnimation}>{t('game.step_skip')}</button>
    </div>
  {/if}
  {#if rulesOpen && game}
    <RulesSheet rules={gs.rules} turnMinutes={game.settings.turn_timeout_minutes} onclose={() => (rulesOpen = false)} />
  {/if}
  {#if playersOpen && phone}
    <Sheet label={t('game.players')} onclose={() => (playersOpen = false)}>
      <div class="sheet-head"><h2>{t('game.players')}</h2><button class="secondary small" onclick={() => (playersOpen = false)}>{t('common.close')}</button></div>
      {@render playersList()}
    </Sheet>
  {/if}
  {#if selected !== null}
    <SquareSheet {board} state={gs} participants={game.participants} index={selected} me={myId} {busy}
      actions={game.square_actions[board.squares[selected].id] ?? []} groupBuild={game.group_builds?.[board.squares[selected].group ?? '']} onact={(a, s) => act(a, s)} onclose={() => (selected = null)} />
  {/if}
  {#if encounter}<EncounterReveal {...encounter} onclose={() => (encounter = null)} />{/if}
  {#if card}<CardReveal {...card} onclose={() => (card = null)} />{/if}
  {#if bankruptcy}<BankruptNotice {...bankruptcy} onclose={() => (bankruptcy = null)} />{/if}
  {#if nightOut}<StreetlightsResult {...nightOut} onclose={() => (nightOut = null)} />{/if}
  {#if prayed}<PrayerResult {...prayed} onclose={() => (prayed = null)} />{/if}
  {#if catchUp && board}
    <CatchUp events={catchUp} {board} participants={game.participants} me={myId} onclose={() => (catchUp = null)} />
  {/if}
{/if}

<style>
  /* minmax(0, 1fr): on a phone the column never grows past the screen (no sideways scroll) */
  .layout { display: grid; grid-template-columns: minmax(0, 1fr); gap: 16px; }
  @media (min-width: 900px) {
    .layout { grid-template-columns: minmax(0, 1.35fr) minmax(320px, 1fr); align-items: start; }
    .side { position: sticky; top: calc(var(--top-chrome, 72px) + 8px); max-height: calc(100dvh - var(--top-chrome, 72px) - 16px); overflow: auto; padding: 0 var(--bar-gap) 8px 0; }
    /* the chat fills what is left of the column, so the box to write is always in view and only the
       messages scroll (no scroll inside a scroll) */
    .side.chat { display: flex; flex-direction: column; }
    .side.chat > :global(*) { flex-shrink: 0; }
    .side.chat > #tabpanel { flex: 1 1 auto; flex-shrink: 1; min-height: 300px; display: flex; flex-direction: column; }
    .side.chat > #tabpanel > :global(.wall) { flex: 1 1 auto; min-height: 0; --wall-list-max: none; }
  }
  .board-col { position: relative; min-width: 0; }
  .head { margin-bottom: 8px; }
  .tool { width: 36px; height: 36px; display: inline-grid; place-items: center; border-radius: 10px; color: var(--muted); background: var(--surface); border: 1px solid var(--line); }
  .tool.rules-btn { width: auto; padding: 0 12px; gap: 6px; display: inline-flex; align-items: center; color: var(--text); font-weight: 600; }
  .ending { margin-bottom: 12px; outline: none; }
  .side { display: grid; grid-template-columns: minmax(0, 1fr); gap: 12px; min-width: 0; align-content: start; }
  .debt { border-left: 4px solid var(--bad); }
  .debt h2, .debt p { margin: 0; }
  .debt .short { color: var(--bad); }
  .debt-panel { display: grid; gap: 8px; }
  .debt-panel > button { justify-self: start; }
  .steps { margin: 0; padding-left: 22px; display: grid; gap: 4px; }
  .steps li { display: flex; justify-content: space-between; gap: 8px; border-bottom: 1px dashed var(--line); padding-bottom: 3px; }
  .plus { color: var(--good); }
  .minus { color: var(--bad); }
  .sum { display: grid; grid-template-columns: 1fr auto; gap: 2px 12px; margin: 0; background: var(--surface-2); border-radius: var(--radius-sm, 6px); padding: 8px 10px; }
  .sum dt, .sum dd { margin: 0; }
  .sum dd { text-align: right; font-weight: 700; }
  .sum .total { border-top: 1.5px solid var(--text); padding-top: 3px; font-weight: 800; }
  .consequences { margin: 0; padding-left: 18px; display: grid; gap: 2px; }
  .progress { height: 10px; border: 1.5px solid var(--text); border-radius: 3px; overflow: hidden; background: var(--surface-2); }
  .progress i { display: block; height: 100%; background: var(--good); transition: width 0.3s; }
  .two { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; }
  .two .big { font-size: 1rem; }
  .logo { display: inline-flex; align-items: center; gap: 0.25em; }
  .logo .seal { width: 0.95em; height: 0.95em; flex: none; }
  .logo { font-family: var(--f-display); font-weight: var(--display-weight); text-transform: var(--display-case); font-size: 2.6em; color: var(--accent); line-height: 1; }
  :global(:root[data-skin='tradicional']) .logo { background: var(--surface); border: 2px solid var(--board-line); padding: 0.15em 0.5em 0.05em; transform: rotate(-4deg); box-shadow: 3px 3px 0 var(--board-line); color: var(--accent); }
  .big { font-size: 1.2em; font-weight: 800; margin: 0; }
  .highlight { margin: 0; max-width: 100%; color: var(--muted); overflow-wrap: anywhere; }
  .decks { display: flex; gap: 10%; width: 64%; justify-content: center; }
  .dice-inline { display: flex; justify-content: center; min-height: 3.4em; }
  .deck { flex: 1; max-width: 36%; aspect-ratio: 1.45; border-radius: 6px; display: grid; place-items: center; box-shadow: 2px 2px 0 rgb(0 0 0 / 0.15), 4px 4px 0 rgb(0 0 0 / 0.08); }
  .deck.a { color: var(--deck-a-ink); --icon: var(--deck-a-ink); background: var(--deck-a); transform: rotate(-6deg); }
  .deck.b { color: var(--deck-b-ink); --icon: var(--deck-b-ink); background: var(--deck-b); transform: rotate(5deg); }
  .deck :global(svg) { --icon-2: currentColor; --icon-fill: transparent; color: currentColor; }
  :global(:root[data-skin='rua']) .deck { background: transparent; color: var(--text); border: 1px solid var(--text); box-shadow: none; transform: none; }
  :global(:root[data-skin='rua']) .deck :global(svg) { color: var(--text); --icon: var(--text); }
  :global(:root[data-skin='tradicional']) .deck { border: 2px solid var(--board-line); box-shadow: 3px 3px 0 var(--board-line); }
  .seg { display: flex; flex-wrap: wrap; gap: 10px 8px; }
  /* the look is in app.css (.choice); here only the size */
  :global(:root[data-skin]) .seg button { min-height: 40px; padding: 6px 12px; font-size: 0.85rem; }
  .plain-list { list-style: none; margin: 0; padding: 0; display: grid; gap: 2px; }
  .admin-bar { display: grid; gap: 8px; margin-top: 12px; border-left: 4px solid var(--accent-2); }
  .admin-bar p { margin: 0; }
  .paused { display: grid; gap: 8px; justify-items: start; margin-top: 12px; border-left: 4px solid var(--accent); }
  .paused p { margin: 0; }
  .wrap { flex-wrap: wrap; }
  .stepbar { position: fixed; left: 50%; bottom: max(16px, env(safe-area-inset-bottom)); transform: translateX(-50%); z-index: 30;
    display: flex; gap: 8px; padding: 8px; background: var(--surface); border: 1px solid var(--line); border-radius: var(--radius-choice); box-shadow: var(--shadow); }
  .auto-end { gap: 8px; }
  .tabs { display: flex; gap: 4px; background: var(--surface-2); border-radius: var(--radius-choice); padding: 4px; overflow-x: auto; scrollbar-width: none; }
  :global(:root[data-skin='tradicional']) .tabs, :global(:root[data-skin='rua']) .tabs { border-radius: 8px; }
  .tabs button { flex: 1; background: none; color: var(--muted); min-height: 36px; padding: 6px 4px; font-size: 0.85rem; box-shadow: none; border: 0; border-radius: inherit; text-transform: none; letter-spacing: 0; font-family: var(--f-body); }
  .tabs button.active { background: var(--surface); color: var(--text); box-shadow: var(--shadow); }
  /* five tabs on a phone: smaller type so the last one is not cut (themes style buttons with a stronger selector) */
  @media (max-width: 480px) { :global(:root[data-skin]) .tabs button { font-size: 0.72rem; letter-spacing: 0; padding-inline: 3px; } }
  .tabs button { display: inline-flex; align-items: center; justify-content: center; gap: 4px; }
  /* desktop: the side column can be narrow (a window on half the screen), so the five sections are
     icon over label, flat in every theme, and always fit, with the biggest letters too (e2e/layout.mjs) */
  @media (min-width: 900px) {
    .tabs { overflow: visible; }
    :global(:root[data-skin]) .tabs.tabs button.tab.tab { flex: 1 1 0; min-width: 0; flex-direction: column; gap: 2px; min-height: 48px; padding: 4px 2px;
      border: 0; box-shadow: none; background: transparent; font-size: min(0.74rem, 1.32vw); text-transform: none; letter-spacing: 0; }
    :global(:root[data-skin]) .tabs.tabs button.tab.tab.active { background: var(--surface); box-shadow: var(--shadow); color: var(--text); font-weight: 800; }
  }
  .for-reader { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); white-space: nowrap; }
  .actionbar .stop { flex: 0 1 auto; padding-inline: 14px; }
  .autopilot { padding: 0 12px; display: flex; flex-wrap: wrap; align-items: center; column-gap: 8px; background: var(--surface); border-left: 4px solid var(--line); border-radius: var(--radius-sm); }
  .autopilot.auto-on { border-left-color: var(--accent); }
  .autopilot .check { min-height: 40px; align-items: center; margin: 0; }
  .autopilot .check input { margin: 0 8px 0 0; }
  .strip { display: none; }
  /* «Lo mío» (#151): under the board at every width; the others' money only on a phone (on a
     computer it is in the players' tab, next to the board). Themes style buttons with a strong selector */
  :global(:root[data-skin]) .board-col button.strip.has-mine {
    display: flex; flex-wrap: wrap; gap: 6px; width: 100%; margin: 12px 0 0; padding: 0; min-height: 0;
    background: none; border: 0; box-shadow: none; color: var(--text); font: inherit; text-transform: none; letter-spacing: 0; text-align: left; cursor: pointer;
  }
  .others { display: none; }
  .sheet-head { display: flex; justify-content: space-between; align-items: center; gap: 8px; }
  .sheet-head h2 { margin: 0; }
  .count.dot { display: inline-block; width: 10px; height: 10px; padding: 0; background: var(--bad); }
  /* the marks sit on the icon's corner, out of the column: a tab with one keeps its icon level with the rest */
  .tabs button.tab { position: relative; }
  .tabs button.tab .count { position: absolute; top: 3px; left: calc(50% + 7px); margin: 0; line-height: 1.4; }
  .actionbar { display: none; }
  /* where the bar's «Te toca pagar» leads: the start of the card to answer */
  .task-mark { height: 1px; margin-bottom: -1px; outline: none; }
  .missing { margin-top: 24px; }
  .missing .row { justify-content: center; }
  /* phones: proposal A (issue #24): sections in a bar at the bottom, the main buttons right above it */
  @media (max-width: 899px) {
    .layout { padding-bottom: calc(76px + env(safe-area-inset-bottom)); }
    /* a button that looks like the row of money it is (themes style buttons with a strong selector) */
    :global(:root[data-skin]) .board-col button.strip.strip {
      display: flex; flex-wrap: wrap; gap: 6px; width: 100%; margin: 10px 0 0; padding: 0; min-height: 0;
      background: none; border: 0; box-shadow: none; color: var(--text); font: inherit; text-transform: none; letter-spacing: 0; text-align: left; cursor: pointer;
    }
    .strip-item { flex: 1 0 auto; display: flex; align-items: center; gap: 6px; padding: 6px 8px; background: var(--surface);
      border: 1px solid var(--line); border-radius: var(--radius-sm, 6px); font-size: 0.85rem; }
    .strip-item.current { box-shadow: inset 0 0 0 2px var(--accent); }
    .strip-item.out { color: var(--muted); }
    .strip-item.out > :global(svg) { opacity: 0.45; }
    .others { display: flex; flex: 1 1 100%; flex-wrap: wrap; gap: 6px; min-width: 0; }
    /* proposal A (#151): one screen per tab. «Tablero»: the board, the money and what you have to do;
       any other tab: only its panel, which starts right under the header */
    .head { display: none; }
    /* the tools, now in the header: small, so the game's name keeps its room */
    :global(:root[data-skin]) .tool.tool { width: 34px; height: 34px; min-height: 0; min-width: 0; padding: 0; box-shadow: none; justify-content: center; }
    /* only the book: the name stays for screen readers */
    .tool-label { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); white-space: nowrap; }
    .on-panel .board-col { display: none; }
    .on-panel .side > :global(:not(.tabs):not(#tabpanel)) { display: none; }
    .on-board #tabpanel { display: none; }
    /* any other tab is exactly one screen between the header and the bars at the bottom: the page
       does not move, and what is longer (the history, the chat, the properties...) scrolls in its box */
    .on-panel #tabpanel {
      height: max(240px, calc(100dvh - var(--top-chrome, 72px) - 16px - var(--bottom-chrome)));
      overflow-y: auto; overscroll-behavior: contain; -webkit-overflow-scrolling: touch;
    }
    #tabpanel > .history { max-height: none; }
    .strip-name { font-weight: 700; max-width: 7em; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
    .strip-cash { font-weight: 800; margin-left: auto; }
    .strip-name.me { text-decoration: underline; text-decoration-thickness: 2px; text-underline-offset: 3px; }
    .tabs {
      position: fixed; left: 0; right: 0; bottom: 0; z-index: 25; border-radius: 0; gap: 0; padding: 4px 4px calc(4px + env(safe-area-inset-bottom));
      background: var(--surface); border-top: 2px solid var(--line); box-shadow: 0 -4px 12px rgb(0 0 0 / 0.08);
    }
    :global(:root[data-skin]) .tabs { border-radius: 0; }
    .tabs button { flex-direction: column; gap: 2px; min-height: 52px; }
    /* flat items in every theme (themes give buttons borders and shadows with a strong selector) */
    :global(:root[data-skin]) .tabs.tabs button.tab.tab { border: 0; box-shadow: none; border-radius: 0; background: transparent; }
    :global(:root[data-skin]) .tabs.tabs button.tab.tab.active { box-shadow: inset 0 3px 0 var(--accent); }
    :global(:root[data-skin]) .tabs button { font-size: 0.68rem; padding-inline: 2px; }
    .tabs button.active { color: var(--text); font-weight: 800; box-shadow: inset 0 3px 0 var(--accent); background: transparent; }
    .actions .cta { display: none; }
    .layout.has-bar { padding-bottom: calc(148px + env(safe-area-inset-bottom)); }
    /* room under the last card, so the advice of a practice game never covers it for good */
    .layout.has-tip.on-board { padding-bottom: calc(360px + env(safe-area-inset-bottom)); }
    .actionbar {
      position: fixed; z-index: 24; left: 8px; right: 8px; bottom: calc(66px + env(safe-area-inset-bottom));
      display: flex; gap: 8px; padding: 8px; background: var(--surface); border: 2px solid var(--line);
      border-radius: var(--radius); box-shadow: 0 -2px 16px rgb(0 0 0 / 0.12);
    }
    .actionbar button { flex: 1; min-height: 48px; margin: 0; }
    .stepbar { bottom: calc(76px + env(safe-area-inset-bottom)); }
    /* html already keeps the header's height clear (scroll-padding-top in app.css): no extra margin here */
    /* the chat on a phone is exactly one screen between the header and the bars at the bottom: the
       box to write sits right above them and only the messages scroll */
    .layout { --bottom-chrome: calc(76px + env(safe-area-inset-bottom)); }
    .layout.has-bar { --bottom-chrome: calc(148px + env(safe-area-inset-bottom)); }
    #tabpanel > :global(.wall) { height: 100%; --wall-list-max: none; }
    .on-panel #tabpanel:has(> :global(.wall)) { overflow: hidden; }
  }
  .count { background: var(--bad); color: var(--bad-ink); border-radius: var(--radius-tag); font-size: 0.7rem; padding: 0 6px; margin-left: 4px; }
  .players { list-style: none; margin: 0; display: grid; gap: 6px; }
  .players li { display: flex; align-items: center; gap: 10px; padding: 6px; border-radius: var(--radius-sm); }
  .players li.current { background: var(--surface-2); box-shadow: inset 0 0 0 2px color-mix(in oklab, var(--accent) 55%, transparent); }
  /* out of the game: the token fades and the words go quiet, but they can still be read */
  .players li.out { color: var(--muted); }
  .players li.out > :global(svg), .players li.out .dots { opacity: 0.45; }
  .who { flex: 1; display: grid; gap: 2px; min-width: 0; font-weight: 800; }
  .tags { display: flex; gap: 4px; flex-wrap: wrap; }
  .tags:empty { display: none; }
  .dots { display: flex; gap: 2px; flex-wrap: wrap; }
  .dots i { width: 9px; height: 9px; border-radius: 2px; background: var(--c); }
  /* mortgaged: hollow, as in the lists (not only a paler colour) */
  .dots i.mort { background: transparent; box-shadow: inset 0 0 0 1.5px var(--c); }
  .cash { font-weight: 800; position: relative; white-space: nowrap; }
  .float { position: absolute; right: 0; top: -4px; color: var(--good); font-weight: 800; animation: rise 1.4s ease-out forwards; pointer-events: none; }
  .float.neg { color: var(--bad); }
  @keyframes rise { 0% { transform: translateY(0); opacity: 0; } 15% { opacity: 1; } 100% { transform: translateY(-36px); opacity: 0; } }
  .prop-row { display: grid; gap: 6px; border-bottom: 1px solid var(--line); padding-bottom: 8px; }
  /* a square that opens its title deed: the whole row, with an arrow at the end */
  .sq-row { display: flex; align-items: center; gap: 8px; width: 100%; min-height: 44px; padding: 4px 6px; border-radius: var(--radius-sm, 6px);
    color: var(--text); font-weight: 700; text-align: left; }
  .sq-row:hover { background: var(--surface-2); }
  .sq-row > :global(svg) { margin-left: auto; color: var(--muted); }
  .sq-text { flex: 1; min-width: 0; display: flex; flex-wrap: wrap; align-items: center; gap: 4px 8px; }
  .mortgaged-row .sq-row:hover { background: color-mix(in srgb, var(--surface-2) 70%, transparent); }
  .resign { margin-top: 12px; }
  .dot { width: 12px; height: 12px; border-radius: 3px; display: inline-block; flex-shrink: 0; background: var(--c); }
  .dot.hollow { background: transparent; box-shadow: inset 0 0 0 2px var(--c); }
  /* a mortgaged property: the same stripes as its square on the board, a hollow dot and a tag */
  .mortgaged-row { background-image: var(--mortgage-stripes); border-radius: var(--radius-sm, 6px); padding: 6px; }
  .mort-tag { display: inline-flex; align-items: center; gap: 3px; font-family: var(--f-label, var(--f-heading)); font-size: 0.72rem; font-weight: 700;
    text-transform: uppercase; letter-spacing: 0.04em; border: 1.5px solid var(--text); border-radius: 4px; padding: 0 6px; background: var(--surface); color: var(--text); }
  .props-summary { margin: 0; }
  .history { max-height: 62dvh; overflow: auto; display: grid; grid-template-columns: minmax(0, 1fr); gap: 10px; font-size: 0.92rem; overflow-wrap: anywhere; }
  .to-stats { justify-self: start; }
  .history section { padding: 4px 8px 6px 10px; }
  /* your turns: a band, a background and «Tu turno», so they are found at a glance */
  .history .my-turn { background: var(--surface-2); box-shadow: inset 4px 0 0 var(--accent); border-radius: var(--radius-sm, 6px); }
  .history h3 { margin: 0; font-size: 0.9rem; color: var(--accent); display: flex; align-items: center; gap: 6px; }
  .turn-head { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 2px 12px; border-bottom: 1px solid var(--line); margin-bottom: 4px; padding-bottom: 2px; }
  /* whose money it is, always said; yours stands out in somebody else's turn */
  .balances { margin: 0 0 0 auto; min-width: 0; max-width: 100%; display: flex; gap: 12px; }
  /* always one line: a long name is cut here, it is whole in the heading right above */
  .balance { color: var(--muted); display: flex; align-items: baseline; gap: 4px; min-width: 0; }
  .balance .whose { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .balance b { font-weight: 800; white-space: nowrap; }
  .balance.me { color: var(--text); font-weight: 800; flex: none; }
  .money { white-space: nowrap; }
  .history ul { margin: 0; padding-left: 18px; display: grid; gap: 3px; }
  .history li.mine { font-weight: 800; }
  .history li.marked { list-style: none; margin-left: -18px; }
  .ev-icon { display: inline-block; min-width: 18px; margin-right: 6px; color: var(--accent); }
</style>
