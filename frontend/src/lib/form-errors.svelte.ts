import { tick } from 'svelte';
import { ApiError } from './api';
import { errorMessage } from './i18n/index.svelte';

/** Which field each answer of the server is about; the ones that are nobody's go above the form. */
const FIELD_OF: Record<string, string> = {
  email_taken: 'email', wrong_password: 'current_password', bad_code: 'code',
  password_too_short: 'password', password_too_long: 'password', password_too_common: 'password', password_like_email: 'password',
  username_taken: 'username', username_reserved: 'username', username_length: 'username', username_chars: 'username',
  adult_required: 'adult', legal_not_accepted: 'legal', invalid_credentials: 'password'
};

/** The field a 422 of the server complains about: FastAPI sends a list with where each problem is. */
function fieldOf422(details: unknown): string | undefined {
  const loc = Array.isArray(details) ? details[0]?.loc : undefined;
  return Array.isArray(loc) ? String(loc[loc.length - 1]) : undefined;
}

/**
 * The errors of a form, each one next to its field. A form names its fields, and where one of its own
 * is called differently from the server's (`{ password: 'new_password' }`), it says so.
 */
export class FormErrors {
  field = $state<string | null>(null);
  message = $state<string | null>(null);
  #fields: string[];
  #alias: Record<string, string>;

  constructor(fields: string[], alias: Record<string, string> = {}) {
    this.#fields = fields;
    this.#alias = alias;
  }

  /** what goes above the form: an error that belongs to none of its fields */
  get top(): string | null { return this.field ? null : this.message; }
  of(name: string): string | null { return this.field === name ? this.message : null; }
  clear() { this.field = this.message = null; }

  /** `form`: where to look for the field, that gets the focus */
  async show(err: unknown, form?: HTMLElement | null) {
    const code = err instanceof ApiError ? err.code : undefined;
    const theirs = code === 'validation' && err instanceof ApiError ? fieldOf422(err.details) : FIELD_OF[code ?? ''];
    const mine = theirs && (this.#alias[theirs] ?? theirs);
    this.field = mine && this.#fields.includes(mine) ? mine : null;
    this.message = errorMessage(code === 'validation' && this.field === 'email' ? 'email_invalid' : code);
    if (!this.field) return;
    await tick();
    form?.querySelector<HTMLElement>('[aria-invalid="true"]')?.focus();
  }
}
