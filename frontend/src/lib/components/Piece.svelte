<script lang="ts">
  // Flat, original token illustrations.
  let { piece, color = '#5b7a3a', size = 28, title = '' }: { piece: string; color?: string; size?: number; title?: string } = $props();
</script>

<svg width={size} height={size} viewBox="0 0 32 32" role="img" aria-label={title || piece}>
  <circle cx="16" cy="16" r="15" fill={color} />
  <g fill="#fffaf0" stroke="#fffaf0" stroke-linecap="round" stroke-linejoin="round">
    {#if piece === 'octopus'}
      <circle cx="16" cy="12" r="6" stroke="none" />
      <path d="M11 16c-2 4-4 5-5 6M14 17c-1 4-2 6-3 8M18 17c1 4 2 6 3 8M21 16c2 4 4 5 5 6" fill="none" stroke-width="2" />
      <circle cx="14" cy="12" r="1" fill={color} stroke="none" /><circle cx="18" cy="12" r="1" fill={color} stroke="none" />
    {:else if piece === 'empanada'}
      <path d="M6 20a10 10 0 0 1 20 0z" stroke="none" />
      <path d="M7 20l2-2 2 2 2-2 2 2 2-2 2 2 2-2 2 2 2-2 2 2" fill="none" stroke={color} stroke-width="1.4" />
      <path d="M12 15l1 1M16 13v1.5M20 15l-1 1" stroke={color} stroke-width="1.4" />
    {:else if piece === 'bagpipe'}
      <ellipse cx="15" cy="19" rx="7" ry="5" stroke="none" />
      <path d="M12 15l-3-8M16 14l1-9M20 16l5-6M10 22l-3 4" fill="none" stroke-width="2" />
    {:else if piece === 'scallop'}
      <path d="M16 26L6 13a10 7 0 0 1 20 0z" stroke="none" />
      <path d="M16 26l-6-12M16 26l-2-13M16 26l2-13M16 26l6-12" fill="none" stroke={color} stroke-width="1.2" />
      <rect x="13" y="25" width="6" height="2.5" rx="1" stroke="none" />
    {:else if piece === 'umbrella'}
      <path d="M5 16a11 9 0 0 1 22 0z" stroke="none" />
      <path d="M16 16v8a2.5 2.5 0 0 1-5 0" fill="none" stroke-width="2" />
    {:else if piece === 'granary'}
      <rect x="7" y="11" width="18" height="9" rx="1" stroke="none" />
      <path d="M6 11l10-5 10 5z" stroke="none" />
      <path d="M10 20v5M22 20v5M16 2v5M14.5 4h3" fill="none" stroke-width="2" />
    {:else}
      <circle cx="16" cy="16" r="6" stroke="none" />
    {/if}
  </g>
</svg>
