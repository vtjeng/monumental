'use strict';
// Provincial capitals drawn from the 1909 Gazetteer, plates 15 and 20.
// The height from baseline to cap line is 100. Curved strokes project
// slightly beyond both lines. Inner contours are cut out by even-odd fill.
const provincial=Object.fromEntries(Object.entries({
 A:[86,'M0 100L33 0H53L86 100H64L57 79H28L21 100ZM31 63H54L42.5 25Z'],
 B:[77,'M0 0H42Q74 0 74 26Q74 41 61 47Q77 52 77 71Q77 100 43 100H0ZM20 17V39H41Q54 39 54 28Q54 17 41 17ZM20 56V82H42Q56 82 56 69T42 56Z'],
 C:[79,'M79 28L60 34Q56 17 42 17C27 17 21 30 21 50S27 83 42 83Q56 83 61 64L80 70Q72 101 42 101C14 101 0 81 0 50S14 -1 42 -1Q71 -1 79 28Z'],
 D:[80,'M0 0H39C70 0 80 15 80 50S70 100 39 100H0ZM21 18V82H37C54 82 59 75 59 50S54 18 37 18Z'],
 E:[70,'M0 0H68V18H20V39H41V56H20V82H70V100H0Z'],
 F:[67,'M0 0H67V18H20V40H43V58H20V100H0Z'],
 G:[82,'M81 27L62 33Q57 17 42 17C28 17 21 29 21 50C21 72 29 83 44 83Q56 83 62 77V60H44V44H82V86Q66 101 43 101C14 101 0 81 0 50C0 18 15 -1 42 -1Q72 -1 81 27Z'],
 H:[77,'M0 0H20V39H57V0H77V100H57V57H20V100H0Z'],
 I:[20,'M0 0H20V100H0Z'],
 J:[67,'M47 0H67V68Q67 101 33 101Q2 101 0 70L19 66Q20 83 33 83Q47 83 47 67Z'],
 K:[82,'M0 0H20V43L56 0H81L47 39L83 100H59L33 55L20 70V100H0Z'],
 L:[68,'M0 0H21V82H68V100H0Z'],
 M:[93,'M0 100V0H23L46.5 47L70 0H93V100H74V33L51 77H42L19 33V100Z'],
 N:[79,'M0 100V0H20L60 64V0H79V100H60L19 36V100Z'],
 O:[85,'M42.5 -1C70 -1 85 18 85 50S70 101 42.5 101S0 82 0 50S15 -1 42.5 -1ZM42.5 17C28 17 21 29 21 50S28 83 42.5 83S64 71 64 50S57 17 42.5 17Z'],
 P:[77,'M0 0H42Q77 0 77 31Q77 62 43 62H20V100H0ZM20 18V44H41Q56 44 56 31Q56 18 41 18Z'],
 Q:[87,'M86 50Q86 74 76 85L88 97L76 109L62 97Q54 101 43 101C15 101 0 81 0 50S15 -1 43 -1S86 18 86 50ZM65 50Q65 17 43 17T21 50T43 83L48 82L38 72L49 60L61 71Q65 64 65 50Z'],
 R:[81,'M0 0H43C65 0 77 10 77 29Q77 50 58 56L82 100H59L37 59H20V100H0ZM20 17V42H42Q57 42 57 29.5Q57 17 42 17Z'],
 S:[76,'M74 23L56 29Q52 16 37 16Q23 16 23 26C23 42 76 34 76 70Q76 101 37 101Q6 101 0 73L19 67Q23 84 38 84Q56 84 56 72C56 54 3 62 3 27Q3 -1 38 -1Q67 -1 74 23Z'],
 T:[78,'M0 0H78V18H49V100H29V18H0Z'],
 U:[79,'M0 0H20V65C20 78 25 83 39.5 83S59 78 59 65V0H79V65C79 90 68 101 39.5 101S0 90 0 65Z'],
 V:[84,'M0 0H22L43 72L63 0H84L52 100H32Z'],
 W:[111,'M0 0H21L35 66L49 0H64L78 66L91 0H111L88 100H69L56 40L43 100H24Z'],
 X:[82,'M0 0H24L42 32L60 0H82L53 48L83 100H60L41 66L22 100H0L30 49Z'],
 Y:[92,'M0 0H24L46 37L68 0H92L56 56V100H36V56Z'],
 Z:[75,'M0 0H75V17L25 82H75V100H0V83L50 18H0Z'],
 '&':[88,'M84 48Q82 65 74 79L90 100H67L61 93Q51 101 33 101Q0 101 0 72Q0 55 20 43Q10 33 10 23Q10 -1 37 -1Q62 -1 62 22Q62 37 45 47L62 66L67 48ZM32 56Q19 62 19 72Q19 85 34 85Q45 85 50 80ZM35 35Q45 28 45 22Q45 14 36 14Q28 14 28 22Q28 27 35 35Z'],
 ' ':[0,'']
}).map(([letter,[width,d]])=>[letter,{width,path:new Path2D(d)}]));

function setCapital(ctx,letter,height,outline,ink='#0b1015'){
 const glyph=provincial[letter];
 ctx.scale(height/100,height/100);
 ctx.translate(-glyph.width/2,-50);
 if(outline){
  ctx.lineJoin='round';
  ctx.strokeStyle='#fffbeea6';
  ctx.lineWidth=124/height;
  ctx.stroke(glyph.path)
 }else{
  ctx.fillStyle=ink;
  ctx.fill(glyph.path,'evenodd')
 }
}

// The engraved labels have a nearly constant distance between centres,
// even across an I. Divide the length of the bow, not its horizontal chord.
function capitalPositions(str,widths,span,bow){
 const slope=4*bow/span;
 const arc=k=>Math.abs(slope)<1e-7?k:
   (k*Math.hypot(1,slope*k)+Math.asinh(slope*k)/slope)*.5;
 const half=span/2,edge=half*arc(1);
 const l=-edge+widths[0]/2,r=edge-widths.at(-1)/2;
 const pitch=(r-l)/(str.length-1);
 return widths.map((_,i)=>{
  const d=(l+i*pitch)/half;
  let k=d;
  for(let j=0;j<3;j++)k-=(arc(k)-d)/Math.hypot(1,slope*k);
  return k*half
 })
}
