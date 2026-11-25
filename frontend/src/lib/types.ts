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
};

export type Group = { id: string; name: Localized; color: string; build_cost: number };
export type Card = { id: string; text: Localized; effect: { type: string } };
export type Board = {
  id: string;
  name: Localized;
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
  rules: { starting_cash: number; salary: number; jail_fine: number; max_rounds: number | null; unmortgage_interest_pct: number };
  players: PlayerState[];
  current: number;
  phase: 'awaiting_roll' | 'in_jail' | 'awaiting_buy' | 'manage' | 'finished';
  properties: Record<string, PropertyState>;
  turn_number: number;
  round: number;
  extra_roll: boolean;
  last_roll: [number, number] | null;
  pending_buy: string | null;
  winner: string | null;
};

export type Participant = {
  id: number;
  engine_id: string;
  name: string;
  piece: string;
  color: string;
  seat: number | null;
  status: 'active' | 'dormant' | 'bankrupt' | 'left';
  is_me: boolean;
  is_creator: boolean;
};

export type Game = {
  id: string;
  name: string;
  status: 'lobby' | 'active' | 'finished' | 'abandoned';
  version: number;
  board_id: string;
  settings: { turn_timeout_minutes: number; rules: { starting_cash: number; max_rounds: number | null } };
  turn_number: number;
  turn_deadline: string | null;
  current_participant_id: number | null;
  winner_participant_id: number | null;
  participants: Participant[];
  me: number | null;
  my_turn: boolean;
  allowed_actions: string[];
  state: GameState | null;
  board?: Board;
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
