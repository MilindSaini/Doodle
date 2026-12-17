function draw(m,t,art){
const k='#30243F',y='#ffcc53',pink='#ff94a1',skin='#ffddc8',mint='#86f4ce',w='#fffdf6';
const sin=Math.sin,cos=Math.cos,pi=Math.PI,s=sin(t*2*pi),c=cos(t*2*pi),beat=sin(t*4*pi);
const f=n=>Math.round(n*100)/100;
const g=(id,inner,tx='')=>'<g id="'+id+'"'+(tx?' transform="'+tx+'"':'')+'>'+inner+'</g>';
const T=(x,z)=>'translate('+f(x)+' '+f(z)+') ',R=(d,x,z)=>'rotate('+f(d)+' '+x+' '+z+') ',S=(x,z=x)=>'scale('+f(x)+' '+f(z)+') ';
const P=(d,fill='none',sw=7,stroke=k)=>'<path d="'+d+'" fill="'+fill+'" stroke="'+stroke+'" stroke-linejoin="round" stroke-linecap="round" stroke-width="'+sw+'"/>';
const E=(x,z,rx,ry,fill,sw=0)=>'<ellipse cx="'+x+'" cy="'+z+'" rx="'+rx+'" ry="'+ry+'" fill="'+fill+'" stroke="'+k+'" stroke-width="'+sw+'"/>';
const star=(x,z,q)=>g('shine'+x,P('M0 -32 Q4 -5 25 0 Q4 4 0 32 Q-4 4 -25 0 Q-4 -5 0 -32Z','#ffe67d',4,'#df8531'),T(x,z)+S(q));
let focus=m==='focus',cur=m==='curious',wave=m==='welcome',zzz=m==='sleep',think=m==='think',pout=m==='pout',yay=m==='celebrate',walk=m==='walk';
let jump=yay?Math.max(0,s)*68:0;
let dy=walk?-12*s*s:-jump,bodyBob=zzz?9*s:focus?3*beat:wave?6*beat:4*s;
let tilt=cur?-8+3*s:think?9+2*s:zzz?-11+3*c:pout?-4+4*beat:wave?-6+3*beat:walk?4*s:yay?6*c:1.5*beat;
let dx=cur?-20:think?20:zzz?-19:pout?7*beat:0;
let blink=t>.68&&t<.75, sleepy=zzz||pout&&blink;
let shade=E(320,886,132,13,'#2e2255').replace('<ellipse','<ellipse opacity="0.16"');
let leg='',arm='',extra='',hand='',fore='',eyes='',mouth='',acc='',upper='';
for(let side of [-1,1]){
 let left=side<0,n=left?'left':'right',x=320+side*84;
 let pivot=200+side*42;
 let step=walk?side*s:0;
 leg+=g(n+'-leg',art[n+'-leg'],T(0,walk?(-22*Math.max(0,side*c)+9*s*s):0)+R(walk?12*step:yay?-side*jump*.34:0,pivot,266));
 let a=walk?-side*0+24*s:wave&&!left?-104+13*beat:yay?-side*(92+10*s):pout?side*6:focus?side*20:cur?side*10:zzz?side*8:-side*(3+3*s);
 if(walk)a=-side*(9+13*side*s);
 if(!pout&&!(think&&!left))arm+=g(n+'-arm',art[n+'-arm'],T(yay?side*11:0,bodyBob*.5)+R(a,200+side*66,108));
 let inside='';
 if(zzz||blink&&!yay||wave&&!left&&t<.47||yay){
 let happy=!zzz;
 inside=P(happy?'M-43 10 Q0 -33 43 10':'M-42 -5 Q0 29 42 -5','none',11)+P('M'+side*35+' 5 l'+side*13+' -5','none',7);
 eyes+=g(n+'-lid',inside,T(x,372));
 }else{
 let gx=cur?-7:think?6:walk?5:focus?4*beat:3*s,gy=focus?3:think?-5:0;
 inside=art[n+'-eye'].replace('id="'+n+'-iris"','id="'+n+'-iris" transform="'+T(gx,gy)+'"');
 let sy=pout?.65:cur?.78:focus?.88:1;
 eyes+=g(n+'-eye',inside,T(0,372*(1-sy))+S(1,sy));
 if(pout||cur)eyes+=g(n+'-brow',P('M-36 0 Q0 -6 36 0','none',10),T(x,cur&&left?302:323)+R(pout?-side*20:side*11,0,0));
 }
}
if(pout)mouth=P('M300 459 q10 -18 20 -4 q10 -14 20 4','none',7)+E(237,459,33,19,'#ffaeaa')+E(403,459,33,19,'#ffaeaa');
else if(zzz||think)mouth=E(320,458,zzz?11:14,zzz?9+3*s:15,k)+E(320,463,7,4,pink);
else if(cur)mouth=P('M301 456 q21 -1 36 -8');
else if(focus||walk)mouth=P('M295 449 Q320 471 345 449');
else mouth=g('grin',art.smile,T(0,444*(1-(1+.15*s)))+S(1,1+.15*s));
if(focus){
 fore=g('laptop',P('M201 620 H439 Q451 620 449 632 L427 762 H213 L191 632 Q189 620 201 620Z','#667aa5',9)+P('M202 632 H437 L434 645 H205Z','#95bbd9',0)+P('M180 759 H460 Q458 782 439 782 H201 Q181 781 180 759Z',w)+P('M319 707 Q281 702 290 671 Q322 671 319 707 M321 697 Q319 665 352 664 Q355 690 321 697',mint,5)+E(191,671+5*beat,21,25,skin,7)+E(449,671-5*beat,21,25,skin,7),T(0,bodyBob));
 acc=g('code',P('M100 556 L74 574 100 592 M144 556 L170 574 144 592 M130 546 L113 604','none',10,'#39ab99'),T(0,9*c));
}
if(think){
 fore=g('ponder',P('M410 692 Q488 718 486 644 Q478 566 414 547 L364 588 Q400 646 410 692Z',y,9)+P('M358 580 L405 543 L425 567 L375 606Z','#efa437')+P('M368 577 Q335 563 352 535 L371 510 Q386 494 397 515 L392 531 Q423 540 401 560Z',skin,8),T(0,bodyBob));
}
if(pout){
 fore=g('crossed',P('M202 679 Q124 653 202 544 L258 546 L229 612 L378 648 L362 709Z',y,9)+E(380,680,26,24,skin,6)+E(253,685,26,24,skin,6)+P('M388 552 Q432 504 476 644 Q483 677 448 674 L275 713 L265 657 L407 613Z',y,9)+P('M291 651 L304 704'));
 fore=g('squeeze',fore,T(0,bodyBob*.5));acc=g('huff',P('M490 165 q33 0 33 -34 M490 185 q33 0 33 34 M543 131 q0 34 34 34 M577 185 q-34 0 -34 34','none',12,'#fb626e'),T(0,s*10));
}
if(think||cur)acc=g('question',P('M-30 -10 C-29 -52 40 -54 32 -8 Q29 7 6 17 L5 29','none',17,'#7961bd')+E(5,52,10,10,'#7961bd'),T(560,131+10*c)+R(13+5*s,0,0));
if(zzz)for(let i=0;i<3;i++)acc+=g('dream'+i,P('M-17 -18 H17 L-17 18 H17','none',9,'#7471c3'),T(479+i*43,255-i*61+9*sin(2*pi*t-i))+R(12,0,0)+S(.7+.28*i));
if(wave)acc=star(80,326,1+.28*s)+star(535,193,.8+.3*c)+g('wave-lines',P('M563 443 Q593 462 580 496 M585 420 Q626 449 611 497','none',9,'#ec9341'),T(-14,beat*10));
if(yay){
 for(let i=0;i<12;i++){let x=i%2?555:85;const p=(t+i*.373)%1;let col=['#ff7894','#32b593','#ffb320','#9373dd'][i%4];acc+=g('confetti'+i,P('M0 0 L0 22','none',11,col),T(x+36*sin(i+3*p),94+340*p)+R(250*p+40*i,0,0)+S(.22+sin(p*pi)));}
 acc+=star(91,404+14*s,.85)+star(517,144,1.1)+star(164,111,.76);
}
if(walk)acc=g('breeze',P('M52 649 H124 M91 684 H145 M85 613 H115','none',9,'#8badc9'),T(c*17,0));
let hair=g('bangs',art.bangs)+g('star-clip',art['star-clip'])+g('sprout',art.sprout,R(8*beat-tilt*.5,320,145));
let head=g('head',g('hair',art['back-hair'])+g('ears',art.ears)+g('skin',art.face)+eyes+g('blush',art.cheeks)+g('nose',art.nose)+g('mouth',mouth)+hair,T(dx,20+bodyBob+(zzz?13:0))+R(tilt,320,458));
let suit=g('costume',leg+arm+g('torso',art.torso,T(0,bodyBob*.25)),T(66,432)+S(1.27));
let combined=g('doodle',suit+head+fore,T(0,dy));
return '<svg width="640" height="960" viewBox="0 0 640 960" fill="none" xmlns="http://www.w3.org/2000/svg">'+g('shadow',shade)+combined+g('accents',acc)+'</svg>';
}
