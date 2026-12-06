"""Métro / classique, navigation et fiche native. Données exclusivement fictives."""
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]
JS=(ROOT/'custom_components/livebox_reseau/frontend/livebox-topologie-card.js').read_text()

def test_metro_responsive_and_popup():
    states={}; nodes=[{'id':'root','name':'Routeur fictif','parent':None,'kind':'device'}]
    def device(i,name,port,parent='root',kind='Computer',ip=True):
        entity=f'device_tracker.test_{i}'; mac=f'02:00:00:00:00:{i:02X}'
        states[entity]={'entity_id':entity,'state':'home','attributes':{'friendly_name':name,'source_type':'router','connection':'ethernet','interface_name':port,'mac':mac,'ip':f'192.0.2.{i}' if ip else '', 'type':kind}}
        nodes.append({'id':str(i),'parent':parent,'name':name,'mac':mac,'kind':'cpl' if kind=='HomePlug' else 'device','device_type':kind})
    device(1,'Ordinateur','ETH0');device(2,'Serveur','ETH1');device(3,'Velop salon','ETH2',kind='ExtenderWiFiPlus');device(4,'CPL entrée','ETH3',kind='HomePlug',ip=False);device(5,'Cudy test','ETH3','4','Access Point');device(6,'CPL Wi-Fi','ETH3',kind='HomePlug',ip=False);device(7,'CPL Wi-Fi_2.4','ETH3','6');device(8,'Velop garage','ETH4',kind='ExtenderWiFiPlus');device(9,'Prise test','ETH3','7')
    for i in range(10,44):
        parent='3' if i<19 else '5' if i<34 else '8' if i<39 else 'root';port={'3':'ETH2','5':'ETH3','8':'ETH4','root':'ETH1'}[parent];device(i,f'Client fictif {i}',port,parent)
    radio={'access_points':[{'id':'ap','name':'Cudy test','ip':'192.0.2.5','mac':'02:00:00:00:00:05','clients':[{'mac':'02:00:00:00:00:13','ip':'192.0.2.19','signal_entity':'sensor.cudy_test','band':'2,4 GHz'}]}], 'shelly_signals':[{'mac':'02:00:00:00:00:09','entity_id':'sensor.shelly_test'}]}
    for k,v in [('sensor.cudy_test','-62'),('sensor.shelly_test','-55')]: states[k]={'entity_id':k,'state':v,'attributes':{'unit_of_measurement':'dBm'}}
    html='''<!doctype html><meta name="viewport" content="width=device-width, initial-scale=1"><style>:root{--primary-text-color:#eee;--secondary-text-color:#aaa;--card-background-color:#222;--secondary-background-color:#292929;--divider-color:#444;--primary-color:#00aeef}body{margin:0;padding:8px;background:#171717;color:#eee;font:14px system-ui}ha-card{background:#222}</style><livebox-topologie-card></livebox-topologie-card>'''
    with sync_playwright() as pw:
        browser=pw.chromium.launch(headless=True,executable_path='/usr/bin/chromium',args=['--no-sandbox','--disable-dev-shm-usage','--disable-gpu'])
        try:
            page=browser.new_page(viewport={'width':1920,'height':1080});errors=[];page.on('pageerror',lambda e:errors.append(str(e)));page.set_content(html);page.add_script_tag(content=JS)
            page.evaluate('''({states,nodes,radio})=>{const c=document.querySelector('livebox-topologie-card');c.setConfig({type:'custom:livebox-topologie-card',router_ip:'192.0.2.254'});c.hass={states,connection:{sendMessagePromise:({type})=>Promise.resolve(type==='livebox_reseau/get'?{revision:0,overrides:{}}:type==='livebox_reseau/radio'?radio:{nodes,count:nodes.length})}};window.events=[];c.addEventListener('hass-more-info',e=>events.push(e.detail.entityId));}''',{'states':states,'nodes':nodes,'radio':radio})
            page.wait_for_function("document.querySelector('livebox-topologie-card')._radio?.access_points?.length===1")
            card=page.locator('livebox-topologie-card');card.locator('#expand-all').click()
            assert card.locator('#view-metro').get_attribute('aria-pressed')=='true';assert card.locator('.metro-port').count()==5
            assert card.locator('#metro-map [data-entity]').count()==41
            assert card.locator('#metro-map [data-entity="device_tracker.test_4"]').count()==0
            assert card.locator('#metro-map [data-entity="device_tracker.test_9"]').evaluate("e=>e.closest('ul').parentElement.querySelector(':scope > .metro-row').textContent.includes('CPL Wi-Fi_2.4')")
            card.locator('#show-without-ip').check();assert card.locator('#metro-map [data-entity]').count()==43;card.locator('#show-without-ip').uncheck()
            card.locator('#collapse-all').click();assert card.locator('#metro-map [data-entity]').count()==0;card.locator('#expand-all').click()
            card.locator('#metro-map [data-entity="device_tracker.test_9"]').click();detail=card.locator('#detail');assert detail.is_visible();assert 'Signal Shelly : -55 dBm' in detail.text_content();assert '02:00:00:00:00:09' in detail.text_content();page.keyboard.press('Escape');assert not detail.is_visible()
            card.locator('#metro-map [data-entity="device_tracker.test_19"]').click();assert 'Signal Cudy : -62 dBm' in detail.text_content();detail.get_by_role('button',name='Fiche HA').click();assert not detail.is_visible();assert page.evaluate('events')==['device_tracker.test_19']
            card.locator('#search').fill('Prise test');assert card.locator('#metro-map [data-entity]').count()==2;assert card.locator('#metro-map [data-entity="device_tracker.test_9"]').count()==1;card.locator('#search').fill('')
            assert card.locator('#metro-map').bounding_box()['height'] < 850
            page.screenshot(path=str(ROOT/'assets/metro-pc-fictif.png'),full_page=True)
            card.locator('#view-classic').click();assert card.locator('#classic-map').is_visible();assert card.locator('#classic-map [data-entity]').count()==41
            card.locator('#classic-map [data-entity="device_tracker.test_9"]').click();assert detail.is_visible();assert 'Signal Shelly : -55 dBm' in detail.text_content();detail.get_by_role('button',name='Fermer la fiche').click();assert not detail.is_visible()
            card.locator('#view-metro').click();assert card.locator('#metro-map [data-entity]').count()==41
            for width in (1450,390):
                page.set_viewport_size({'width':width,'height':844});page.wait_for_timeout(100)
                assert page.evaluate('document.documentElement.scrollWidth <= document.documentElement.clientWidth')
                assert card.locator('.metro-ports').evaluate("el=>getComputedStyle(el).display")==('block' if width==390 else 'grid')
            page.screenshot(path=str(ROOT/'assets/metro-mobile-fictif.png'),full_page=True)
            card.locator('#metro-map [data-entity="device_tracker.test_9"]').click();assert detail.is_visible();box=detail.bounding_box();assert box['x']>=0 and box['x']+box['width']<=390 and box['y']>=0 and box['y']+box['height']<=844
            page.screenshot(path=str(ROOT/'assets/fiche-mobile-fictive.png'));page.mouse.click(2,2);assert not detail.is_visible();assert not errors,errors
        finally:browser.close()
