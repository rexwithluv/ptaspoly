export type Localized = Record<string, string>;

export type Square = {
  id: string;
  type: 'go' | 'street' | 'transit' | 'utility' | 'tax' | 'chance' | 'community' | 'jail' | 'free' | 'go_to_jail';
  name: Localized;
  group?: string | null;
  price?: number | null;
  rents?: number[] | null;
  multipliers?: number[] | null;
  amount?: number | null;
  icon?: string | null;
  short?: Localized | null;
};

/** who a game or a board is for (#23): everyone, a little spicy, or adults only */
export type Tone = 'all' | 'spicy' | 'adult';

export type Group = { id: string; name: Localized; color: string; build_cost: number };
export type Card = { id: string; text: Localized; /** a second way of saying it (see cardText) */ alt?: Localized | null; effect: { type: string } };
export type Board = {
  id: string;
  /** how the game talks on this board (#109): «usc» says «revisión» instead of «Cruising» */
  voice?: string;
  /** the jail chosen for the game (#294, config/jails.yaml); none: the board's own */
  jail?: string | null;
  name: Localized;
  /** the picture in the middle of the little board; boards saved before v2.18.1 have none */
  emblem?: string | null;
  /** who it is for, with its own jail (#23) */
  tone?: Tone | null;
  groups: Group[];
  squares: Square[];
  decks: Record<string, { id: string; name: Localized; cards: Card[] }>;
};

export type PlayerState = {
  id: string;
  position: number;
  cash: number;
  in_jail: boolean;
  jail_attempts: number;
  jail_cards: string[];
  bankrupt: boolean;
};

export type PropertyState = { owner: string | null; level: number; mortgaged: boolean };

export type GameState = {
  rules: {
    streetlights_anytime?: boolean;
    starting_cash: number; salary: number; jail_fine: number; max_jail_attempts: number; max_rounds: number | null; unmortgage_interest_pct: number;
    auction_mode?: 'off' | 'sealed'; auction_min_bid?: number; off_turn_management?: boolean; manual_debts?: boolean;
    mortgaged_transfer_interest?: boolean; streetlights?: boolean; divine_pardon?: boolean; prayer_at_once_for_two?: boolean; two_sided_trades?: boolean;
    limited_buildings?: boolean; house_supply?: number; hotel_supply?: number;
  };
  players: PlayerState[];
  current: number;
  phase: 'awaiting_roll' | 'in_jail' | 'awaiting_buy' | 'manage' | 'raising_funds' | 'streetlights' | 'prayer' | 'finished';
  properties: Record<string, PropertyState>;
  turn_number: number;
  round: number;
  extra_roll: boolean;
  last_roll: [number, number] | null;
  pending_buy: string | null;
  winner: string | null;
  auctions?: Record<string, { square: string; min_bid: number; opened_by: string | null }>;
  debt?: { amount: number; creditor: string | null; reason: string; square: string | null } | null;
  /** «Noche de farolas»: who already had their night out */
  streetlights_used?: string[];
  /** «Perdón divino»: who already prayed, and the prayer going on (confessing, praying, or waiting to pay) */
  prayers_used?: string[];
  /** who has a drink in hand: their next rent is half (BoyBerry) */
  drinks?: string[];
  prayer?: {
    player: string; debt: { amount: number; creditor: string | null; reason: string; square: string | null };
    questions: string[]; answers: ('good' | 'bad')[]; status: 'offered' | 'praying' | 'unanswered'; until: string | null;
    /** who they pray to at the BoyBerry */
    idol?: string | null;
  } | null;
};

export type Auction = {
  key: string;
  square: string;
  status: string;
  min_bid: number | null;
  ends_at: string;
  opened_by: number | null;
  responded: number[];
  total: number; // how many answers close it: who is on autopilot or on holiday is not waited for
  my_bid: { amount: number | null } | null;
};

export type TradeSide = { cash: number; squares: string[]; jail_cards: number };
export type TradeOffer = {
  id: string;
  from: number;
  to: number;
  incoming: boolean;
  give: TradeSide;
  receive: TradeSide;
  /** a counter-offer: the offer it answers, seen from this one's side */
  answers?: { give: TradeSide; receive: TradeSide } | null;
  note: string | null;
  status: string;
  reason: string | null;
  created_at: string;
  expires_at: string;
  resolved_at: string | null;
};

export type Participant = {
  id: number;
  engine_id: string;
  name: string;
  /** how texts about this player are worded (#74): feminine, masculine or no gender */
  address?: 'f' | 'm' | 'n';
  pronouns?: string | null;
  username?: string | null;
  /** in a finished game, the user id of a player who is already a friend of yours (for «Revancha») */
  friend_id?: number;
  piece: string;
  color: string;
  seat: number | null;
  status: 'active' | 'dormant' | 'bankrupt' | 'left';
  /** the server plays this player's turns (they asked for it; they are still in the game) */
  autopilot: boolean;
  /** why: they turned it on, or a turn of theirs ran out (null when it is off) */
  autopilot_reason?: 'asked' | 'timeout' | null;
  is_me: boolean;
  is_creator: boolean;
  /** the account was deleted (nobody to invite to a rematch) */
  gone?: boolean;
  /** a seat the server plays (#250): no account, a name of its own */
  is_bot?: boolean;
};

export type LiquidationPreview = {
  debt: number;
  creditor: string | null;
  cash: number;
  steps: { kind: 'mortgage' | 'sell'; square: string; amount: number; level?: number }[];
  raised: number;
  /** always false while the debt card is shown: a debt that cannot be covered is bankruptcy at once */
  bankrupt: boolean;
  short: number;
  left: number;
  mortgaged: string[];
  unmortgage_cost: number;
};

/** One level more in the streets of a group that are behind, with one action (#323). */
export type GroupBuild = {
  squares: string[];
  /** what those streets reach (5: church) */
  level: number;
  cost: number;
  /** money you lack for all of them */
  missing: number;
  blocked: 'no_houses_left' | 'no_hotels_left' | null;
};

/** How a finished game ended (v3): everybody's place, first to last. */
export type Standings = {
  reason: 'last_standing' | 'max_rounds' | 'ended_by_admin' | 'only_bots' | null;
  round: number;
  rows: { participant_id: number; place: number; worth: number; out: 'bankrupt' | 'resigned' | null }[];
};

/** The numbers of one game (v3), from `GET /games/{id}/stats`. */
export type GameNumbers = {
  participant_id: number;
  turns: number; rent: number; rent_paid: number; top_rent: number; top_cash: number; salary: number; taxes: number;
  bought: number; built: number; at_once: number; mortgages: number; auctions: number; trades: number;
  rolls: number; doubles: number; jailed: number; cards: number; ruined: number;
};
export type GameStats = {
  round: number;
  finished: boolean;
  players: GameNumbers[];
  /** how many times each roll came up, from 2 to 12 */
  sums: number[];
  visited: { square: string; n: number } | null;
  earned: { square: string; n: number } | null;
  /** what everybody had when each round ended, only once the game is over; nobody who was already out */
  worth: { round: number; worth: Record<string, number> }[];
};

export type Game = {
  id: string;
  name: string;
  status: 'lobby' | 'active' | 'finished' | 'abandoned';
  version: number;
  board_id: string;
  settings: { turn_timeout_minutes: number; max_players?: number; auction_hours?: number; trade_offer_hours?: number; rules: { starting_cash: number; max_rounds: number | null }; autopilot_after_timeout?: boolean };
  turn_number: number;
  turn_deadline: string | null;
  /** on hold since then: nothing moves until a player comes back */
  paused_at?: string | null;
  current_participant_id: number | null;
  winner_participant_id: number | null;
  /** only in a finished game */
  standings?: Standings;
  participants: Participant[];
  me: number | null;
  my_turn: boolean;
  allowed_actions: string[];
  square_actions: Record<string, string[]>;
  /** by group: only the ones you can build on */
  group_builds?: Record<string, GroupBuild>;
  /** when you owe money: exactly what «Que lo haga el banco» would do (the engine, run on a copy) */
  liquidation_preview?: LiquidationPreview | null;
  state: GameState | null;
  board?: Board;
  activity: number;
  auctions: Auction[];
  trades_pending: { incoming: number; outgoing: number };
  last_seen_seq: number;
  /** the administration looking at it (#116): read-only, no chat */
  spectator?: boolean;
  archived_at?: string | null;
  /** listed in «Find a game» (#34) */
  public?: boolean;
  /** a practice game (v3): you and two bots, no clock, counts for nothing */
  practice?: boolean;
  /** who it is for (#23) */
  tone?: Tone | null;
  /** in the room, on a board with tokens of its own: the ones to choose from (empty elsewhere) */
  pieces?: { piece: string; color: string }[];
  latest_seq?: number;
  unread?: number;
  unread_messages?: number;
};

export type GameEvent = {
  seq: number;
  turn: number;
  kind: string;
  player: string | null;
  data: Record<string, any>;
  auto: boolean;
  at: string;
};

export type WallMessage = {
  id: number;
  /** participant id */
  author: number;
  text: string | null;
  deleted: boolean;
  /** removed by the administration (#130): also `deleted`, and the text is gone */
  hidden?: boolean;
  /** its picture (#253), served at /games/{id}/messages/{message id}/image; only for the table */
  image?: { width: number; height: number; type: string; expired: boolean } | null;
  mine: boolean;
  created_at: string;
};
