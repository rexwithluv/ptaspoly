import { api } from './api';

/** The way in: «Crear cuenta», or «Pide acceso» when the administration has closed the registration (v3). */
export const door = $state({ open: true });

export async function askDoor(): Promise<boolean> {
  try {
    door.open = (await api<{ open: boolean }>('/public/registration')).open;
  } catch {
    /* offline or busy: as it was; the form will say it */
  }
  return door.open;
}
