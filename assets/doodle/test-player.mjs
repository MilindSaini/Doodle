import fs from 'node:fs';
import assert from 'node:assert/strict';
import vm from 'node:vm';
let full=false,now=0,id=0;const clocks=new Map(),links=new Map();
class W {
 constructor(props){Object.assign(this,props);this.menu=this}
 connect(s,cb){links.set(++id,{s,cb});return id}
 disconnect(i){assert(links.delete(i))}
 add_child(){} addMenuItem(){} addAction(){} destroy(){}
 set_position(x,y){this.pos=[x,y]} set_size(){} set_style(s){this.style=s}
 hide(){this.visible=false}show(){this.visible=true}
}
const motion=Object.assign(new W(),{enable_animations:true});
const GLib={PRIORITY_DEFAULT:0,SOURCE_CONTINUE:true,SOURCE_REMOVE:false,timeout_add(_,ms,fn){clocks.set(++id,fn);return id},Source:{remove(i){assert(clocks.delete(i))}},get_monotonic_time(){return now}};
const global={display:new W({get_monitor_in_fullscreen:()=>full})};
const Main={layoutManager:new W({primaryMonitor:{},primaryIndex:0,addChrome(){},removeChrome(){},getWorkAreaForMonitor:()=>({x:0,y:0,width:1200,height:800})}),sessionMode:new W(),overview:new W()};
const St={Widget:W,Settings:{get:()=>motion},ThemeContext:{get_for_stage:()=>new W({scale_factor:1})}};
const src=fs.readFileSync('gnome/doodle/companion.js','utf8').replace(/^import .*$/gm,'').replace('export class','class');
const Player=vm.runInNewContext(src+'\nDoodle',{Main,St,global,GLib,Clutter:{FixedLayout:W},PopupMenu:{PopupSubMenuMenuItem:W,PopupSwitchMenuItem:W}});
const dir={get_child(){return this},get_uri(){return 'example'}};
const p=new Player({dir},new W());
function tick(ms){now+=ms*1000;for(const [k,fn] of [...clocks])if(!fn())clocks.delete(k)}
function fire(s){for(const link of links.values())if(s===link.s)link.cb()}
for(const name of ['focus','curious','welcome','sleep','think','pout','celebrate','walk']){
 p.play(name);assert.equal(clocks.size,1);const x=p._stage.pos[0];tick(900);
 if(name==='walk')assert(p._stage.pos[0]<x);
 tick(3200);assert.equal(p._last,'sleep');
}
p.setMood('focus');full=true;fire('in-fullscreen-changed');assert(!p._stage.visible);assert.equal(clocks.size,0);
full=false;fire('in-fullscreen-changed');assert(p._stage.visible);
Main.sessionMode.isLocked=true;fire('updated');assert(!p._stage.visible);assert.equal(clocks.size,0);
Main.sessionMode.isLocked=false;fire('updated');
motion.enable_animations=false;fire('notify::enable-animations');assert.equal(clocks.size,0);
motion.enable_animations=true;fire('notify::enable-animations');assert.equal(clocks.size,1);
p.destroy();assert.equal(clocks.size,0);assert(![...links.values()].some(x=>x.s!=='toggled'));
console.log('PASS simulated animation loops, walking, fullscreen, lock, reduced motion and cleanup');
