<script lang="ts">
  import type { Snippet } from 'svelte';
  import type { HTMLInputAttributes } from 'svelte/elements';
  import { t } from '$lib/i18n/index.svelte';
  import Field from './Field.svelte';

  /** A password with its «Ver»: written blind on a phone, it is easy to get wrong. */
  let { label, value = $bindable(''), help = null, error = null, after, ...rest }: {
    label: string; value?: string; help?: string | null; error?: string | null; after?: Snippet;
  } & Pick<HTMLInputAttributes, 'autocomplete' | 'required' | 'minlength'> = $props();
  let seen = $state(false);
</script>

<Field {label} {help} {error} {after}>
  {#snippet children(a)}
    <div class="pass">
      <input {...rest} {...a} type={seen ? 'text' : 'password'} autocapitalize="none" spellcheck="false" bind:value />
      <!-- what it would show goes in the words, not in an aria-label: the field keeps its name to itself -->
      <button type="button" class="secondary small" onclick={() => (seen = !seen)}>{t(seen ? 'auth.hide' : 'auth.see')}<span class="vh">{' '}{t('auth.the_password')}</span></button>
    </div>
  {/snippet}
</Field>

<style>
  .pass { display: flex; gap: 8px; align-items: stretch; }
  input { flex: 1; min-width: 0; }
  button { flex: none; margin: 0; }
  .vh { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); white-space: nowrap; }
</style>
