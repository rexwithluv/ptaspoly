<script lang="ts">
  // Flat, original token illustrations.
  /*
   * `ring`: a light halo and a dark outline around the disc, so the token stands out on any
   * square, colour band or theme, whatever the player's colour (issue #75).
   */
  let { piece, color = '#5b7a3a', size = 28, title = '', ring = false }: { piece: string; color?: string; size?: number; title?: string; ring?: boolean } = $props();
</script>

<svg width={size} height={size} viewBox={ring ? '-1.5 -1.5 35 35' : '0 0 32 32'} role="img" aria-label={title || piece}>
  {#if ring}<circle cx="16" cy="16" r="16.4" fill="#1f1a14" /><circle cx="16" cy="16" r="15.6" fill="#fffaf0" />{/if}
  <circle cx="16" cy="16" r={ring ? 14.2 : 15} fill={color} />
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
    {:else if piece === 'cow'}
      <ellipse cx="16" cy="17" rx="7" ry="6" stroke="none" />
      <path d="M9 12l-3-2M23 12l3-2" fill="none" stroke-width="2" />
      <circle cx="13.5" cy="16" r="1" fill={color} stroke="none" /><circle cx="18.5" cy="16" r="1" fill={color} stroke="none" />
      <ellipse cx="16" cy="20.5" rx="3.5" ry="2" fill={color} stroke="none" opacity=".45" />
    {:else if piece === 'witch'}
      <path d="M16 4l-5 15h10z" stroke="none" />
      <path d="M7 20h18" fill="none" stroke-width="2.5" />
      <path d="M13 13h6" fill="none" stroke={color} stroke-width="1.4" />
    {:else if piece === 'lighthouse'}
      <path d="M13 26l1.5-15h3L19 26z" stroke="none" />
      <path d="M12 11h8l-1-3h-6z" stroke="none" />
      <path d="M4 8l7 1.5M28 8l-7 1.5M14.5 17h3M14 21.5h4" fill="none" stroke-width="1.4" />
    {:else if piece === 'barnacle'}
      <path d="M11 25c-1-6 0-12 2-15h3c1 5 1 11 0 15z" stroke="none" />
      <path d="M16 25c0-5 1-10 4-13h2c1 4 0 9-2 13z" stroke="none" />
      <path d="M12.5 10l1.5-3 1.5 3M20 12l1-3 1 3" fill="none" stroke-width="1.3" />
    {:else}
      <circle cx="16" cy="16" r="6" stroke="none" />
    {/if}
  </g>
</svg>
