/* What the administration's API gives (routers/admin.py), shared by the tabs of the panel. */
export type Overview = {
  version: string; migration: string | null;
  users: { total: number; verified: number; active_7d: number; new_7d: number; disabled: number };
  games: { lobby: number; active: number; finished: number; abandoned: number };
  worker: { overdue_turns: number; stuck_notifications: number; last_notification_sent_at: string | null };
  last_24h: { failed_notifications: number; failed_logins: number };
  access_requests: { pending: number };
  reports?: { open: number };
  feedback?: { open: number };
  /** where the notices of the three above reach you */
  notices_to_you?: { push: boolean; email: boolean };
  /** the running games the «Atascadas» filter shows: how many, and the name of the first */
  stuck_games: { count: number; first: string | null };
};
export type UserRow = { id: number; display_name: string; username: string | null; email: string; is_admin: boolean; verified: boolean; disabled: boolean;
  created_at: string; last_seen_at: string | null; games: number; two_factor: boolean; house: boolean };
export const USER_FILTERS = ['all', 'unconfirmed', 'disabled'] as const;
export type UserFilter = (typeof USER_FILTERS)[number];
export type UsersPage = { counts: Record<UserFilter, number>; users: UserRow[]; more: boolean };
export type GameRow = { id: string; name: string; status: string; board_colors: string[];
  players: { name: string; piece: string | null; status: string; color: string; bot?: boolean }[];
  round: number | null; current_player: string | null; turn_deadline: string | null; paused_at: string | null;
  /** the bank plays for every person still in: nobody is at the table */
  all_autopilot: boolean; created_at: string;
  finished_at: string | null; last_activity_at: string; archived_at: string | null; winner: string | null;
  stuck: 'overdue' | 'idle' | null; autopilot_after_timeout: boolean };
/** /admin/games/{id}/brief: the richest first; cash and worth are null in a room that has not started */
export type GameBrief = { board_name: Record<string, string> | null; started_at: string | null; auctions: number;
  players: { name: string; piece: string; color: string; bot: boolean; autopilot: boolean; current: boolean; winner: boolean;
    out: 'bankrupt' | 'left' | null; cash: number | null; worth: number | null; properties: number; mortgaged: number }[] };
export const FILTERS = ['active', 'stuck', 'lobby', 'finished', 'abandoned', 'archived'] as const;
export type Filter = (typeof FILTERS)[number];
export type GamesPage = { counts: Record<Filter, number>; games: GameRow[]; more: boolean };
export const FEEDBACK_FILTERS = ['open', 'answered', 'archived', 'all'] as const;
export type FeedbackFilter = (typeof FEEDBACK_FILTERS)[number];
export type FeedbackStatus = Exclude<FeedbackFilter, 'all'>;
