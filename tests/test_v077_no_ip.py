"""v0.7.7 : filtrage VISUEL des nœuds sans IP en conservant la hiérarchie Orange.
Toutes les données de test et les captures sont entièrement fictives.
"""
from pathlib import Path
import json
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]
JS=(ROOT/'custom_components/livebox_reseau/frontend/livebox-topologie-card.js').read_text()

def mac(n): return f'02:00:00:00:00:{n:02X}'
def item(n,name,iface,kind='AC Outlet',ip=True):
    return {'entity_id':f'device_tracker.test_{n}','state':'home','attributes':{
        'friendly_name':name,'source_type':'router','connection':'ethernet','interface_name':iface,
        'mac':mac(n),'ip':f'192.0.2.{n}' if ip else '', 'type':kind}}

items=[
    item(1,'Adaptateur principal','ETH3','HomePlug',False),
    item(2,'Adaptateur Wi-Fi','ETH3','HomePlug',False),
    item(3,'Adaptateur Wi-Fi_2.4','ETH3'),
    item(4,'Adaptateur secondaire','ETH3','HomePlug',False),
    item(5,'Point extérieur A','ETH3','Access Point'),
    item(6,'Capteur A','ETH3'),item(7,'Prise B','ETH3'),
    item(8,'Point Wi-Fi salon','ETH2','ExtenderWiFiPlus'),
    item(9,'Point Wi-Fi garage','ETH4','ExtenderWiFiPlus'),
    item(10,'Prise piscine','ETH4'),item(11,'Serveur','ETH1','Computer'),
    item(12,'Console','ETH2','Game Console'),
    item(13,'Téléphone extérieur','ETH3'),item(14,'Pompe extérieure','ETH3'),
    item(15,'Prise terrasse','ETH3'),item(16,'Téléphone bureau','ETH3'),
    item(17,'Nœud inconnu sans IP','ETH3','Computer',False),
    item(18,'Appareil après nœud inconnu','ETH3'),
    item(19,'Device-999 sans IP','ETH3','Computer',False),
]
states={d['entity_id']:d for d in items}
for i,(label,clients) in enumerate([
    ('Point Wi-Fi garage',[{'mac':mac(10),'type':'wireless','band':'2.4GHz'}]),
    ('Point Wi-Fi salon',[{'mac':mac(12),'type':'wireless','band':'5GHz'}])],1):
    key=f'sensor.test_{i}_connected_devices'
    states[key]={'entity_id':key,'state':'1','attributes':{'friendly_name':label+' Connected Devices','devices':clients}}

nodes=[{'id':'root','parent':None,'name':'Routeur test','kind':'device'}]
links=[
    ('master','root',1),('spare','root',2),('radio','spare',3),('secondary','root',4),
    ('cudy','secondary',5),('sensor','radio',6),('socket','radio',7),
    ('salon','root',8),('garage','root',9),('pump','root',10),
    ('server','root',11),('console','root',12),('phone','secondary',13),
    ('pool','secondary',14),('terrace','secondary',15),('honor','master',16),
    ('bridge','root',17),('bridge_client','bridge',18),('ghost','root',19)
]
for id,parent,n in links:
    nodes.append({'id':id,'parent':parent,'mac':mac(n),'name':items[n-1]['attributes']['friendly_name'],
                  'kind':'cpl' if n in (1,2,4) else 'repeater' if n in (8,9) else 'device',
                  'device_type':items[n-1]['attributes']['type']})
topology={'nodes':nodes,'count':len(nodes)}
html='''<!doctype html><html><head><meta charset="utf-8"><style>
:root{--primary-text-color:#e4eaf2;--secondary-text-color:#aaa;--card-background-color:#20252b;
--secondary-background-color:#292f36;--primary-color:#03a9f4;--divider-color:#4e5660;--success-color:#48ca78;}
body{background:#15191f;color:#f0f0f0;font-family:Arial;margin:0;padding:16px}
ha-card{border:1px solid #48515b;background:#20252b}
livebox-topologie-card{display:block;max-width:1500px;margin:auto;width:100%}
</style></head><body><livebox-topologie-card></livebox-topologie-card></body></html>'''

def setup(page):
    page.set_content(html)
    page.add_script_tag(content=JS)
    page.evaluate('''({states,topology})=>{
       const card=document.querySelector('livebox-topologie-card');
       card.setConfig({type:'custom:livebox-topologie-card',view:'classic',title:'Réseau fictif sans bulles sans IP',router_ip:'192.0.2.1'});
       card.hass={states,connection:{sendMessagePromise:msg=>Promise.resolve(msg.type==='livebox_reseau/get'?{overrides:{},revision:1}:topology),subscribeMessage:()=>Promise.resolve(()=>{})}};
    }''',{'states':states,'topology':topology})
    page.wait_for_function("document.querySelector('livebox-topologie-card')?._topologyStatus==='ready'")
    page.wait_for_function("document.querySelector('livebox-topologie-card')?._devices.length===19")

with sync_playwright() as p:
    browser=p.chromium.launch(headless=True,executable_path='/usr/bin/chromium',args=['--no-sandbox','--disable-dev-shm-usage','--disable-gpu'])
    try:
        for w in (1600,375):
            page=browser.new_page(viewport={'width':w,'height':1000})
            errors=[]
            page.on('pageerror',lambda e: errors.append(str(e)))
            setup(page)
            page.locator('livebox-topologie-card #expand-all').click()
            page.wait_for_timeout(450)
            result=page.evaluate('''()=>{
              const card=document.querySelector('livebox-topologie-card'),s=card.shadowRoot;
              const pills=[...s.querySelectorAll('.node-pill')].map(e=>({name:e.querySelector('.name')?.textContent,meta:e.querySelector('.meta')?.textContent}));
              const hidden=[...s.querySelectorAll('.node-cluster.hidden-parent')].map(e=>({
                id:e.dataset.parent,label:e.querySelector(':scope > .cluster-children > .cluster-label')?.textContent||'',
                pill:!!e.querySelector(':scope > .cluster-main > .node-pill')}));
              const labels=[...s.querySelectorAll('.cluster-label')].map(e=>e.textContent);
              const groups=card._filterTree();
              const group=groups.find(g=>g.key==='eth:ETH3');
              const direct=group.roots.map(n=>n.name);
              const count=group.roots.reduce((sum,n)=>sum+card._count(n),0);
              return {pills,hidden,labels,direct,count,
                total:s.getElementById('summary').textContent,
                eth3:s.querySelector('.branch[data-group="eth:ETH3"] .count')?.textContent,
                wires:s.querySelectorAll('.network-wires path').length,
                purpleWires:[...s.querySelectorAll('.network-wires path')].filter(e=>e.getAttribute('stroke')==='var(--lb-purple)').length,
                scroll:document.documentElement.scrollWidth,width:document.documentElement.clientWidth};
            }''')
            names={e['name'] for e in result['pills']}
            assert all(e['meta'].startswith('192.0.2.') for e in result['pills']),result
            for noip in ('Adaptateur principal','Adaptateur Wi-Fi','Adaptateur secondaire','Nœud inconnu sans IP','Device-999 sans IP'):
                assert noip not in names,(noip,result)
            assert 'Point extérieur A' in names and 'Téléphone bureau' in names and 'Appareil après nœud inconnu' in names,result
            assert 'Adaptateur principal' in ''.join(result['labels']),result
            assert 'Adaptateur secondaire' in ''.join(result['labels']),result
            assert 'Adaptateur Wi-Fi' in ''.join(result['labels']),result
            assert any('2.4 GHz' in v for v in result['labels']),result
            assert len(result['hidden'])==3,result
            assert all(not x['pill'] for x in result['hidden']),result
            assert 'Appareil après nœud inconnu' in result['direct'],result
            assert result['count']==9,result
            assert '9 appareils' in result['eth3'],result
            assert '14 appareils avec IP' in result['total'],result
            assert result['purpleWires']>=3,result
            assert result['wires']>12,result
            assert result['scroll']<=result['width']+2,result
            assert not errors,errors
            # Audit réversible : l'utilisateur peut afficher instantanément
            # tous les appareils sans IP, puis revenir à la vue allégée.
            checkbox=page.locator('livebox-topologie-card #show-without-ip')
            assert not checkbox.is_checked()
            checkbox.check()
            page.wait_for_timeout(250)
            exposed=page.evaluate('''()=>{
              const c=document.querySelector('livebox-topologie-card'),s=c.shadowRoot;
              return {
                names:[...s.querySelectorAll('.node-pill .name')].map(e=>e.textContent),
                hidden:s.querySelectorAll('.node-cluster.hidden-parent').length,
                total:s.getElementById('summary').textContent,
                eth3:s.querySelector('.branch[data-group="eth:ETH3"] .count')?.textContent,
                groupLabels:[...s.querySelectorAll('.cluster-label')].map(e=>e.textContent),
                wires:s.querySelectorAll('.network-wires path').length,
                scroll:document.documentElement.scrollWidth,width:document.documentElement.clientWidth,
              };
            }''')
            assert all(name in exposed['names'] for name in (
                'Adaptateur principal','Adaptateur Wi-Fi','Adaptateur secondaire',
                'Nœud inconnu sans IP','Device-999 sans IP')),exposed
            assert exposed['hidden']==0,exposed
            assert '19 appareils affichés' in exposed['total'],exposed
            assert '14 appareils' in exposed['eth3'],exposed
            assert 'Adaptateur Wi-Fi' in ''.join(exposed['groupLabels']),exposed
            assert exposed['wires']>12,exposed
            assert exposed['scroll']<=exposed['width']+2,exposed
            if w==1600:
                page.screenshot(path=str(ROOT/'assets'/'topologie-sans-ip-affiches-fictif.png'),full_page=True)
            # Revenir sans rafraîchir la topologie ni effacer les regroupements.
            checkbox.uncheck()
            page.wait_for_timeout(250)
            restored=page.evaluate('''()=>{
              const c=document.querySelector('livebox-topologie-card'),s=c.shadowRoot;
              return {
                names:[...s.querySelectorAll('.node-pill .name')].map(e=>e.textContent),
                hidden:s.querySelectorAll('.node-cluster.hidden-parent').length,
                total:s.getElementById('summary').textContent,
                labels:[...s.querySelectorAll('.cluster-label')].map(e=>e.textContent),
                scroll:document.documentElement.scrollWidth,width:document.documentElement.clientWidth,
              };
            }''')
            assert all(noip not in restored['names'] for noip in (
                'Adaptateur principal','Adaptateur Wi-Fi','Adaptateur secondaire',
                'Nœud inconnu sans IP','Device-999 sans IP')),restored
            assert restored['hidden']==3,restored
            assert '14 appareils avec IP' in restored['total'],restored
            assert 'Adaptateur secondaire' in ''.join(restored['labels']),restored
            assert restored['scroll']<=restored['width']+2,restored
            assert not errors,errors
            filename='topologie-sans-ip-fictif.png' if w==1600 else 'topologie-sans-ip-mobile-fictif.png'
            page.screenshot(path=str(ROOT/'assets'/filename),full_page=True)
            print('V077_TOGGLE_OK',w,json.dumps({
                'default':result['total'],'show':exposed['total'],
                'restored':restored['total'],'groups_preserved':True,
                'mobile_overflow':False,'browser_errors':errors},ensure_ascii=False))
            page.close()
    finally:browser.close()
