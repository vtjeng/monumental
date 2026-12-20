"use strict";
// The Om outline is set from Noto Serif Devanagari Bold (SIL OFL).
// Use filled silhouettes and open counters so the marks survive at index size.
const faithMark=(()=>{
 const om='<path transform="translate(-.73 31.08) scale(.0353 -.0353)" d="M570 743Q546 743 532.0 756.5Q518 770 518 797Q518 824 532.0 837.5Q546 851 570 851Q621 851 621 797Q621 743 570 743ZM594 605Q501 605 446.5 658.0Q392 711 367 792L433 815Q451 756 484.5 725.0Q518 694 572 694Q628 694 660.5 728.5Q693 763 704 827L817 797Q798 712 743.5 658.5Q689 605 594 605ZM349 4Q251 4 178.5 77.0Q106 150 49 299L109 323Q151 223 200.5 172.5Q250 122 312 122Q357 122 383.5 146.5Q410 171 410 209Q410 253 378 292Q343 273 294 256L234 367Q323 393 365.0 420.5Q407 448 407 477Q407 498 392.0 509.5Q377 521 352 521Q327 521 293.5 510.5Q260 500 222 481L162 598Q231 632 304 632Q346 632 382.5 613.5Q419 595 445 563Q465 538 477.0 507.0Q489 476 489 442Q489 381 445 338Q477 338 499.0 353.0Q521 368 536.5 391.0Q552 414 566.5 440.0Q581 466 598.0 489.0Q615 512 639.0 526.5Q663 541 699 541Q740 541 776.5 518.5Q813 496 841 458Q867 423 882.5 378.5Q898 334 898 284Q898 197 857.0 143.0Q816 89 747 89Q692 89 645.5 122.0Q599 155 562 209L609 248Q632 223 654.5 210.0Q677 197 703 197Q750 197 776.5 237.5Q803 278 803 335Q803 377 785.0 406.0Q767 435 737 435Q712 435 694.5 417.5Q677 400 662.5 374.0Q648 348 630.0 322.0Q612 296 585.0 278.5Q558 261 517 261Q490 261 464 269Q465 267 467 265Q512 210 512 146Q512 83 466.0 43.5Q420 4 349 4Z"/>';
 const wheel='<g fill="none" stroke="currentColor" stroke-width="2.65"><circle cx="16" cy="16" r="12.3"/>'+
  '<path stroke-width="2.35" d="M16 1V31M1 16H31M5.39 5.39L26.61 26.61M26.61 5.39L5.39 26.61"/></g>'+
  '<circle cx="16" cy="16" r="4.35"/><circle cx="16" cy="16" r="1.55" fill="var(--paper)"/>';
 const hand='<path d="M8 16V5.1a2 2 0 0 1 4 0V13h1.15V2.5a2 2 0 0 1 4 0V13h1.17V4.05a2 2 0 0 1 4 0V14h1.17V7.4a1.9 1.9 0 0 1 3.8 0v12.7c0 5.5-3 9.2-5 11.1H11.9C8 29 6.7 26.9 5 23l-3.6-8.4c-.9-2.3 1.45-3.5 3.15-2.1L8 16Z"/>'+
  '<circle cx="17" cy="21.55" r="7.9" fill="var(--paper)"/><circle cx="17" cy="21.55" r="6.05" stroke="currentColor" stroke-width="1.35" fill="none"/>'+
  '<path stroke="currentColor" stroke-width=".55" d="'+Array.from({length:24},(_,i)=>{
   const a=i*Math.PI/12;return 'M17 21.55l'+(6*Math.cos(a)).toFixed(3)+' '+(6*Math.sin(a)).toFixed(3)
  }).join('')+'"/><circle cx="17" cy="21.55" r="1.8"/>';
 const marks={H:om,B:wheel,J:hand};
 return f=>'<svg class="faith-mark" data-f="'+f+'" viewBox="0 0 32 32" focusable="false" aria-hidden="true">'+marks[f]+'</svg>'
})();
for(const control of document.querySelectorAll('[data-emblem]')){
 control.innerHTML=faithMark(control.dataset.emblem)
}
