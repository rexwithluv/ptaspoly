/**
 * Money in the game: pesetas, always abbreviated "ptas" (1.500 ptas). Thousands use a dot,
 * also for four-digit amounts (Spanish locale rules would leave "1500" ungrouped).
 */
export function groupThousands(n: number): string {
  const sign = n < 0 ? '−' : '';
  return sign + String(Math.abs(Math.trunc(n))).replace(/\B(?=(\d{3})+(?!\d))/g, '.');
}

export function ptas(n: number | string | null | undefined): string {
  const value = typeof n === 'number' ? n : Number(n ?? 0);
  return `${groupThousands(Number.isFinite(value) ? value : 0)} ptas`;
}
