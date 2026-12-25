import { describe, expect, it } from 'vitest';
import { ApiError } from './api';
import { FormErrors } from './form-errors.svelte';
import { errorMessage } from './i18n/index.svelte';

const error = (code: string, details?: unknown) => Object.assign(Object.create(ApiError.prototype), { code, details }) as ApiError;

describe('the errors of a form', () => {
  it('go to the field they are about, with the name this form gives it', async () => {
    const errors = new FormErrors(['current_password', 'new_password'], { password: 'new_password' });
    await errors.show(error('password_too_common'));
    expect(errors.of('new_password')).toBe(errorMessage('password_too_common'));
    expect(errors.of('current_password')).toBeNull();
    expect(errors.top).toBeNull();
  });
  it('stay on top when they are nobody\'s, or this form has not that field', async () => {
    const errors = new FormErrors(['email']);
    for (const code of ['rate_limited', 'wrong_password']) {
      await errors.show(error(code));
      expect(errors.field).toBeNull();
      expect(errors.top).toBe(errorMessage(code));
    }
    errors.clear();
    expect(errors.top).toBeNull();
  });
  it('reads which field a 422 is about', async () => {
    const errors = new FormErrors(['email'], { new_email: 'email' });
    await errors.show(error('validation', [{ loc: ['body', 'new_email'] }]));
    expect(errors.of('email')).toBe(errorMessage('email_invalid'));
  });
});
