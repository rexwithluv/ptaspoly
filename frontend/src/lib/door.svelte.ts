import { api } from './api';

/** The way in: «Crear cuenta», or «Pide acceso» when the administration has closed the registration (v3). */
export const door = $state({ open: true });

/** The address typed at one door is still there at the next (sign in, create the account, forgotten password). */
export const typed = $state({ email: '' });

export async function askDoor(): Promise<boolean> {
  try {
    door.open = (await api<{ open: boolean }>('/public/registration')).open;
  } catch {
    /* offline or busy: as it was; the form will say it */
  }
  return door.open;
}
