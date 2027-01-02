import '$css';
import { mount } from 'svelte';
import { ICON_OF, MEDAL_ICONS } from '$lib/icons/medals';
import App from './App.svelte';
// la vella do pano, soa e falando
const vella = '<path d="M2.500 22q.5-4.200 5.500-5h8q5 .8 5.500 5z" style="fill:var(--icon-fill)"/><path d="M12 1.800c-5.300 0-8 3.900-8 8.400 0 4 2.800 7.300 8 7.300s8-3.300 8-7.300c0-4.500-2.700-8.400-8-8.400z" style="fill:var(--icon-2)"/><path d="M12 5.300c-3.600 0-5.300 2.300-5.300 5 0 3 2.200 5.100 5.300 5.100s5.300-2.100 5.300-5.100c0-2.700-1.700-5-5.300-5z" style="fill:var(--icon-fill)" stroke-width="1.200"/><path d="M7.200 8.600q3.300.2 4.800-2.800 1.500 3 4.800 2.800" stroke-width="1.200"/><path d="M9.700 10.800h0M14.300 10.800h0" style="stroke-width:1.700"/><path d="M10.300 13.100q1.700 1.100 3.400 0" stroke-width="1.200"/><path d="M12 17.500l-3.200 3.300M12 17.500l3.200 3.300" style="stroke:var(--icon-2);stroke-width:2.400"/>';
MEDAL_ICONS.vella = vella;
MEDAL_ICONS.vella2 = `<g transform="translate(-1.500 5.800) scale(.76)">${vella}</g><path d="M14 1.500h7a1.500 1.500 0 0 1 1.500 1.500v5.500A1.500 1.500 0 0 1 21 10h-2.500l-3 2.500.3-2.500H14a1.500 1.500 0 0 1-1.500-1.500V3A1.500 1.500 0 0 1 14 1.500z" style="fill:var(--icon-fill)"/><path d="M17.500 3.700v2.600M17.500 8h0" style="stroke:var(--icon-2);stroke-width:2"/>`;
ICON_OF.cona_a = 'vella'; ICON_OF.cona_b = 'vella2';

const F='style="fill:var(--icon-fill)"', A='style="fill:var(--icon-2)"', L='style="stroke:var(--icon-2)"';
const star=(x,y,k)=>`<path transform="translate(${x} ${y}) scale(${k})" d="M0-3l.9 2 2.100.200-1.600 1.400.5 2.100L0 1.600l-1.900 1.100.5-2.100L-3-.8l2.100-.2z" ${A} stroke-width="1"/>`;
const cup=`<path d="M7 4h10v5a5 5 0 0 1-10 0z" ${F}/><path d="M7 6H4.500a2.500 2.500 0 0 0 2.600 4M17 6h2.500a2.500 2.500 0 0 1-2.600 4M12 14v3M8.500 20h7M9.500 17h5v3h-5z"/>`;
const mug=`<path d="M4 10h12v4a6 6 0 0 1-6 6h0a6 6 0 0 1-6-6z" ${F}/><path d="M16 11.500h1.500a2.500 2.500 0 0 1 0 5H15M3 20.500h14"/>`;
const steam=`<path d="M8 4c0 1.500 1.500 1.500 1.500 3M12 3.500c0 1.500 1.500 1.500 1.500 3" ${L}/>`;
const moon=`<path d="M19.500 1.800a3.800 3.800 0 1 0 2.700 5.600a4.300 4.300 0 0 1-2.700-5.600z" ${A} stroke-width="1.200"/>`;
const wall=`<path d="M3 14h18v7H3z" ${F}/><path d="M3 17.500h18M9 14v3.500M15 14v3.500M6 17.500V21M12 17.500V21M18 17.500V21"/>`;
const home=(x)=>`<path d="M${x} 14V9.500l3-2.800 3 2.800V14z" ${A}/>`;
const SETS={
  houses:[MEDAL_ICONS.bricks, wall+home(9), wall+home(3)+home(15)+`<path d="M9 14V2.500h6V14z" ${F}/><path d="M11 5.500h2M11 8.300h2M11 11.100h2" ${L}/>`],
  winner:[cup.replace(F,''), cup+star(12,8.200,.95), `<g transform="translate(2.400 3.600) scale(.8)">${cup}</g>`+star(12,10.200,.8)+`<path d="M12 1.300v2.200M6.500 2.300l1 2M17.500 2.300l-1 2" ${L}/><path d="M4.500 13.500Q2 18 6.500 21.500M19.500 13.500Q22 18 17.500 21.500M3.700 16.500l-2-.8M4.300 19l-2 .6M20.300 16.500l2-.8M19.700 19l2 .6" ${L}/>`],
  late_nights:[mug+steam, mug+steam+moon, `<path d="M5.500 15.500h9l-1 5h-7zM4.500 10h11l-1.200 5.500H5.700zM3.500 4.500h13L15 10H5z" ${F}/><path d="M16 6h1.200a1.700 1.700 0 0 1 0 3.400h-1.800M2.500 21h15"/>`+moon+star(20,13.500,.7)+star(20.500,19,.5)]
};
for (const [k,v] of Object.entries(SETS)) v.forEach((d,i)=>{ MEDAL_ICONS[`${k}_${i+1}`]=d; ICON_OF[`${k}_${i+1}`]=`${k}_${i+1}`; });
mount(App, { target: document.getElementById('app') });
