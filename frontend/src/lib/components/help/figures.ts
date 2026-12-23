/*
 * The manual's drawings by the name config/help/{es,gl}/rules.md calls them: ![description](fig:turno).
 * figures.test.ts checks that every name written there is here, and the other way round.
 */
import type { Component } from 'svelte';
import Auction from './Auction.svelte';
import Cruising from './Cruising.svelte';
import Debt from './Debt.svelte';
import Group from './Group.svelte';
import Lamps from './Lamps.svelte';
import Pardon from './Pardon.svelte';
import Phone from './Phone.svelte';
import Trade from './Trade.svelte';
import Turn from './Turn.svelte';

export const FIGURES: Record<string, Component<{ alt: string }>> = {
  turno: Turn,
  grupo: Group,
  subasta: Auction,
  deuda: Debt,
  cruising: Cruising,
  tratos: Trade,
  farolas: Lamps,
  perdon: Pardon,
  movil: Phone
};

export type Section = { heading: string; body: string; figure?: { name: string; alt: string } };

const FIGURE = /^!\[([^\]]*)\]\(fig:([a-z]+)\)[ \t]*\n?/m;

/** the text cut at its «## » headings, each part with its drawing (if any) taken out of the text */
export function sections(markdown: string): Section[] {
  return markdown.split(/^(?=## )/m).map((part) => {
    const nl = part.startsWith('## ') ? (part + '\n').indexOf('\n') + 1 : 0;
    const body = part.slice(nl), m = FIGURE.exec(body);
    return { heading: part.slice(0, nl), body: body.replace(FIGURE, ''), ...(m ? { figure: { name: m[2], alt: m[1] } } : {}) };
  });
}
