"""Vérification réelle de la fiche en navigateur (données fictives)."""
from pathlib import Path
from playwright.sync_api import sync_playwright

JS=(Path(__file__).resolve().parents[1]/'custom_components/livebox_reseau/frontend/livebox-topologie-card.js').read_text()


def test_cudy_and_shelly_details():
    def mac(n): return f'02:00:00:00:00:{n:02X}'
    def tracker(n, name, ip):
        return {'entity_id':f'device_tracker.test_{n}','state':'home','attributes':{
            'friendly_name':name,'source_type':'router','interface_name':'ETH3','connection':'ethernet',
            'ip':ip,'mac':mac(n),'type':'AC Outlet'}}
    data=[tracker(i,name,f'192.0.2.{i}') for i,name in [
        (1,'Spare1'),(2,'Spare1_2.4'),(3,'Shelly beem'),(4,'Shelly Portail'),(5,'Shelly Sunflower'),
        (6,'Cudy Arrière'),(7,'Shelly IzyJardin'),(8,'Caméra extérieure')]]
    states={item['entity_id']:item for item in data}
    for eid,value in [('beem','-18'),('portail','-13'),('sunflower','-55'),('jardin','-57'),('cudy_jardin','-62 dBm'),('cudy_camera','-85 dBm')]:
        states['sensor.'+eid]={'entity_id':'sensor.'+eid,'state':value,'attributes':{}}
    nodes=[{'id':'root','name':'Livebox','parent':None,'kind':'device'}]
    for i,name in enumerate([i['attributes']['friendly_name'] for i in data],1):
        parent='spare' if i==2 else 'radio' if i in (3,4,5) else 'root'
        nid='spare' if i==1 else 'radio' if i==2 else 'item'+str(i)
        nodes.append({'id':nid,'parent':parent,'name':name,'mac':mac(i),
                      'kind':'cpl' if i==1 else 'access_point' if i==6 else 'device',
                      'device_type':'HomePlug' if i==1 else ''})
    radio={'access_points':[{'id':'rear','name':'Arrière','ip':'192.0.2.6','mac':mac(6),'clients':[
        {'mac':mac(7),'ip':'192.0.2.7','signal_entity':'sensor.cudy_jardin','band':'2,4 GHz'},
        {'mac':mac(8),'ip':'192.0.2.8','signal_entity':'sensor.cudy_camera','band':'2,4 GHz'}]}],
        'shelly_signals':[{'mac':mac(3),'entity_id':'sensor.beem'},{'mac':mac(4),'entity_id':'sensor.portail'},
                          {'mac':mac(5),'entity_id':'sensor.sunflower'},{'mac':mac(7),'entity_id':'sensor.jardin'}]}
    topology={'nodes':nodes,'count':len(nodes)}
    html='''<!doctype html><html><style>body{background:#12171f;color:#ddd}ha-card{background:#252b36}livebox-topologie-card{display:block;width:100%;max-width:1300px}</style><livebox-topologie-card></livebox-topologie-card></html>'''
    with sync_playwright() as pw:
        browser=pw.chromium.launch(headless=True,executable_path='/usr/bin/chromium',args=['--no-sandbox','--disable-dev-shm-usage','--disable-gpu'])
        try:
            page=browser.new_page(viewport={'width':1500,'height':1000})
            errors=[]
            page.on('pageerror', lambda e: errors.append(str(e)))
            page.set_content(html)
            page.add_script_tag(content=JS)
            page.evaluate('''({states,topology,radio})=>{
                const card=document.querySelector('livebox-topologie-card');
                card.setConfig({type:'custom:livebox-topologie-card',view:'classic',title:'Réseau test'});
                card.hass={states,connection:{sendMessagePromise:({type})=>Promise.resolve(
                    type==='livebox_reseau/get'?{revision:0,overrides:{}}:
                    type==='livebox_reseau/radio'?radio:topology)}};
            }''',{'states':states,'topology':topology,'radio':radio})
            page.wait_for_function("document.querySelector('livebox-topologie-card')._radio?.access_points?.length===1")
            page.locator('livebox-topologie-card').evaluate('(el)=>{el._expanded=new Set(el._getGroups().map(g=>g.key));el._paint()}')
            def detail(label):
                return page.locator('livebox-topologie-card').evaluate('''(card,label)=>{
                    const pills=[...card.shadowRoot.querySelectorAll('.node-pill')];
                    const pill=pills.find(p=>p.querySelector('.name')?.textContent===label);
                    if(!pill)throw Error('Missing pill: '+label);
                    pill.click();return card.shadowRoot.getElementById('detail').textContent;
                }''',label)
            assert 'Signal Shelly : -18 dBm' in detail('Shelly beem')
            assert 'Signal Shelly : -13 dBm' in detail('Shelly Portail')
            assert 'Signal Shelly : -55 dBm' in detail('Shelly Sunflower')
            mixed=detail('Shelly IzyJardin')
            assert 'Signal Shelly : -57 dBm' in mixed and 'Signal Cudy : -62 dBm' in mixed
            assert 'Signal Cudy : -85 dBm' in detail('Caméra extérieure')
            assert 'Réseau Wi-Fi – Cudy Arrière' in page.locator('livebox-topologie-card').evaluate(
                'card=>card.shadowRoot.textContent')
            page.set_viewport_size({'width':375,'height':820})
            page.wait_for_timeout(250)
            assert page.evaluate('document.documentElement.scrollWidth <= document.documentElement.clientWidth'), 'Débordement sur mobile'
            assert not errors,errors
        finally:
            browser.close()
