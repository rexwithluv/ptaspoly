import { describe, expect, it } from 'vitest';
import { passwordStrength } from './password';

describe('password strength hint', () => {
  it('asks for the minimum length first', () => {
    expect(passwordStrength('')).toBe('short');
    expect(passwordStrength('Abc1!xyz')).toBe('short');
  });
  it('flags repetitive passwords', () => {
    expect(passwordStrength('aaaaaaaaaaaa')).toBe('weak');
    expect(passwordStrength('abababababab')).toBe('weak');
  });
  it('rewards long phrases', () => {
    expect(passwordStrength('una frase bastante larga')).toBe('strong');
    expect(passwordStrength('o polbo da feira de Carballiño')).toBe('strong');
  });
  it('sits in between for medium ones', () => {
    expect(passwordStrength('abcdefghij')).toBe('weak');
    expect(passwordStrength('vigo-tui-2026')).toBe('ok');
  });
});
