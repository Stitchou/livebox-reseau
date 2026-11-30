/* Régression : Cudy parent réel + Shelly RSSI uniquement, topologie intacte. */
'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const source=fs.readFileSync(__dirname+'/../custom_components/livebox_reseau/frontend/livebox-topologie-card.js','utf8');
const registry=new Map(),ctx={window:{customCards:[]},customElements:{get:k=>registry.get(k),define:(k,v)=>registry.set(k,v)},HTMLElement:class{},console};
vm.createContext(ctx);vm.runInContext(source,ctx);
const get=name=>vm.runInContext(name,ctx),tree=get('liveboxTree'),read=get('liveboxReadDevices'),signal=get('liveboxSignalValue');
const mac=i=>'02:00:00:00:00:'+i.toString(16).padStart(2,'0').toUpperCase();
const tracker=(name,n,ip,iface='ETH3',type='AC Outlet')=>({entity_id:'device_tracker.test_'+n,state:'home',attributes:{source_type:'router',connection:'ethernet',interface_name:iface,ip,mac:mac(n),friendly_name:name,type}});
const states={};
for(const x of [
  tracker('CPL Master',1,'192.0.2.11'),tracker('Spare1',2,'192.0.2.12'),
  tracker('Spare1_2.4',3,'192.0.2.13'),tracker('Shelly beem',4,'192.0.2.14'),
  tracker('Shelly Portail',5,'192.0.2.15'),tracker('Shelly Sunflower',6,'192.0.2.16'),
  tracker('Cudy Avant',7,'192.0.2.58','ETH3','Access Point'),
  tracker('Cudy Arrière',8,'192.0.2.52','ETH3','Access Point'),
  tracker('Shelly IzyJardin',9,'192.0.2.53'),
  tracker('Autre client Avant',10,'192.0.2.63')])states[x.entity_id]=x;
for(const [id,value] of [['shelly_beem','-18'],['shelly_portail','-13'],['shelly_sunflower','-55'],['shelly_jardin','-57'],['cudy_jardin','-62 dBm'],['cudy_a','-36 dBm']])
  states['sensor.'+id]={entity_id:'sensor.'+id,state:value,attributes:{}};
const hass={states},devices=read(hass);
const nodes=[{id:'root',parent:null,name:'Livebox',kind:'device'}];
for(const [n,parent,kind] of [[1,'root','cpl'],[2,'root','cpl'],[3,'spare','device'],[4,'radio','device'],[5,'radio','device'],[6,'radio','device'],[7,'root','access_point'],[8,'root','access_point'],[9,'root','device'],[10,'root','device']]){
  const id=n===2?'spare':n===3?'radio':n===7?'avant':n===8?'arriere':'item'+n;
  nodes.push({id,parent,mac:mac(n),name:'node'+n,kind,device_type:kind==='cpl'?'HomePlug':''});
}
const topology={nodes,count:nodes.length};
const radio={access_points:[
  {id:'avant',name:'Avant',mac:mac(7),ip:'192.0.2.58',clients:[{mac:mac(10),ip:'192.0.2.63',signal_entity:'sensor.cudy_a',band:'2,4 GHz'}]},
  {id:'arriere',name:'Arrière',mac:mac(8),ip:'192.0.2.52',clients:[{mac:mac(9),ip:'192.0.2.53',signal_entity:'sensor.cudy_jardin',band:'2,4 GHz'}]},
],shelly_signals:[{mac:mac(4),entity_id:'sensor.shelly_beem'},
  {mac:mac(5),entity_id:'sensor.shelly_portail'},
  {mac:mac(6),entity_id:'sensor.shelly_sunflower'},
  {mac:mac(9),entity_id:'sensor.shelly_jardin'}]};
const base=tree(devices,{},true,topology,true,hass);
const result=tree(devices,{},true,topology,true,hass,radio);
function flatten(groups){const arr=[];const walk=d=>{arr.push(d);d.children.forEach(walk)};for(const g of groups)g.roots.forEach(walk);return arr}
const original=flatten(base),all=flatten(result),getBy=n=>all.find(d=>d.name===n),originalBy=n=>original.find(d=>d.name===n);
assert.equal(all.length,devices.length,'Ne duplique aucun client déjà connu par Orange');
assert.equal(getBy('Autre client Avant').parentId,getBy('Cudy Avant').entityId);
assert.equal(getBy('Shelly IzyJardin').parentId,getBy('Cudy Arrière').entityId);
assert.equal(getBy('Shelly IzyJardin').cudy.signalEntity,'sensor.cudy_jardin');
for(const [name,e] of [['Shelly beem','sensor.shelly_beem'],['Shelly Portail','sensor.shelly_portail'],['Shelly Sunflower','sensor.shelly_sunflower']]){
  assert.equal(getBy(name).parentId,originalBy(name).parentId,`${name} : parent Spare1 inchangé`);
  assert.equal(getBy(name).groupKey,originalBy(name).groupKey,`${name} : branche CPL inchangée`);
  assert.equal(getBy(name).shellySignalEntity,e);
}
assert.equal(signal(hass,getBy('Shelly beem').shellySignalEntity),'-18 dBm');
assert.equal(signal(hass,getBy('Shelly IzyJardin').shellySignalEntity),'-57 dBm');
assert.equal(signal(hass,getBy('Shelly IzyJardin').cudy.signalEntity),'-62 dBm');
assert.equal(signal(hass,'sensor.absent'),'');
assert.equal(signal({states:{'sensor.absent':{state:'unavailable'}}},'sensor.absent'),'');
assert.equal(signal({states:{'sensor.absent':{state:'<script>'}}},'sensor.absent'),'');
// Sans Cudy connu d'Orange, ne JAMAIS rattacher un AP à un faux port CPL.
const unknownTop={nodes:nodes.filter(n=>n.id!=='avant'),count:nodes.length-1};
const unknown=tree(devices.filter(d=>d.name!=='Cudy Avant'),{},true,unknownTop,true,hass,radio);
const unknownAp=flatten(unknown).find(d=>d.cudyAccessPoint&&d.ip==='192.0.2.58');
assert(unknownAp);assert.equal(unknownAp.groupKey,'other:cudy');assert.equal(unknownAp.parentId,null);
console.log('V078_RADIO_OK: associations Cudy par MAC/IP, 4 signaux Shelly, placements Spare1 invariants, fallback non localisé');
