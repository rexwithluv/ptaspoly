/* The mailbox (v3): an idea, a complaint, something broken or something you like, for the administration. */
export const FEEDBACK_KINDS = ['idea', 'complaint', 'bug', 'praise'] as const;
export type FeedbackKind = (typeof FEEDBACK_KINDS)[number];
/** the same limits as the backend (services/feedback.py) */
export const MAX_TEXT = 1000;
export type MyFeedback = { id: number; kind: FeedbackKind; text: string; at: string; reply: string | null; replied_at: string | null; unread: boolean };
