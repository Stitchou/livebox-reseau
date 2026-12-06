import asyncio, importlib.util, sys, types
from pathlib import Path

# Fausse API Home Assistant: teste le comportement du stockage sans HAOS réel.
vol=types.ModuleType('probatio');vol.Required=lambda key:key
vol.Optional=lambda key,default=None:key
sys.modules['probatio']=vol
ha=types.ModuleType('homeassistant');ha.__path__=[]
comp=types.ModuleType('homeassistant.components');comp.__path__=[]
ws=types.ModuleType('homeassistant.components.websocket_api')
ws.ERR_NOT_FOUND='not_found';ws.ERR_INVALID_FORMAT='invalid_format';ws.ERR_UNKNOWN_ERROR='unknown_error'
ws.websocket_command=lambda schema: lambda f:f
ws.async_response=lambda f:f
ws.require_admin=lambda f:f
ws.async_register_command=lambda hass,f:hass.registered.append(f.__name__)
ws.event_message=lambda id,payload:{'id':id,'event':payload}
core=types.ModuleType('homeassistant.core');core.HomeAssistant=object;core.callback=lambda f:f
helpers=types.ModuleType('homeassistant.helpers');helpers.__path__=[]
dispatcher=types.ModuleType('homeassistant.helpers.dispatcher')
dispatcher.async_dispatcher_connect=lambda hass,signal,fn:hass.listeners.setdefault(signal,[]).append(fn) or (lambda:None)
dispatcher.async_dispatcher_send=lambda hass,signal,payload:[f(payload) for f in hass.listeners.get(signal,[])]
storage=types.ModuleType('homeassistant.helpers.storage')
class Store:
    def __class_getitem__(cls, x):return cls
    def __init__(self,hass,version,key):self.hass=hass;self.key=key
    async def async_load(self):return self.hass.files.get(self.key)
    async def async_save(self,data):self.hass.files[self.key]=data
storage.Store=Store
sys.modules.update({'homeassistant':ha,'homeassistant.components':comp,'homeassistant.components.websocket_api':ws,'homeassistant.core':core,'homeassistant.helpers':helpers,'homeassistant.helpers.storage':storage,'homeassistant.helpers.dispatcher':dispatcher})
class Hass:
    def __init__(self):
        self.files={};self.data={};self.registered=[];self.listeners={};self.http=self
        self.static_paths=[]
    async def async_register_static_paths(self, paths):self.static_paths.extend(paths)
class StaticPathConfig:
    def __init__(self,url_path,path,cache_headers):
        self.url_path=url_path;self.path=path;self.cache_headers=cache_headers
http=types.ModuleType('homeassistant.components.http');http.StaticPathConfig=StaticPathConfig
sys.modules['homeassistant.components.http']=http
class FakeResources:
    def __init__(self):self.entries=[{'id':'existing','url':'/hacsfiles/other/file.js','type':'module'}]
    async def async_get_info(self):return {'resources':len(self.entries)}
    def async_items(self):return self.entries
    async def async_create_item(self,item):self.entries.append({'id':str(len(self.entries)),**item})
    async def async_update_item(self,id,updates):next(x for x in self.entries if x['id']==id).update(updates)

class Conn:
    def __init__(self):self.last=None;self.errors=[];self.messages=[];self.subscriptions={}
    def send_result(self,id,payload=None):self.last=payload
    def send_error(self,id,code,message):self.errors.append((code,message))
    def send_message(self,message):self.messages.append(message)
spec=importlib.util.spec_from_file_location('livebox_reseau',str(Path(__file__).resolve().parents[1] / 'custom_components/livebox_reseau/__init__.py'))
m=importlib.util.module_from_spec(spec);sys.modules['livebox_reseau']=m;spec.loader.exec_module(m)
async def main():
    hass=Hass();conn=Conn()
    resources=FakeResources();hass.data['lovelace']=types.SimpleNamespace(resource_mode='storage',resources=resources)
    assert await m.async_setup(hass,{})
    assert len(hass.registered)==6 and len(hass.static_paths)==1
    assert len(resources.entries)==2 and resources.entries[0]['url']=='/hacsfiles/other/file.js'
    assert resources.entries[1]['url']=='/livebox-reseau/livebox-topologie-loader.js'
    assert hass.static_paths[0].cache_headers is False
    # Migration en place depuis une ancienne version, puis démarrage idempotent.
    legacy=FakeResources()
    legacy.entries.append({'id':'livebox-old','url':'/livebox-reseau/livebox-topologie-card.js?v=0.7.8','type':'module'})
    migration=Hass();migration.data['lovelace']=types.SimpleNamespace(resource_mode='storage',resources=legacy)
    assert await m.async_setup(migration,{})
    assert len(legacy.entries)==2 and legacy.entries[1]['id']=='livebox-old'
    assert legacy.entries[1]['url']==m.RESOURCE_URL
    assert legacy.entries[0]['url']=='/hacsfiles/other/file.js'
    again=Hass();again.data['lovelace']=migration.data['lovelace']
    assert await m.async_setup(again,{}) and len(legacy.entries)==2
    yaml_mode=Hass();yaml_mode.data['lovelace']=types.SimpleNamespace(resource_mode='yaml',resources=legacy)
    assert await m.async_setup(yaml_mode,{}) and len(legacy.entries)==2
    assert await m.async_setup_entry(hass,None)
    m.websocket_get(hass,conn,{'id':1});assert conn.last['overrides']=={}
    m.websocket_subscribe(hass,conn,{'id':2});assert len(conn.subscriptions)==1
    await m.websocket_set(hass,conn,{'id':3,'type':'livebox_reseau/set','key':'mac:AB','props':{'name':'Pièce fictive','parent':'device_tracker.velop_rdc','link':'wifi'}})
    assert conn.last['revision']==1 and conn.last['overrides']['mac:AB']['name']=='Pièce fictive'
    assert conn.messages[-1]['event']['revision']==1
    await m.websocket_set(hass,conn,{'id':4,'type':'livebox_reseau/set','key':'mac:CD','props':{'hidden':True}})
    assert len(conn.last['overrides'])==2 and conn.last['revision']==2
    await m.websocket_set(hass,conn,{'id':5,'type':'livebox_reseau/set','key':'mac:AB','props':{}})
    assert 'mac:AB' not in conn.last['overrides'] and conn.last['revision']==3
    await m.websocket_set(hass,conn,{'id':6,'type':'livebox_reseau/set','key':'mac:XX','props':{'link':'invalid'}})
    assert conn.errors[-1][0]=='invalid_format'
    assert conn.last['revision']==3
    await m.websocket_set(hass,conn,{'id':7,'type':'livebox_reseau/set','key':'mac:XX','props':{'link':['wifi']}})
    assert conn.errors[-1][0]=='invalid_format'
    await m.websocket_import(hass,conn,{'id':8,'type':'livebox_reseau/import','overrides':{'mac:AA':{'name':'Point Wi-Fi'}}})
    assert conn.last['overrides']['mac:AA']['name']=='Point Wi-Fi' and conn.last['revision']==4
    assert await m.async_unload_entry(hass,None)
    assert await m.async_setup_entry(hass,None)
    # Topologie : même client Orange que l'intégration existante, un seul appel
    # côté Livebox et cache partagé pour les vues PC/téléphone.
    class TopologyAPI:
        calls=0
        async def async_set_topodiags_build(self, params):
            self.calls+=1
            assert params == {'Timeout':30,'LLTDIcon':False,'SendXmlFile':False}
            return {'status':[{'Key':'livebox','Name':'Livebox 7','Children':[
                {'Key':'switch','Name':'Switch','Children':[
                    {'Key':'ha','Name':'HA','PhysAddress':'02:00:00:00:00:01'}]},
                {'Key':'cpl','Name':'CPL secondaire','Children':[
                    {'Key':'shelly','Name':'Capteur de test','PhysAddress':'02:00:00:00:00:02'}]}
            ]}]}
    topo_api=TopologyAPI()
    coordinator=types.SimpleNamespace(api=types.SimpleNamespace(topologydiagnostics=topo_api),
       data={'devices':{'02:00:00:00:00:15':{'Key':'02:00:00:00:00:15','Name':'Nouvel equipement',
           'DeviceType':'HomePlug','Active':True,'InterfaceName':'ETH3','Password':'SECRET'}}})
    hass.config_entries=types.SimpleNamespace(async_entries=lambda domain:[types.SimpleNamespace(runtime_data=coordinator)] if domain=='livebox' else [])
    await m.websocket_topology(hass,conn,{'id':22,'type':'livebox_reseau/topology'})
    assert conn.last['count']==5
    assert topo_api.calls==1
    assert conn.last['nodes'][2]['parent']==conn.last['nodes'][1]['id']
    assert conn.last['devices'][0]['device_type']=='HomePlug'
    assert 'SECRET' not in repr(conn.last)
    await m.websocket_topology(hass,conn,{'id':23,'type':'livebox_reseau/topology'})
    assert topo_api.calls==1, 'Cache 15 minutes non appliqué'
    assert 'overrides' not in conn.last
    await m.websocket_topology(hass,conn,{'id':24,'type':'livebox_reseau/topology','refresh':True})
    assert topo_api.calls==1, 'Rafraîchissement sans limite sollicite trop la Livebox'
    hass.data['livebox_reseau']['topology_cached_at']-=m.TOPOLOGY_FORCE_MIN_SECONDS+1
    await m.websocket_topology(hass,conn,{'id':25,'type':'livebox_reseau/topology','refresh':True})
    assert topo_api.calls==2, 'Rafraîchissement forcé attendu après 45 secondes'
    assert hass.data['livebox_reseau']['overrides']['mac:AA']['name']=='Point Wi-Fi'
    # Nouveau WebSocket : utilise bien les registres HA et aucune écriture.
    fake_devices={'ap':types.SimpleNamespace(connections={('mac','02:00:00:00:01:01')},
                     name='Cudy Arrière',name_by_user=None,via_device_id=None),
                  'client':types.SimpleNamespace(connections={('mac','02:00:00:00:01:02')},
                     name='2.4G WiFi',name_by_user=None,via_device_id='ap'),
                  'shelly':types.SimpleNamespace(connections={('mac','02:00:00:00:01:02')},
                     name='Shelly',name_by_user=None,via_device_id=None)}
    fake_entities={eid:types.SimpleNamespace(platform=platform,device_id=device,entity_id=eid)
        for eid,platform,device in [
          ('sensor.ap_lan_ip','cudy_router','ap'),
          ('sensor.2_4g_wifi_ip_address','cudy_router','client'),
          ('sensor.2_4g_wifi_signal','cudy_router','client'),
          ('sensor.shellyplugsg3_test_force_du_signal','shelly','shelly')]}
    hass.states=types.SimpleNamespace(get=lambda entity: {
       'sensor.ap_lan_ip':'192.0.2.52',
       'sensor.2_4g_wifi_ip_address':'192.0.2.53',
       'sensor.2_4g_wifi_signal':'-62 dBm',
       'sensor.shellyplugsg3_test_force_du_signal':'-57'
    }.get(entity) and types.SimpleNamespace(state={
       'sensor.ap_lan_ip':'192.0.2.52',
       'sensor.2_4g_wifi_ip_address':'192.0.2.53',
       'sensor.2_4g_wifi_signal':'-62 dBm',
       'sensor.shellyplugsg3_test_force_du_signal':'-57'}[entity]))
    devreg=types.ModuleType('homeassistant.helpers.device_registry')
    devreg.async_get=lambda hass:types.SimpleNamespace(devices=fake_devices)
    entreg=types.ModuleType('homeassistant.helpers.entity_registry')
    entreg.async_get=lambda hass:types.SimpleNamespace(entities=fake_entities)
    helpers.device_registry=devreg
    helpers.entity_registry=entreg
    sys.modules['homeassistant.helpers.device_registry']=devreg
    sys.modules['homeassistant.helpers.entity_registry']=entreg
    m.websocket_radio(hass,conn,{'id':33,'type':'livebox_reseau/radio'})
    assert len(conn.last['access_points'])==1 and len(conn.last['access_points'][0]['clients'])==1
    assert len(conn.last['shelly_signals'])==1
    assert conn.last['access_points'][0]['clients'][0]['signal_entity']=='sensor.2_4g_wifi_signal'
    m.websocket_get(hass,conn,{'id':9})
    assert conn.last['overrides']['mac:AA']['name']=='Point Wi-Fi' and conn.last['revision']==4
    print('BACKEND_TESTS_OK: commandes, ressource HA, persistance + diffusion simulées')
asyncio.run(main())
