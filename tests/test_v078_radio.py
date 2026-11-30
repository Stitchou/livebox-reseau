"""Lectures Cudy/Shelly depuis registres Home Assistant simulés."""
from pathlib import Path
import importlib.util
from types import SimpleNamespace

p=Path(__file__).resolve().parents[1]/'custom_components/livebox_reseau/radio.py'
spec=importlib.util.spec_from_file_location('lb_radio',p)
module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)


def dev(mac, name, parent=None):
    return SimpleNamespace(connections={('mac', mac)}, name=name, name_by_user=None, via_device_id=parent)


def ent(domain, dev_id, entity_id):
    return SimpleNamespace(platform=domain, device_id=dev_id, entity_id=entity_id)


def test_radio_sources():
    registry={
        'ap_a':dev('02:11:22:33:44:A0','Avant'),
        'ap_b':dev('02:11:22:33:44:B0','Arrière'),
        'a1':dev('02:22:33:44:55:01','2.4G WiFi','ap_a'),
        'a2':dev('02:22:33:44:55:02','2.4G WiFi','ap_a'),
        'b1':dev('02:22:33:44:55:03','2.4G WiFi','ap_b'),
        'sh_a':dev('02:22:33:44:55:03','Shelly Jardin'),
        'sh_b':dev('02:22:33:44:55:04','Shelly Beem'),
        'sh_c':dev('02:22:33:44:55:05','Shelly Portail'),
        'sh_d':dev('02:22:33:44:55:06','Shelly Sunflower'),
    }
    entries={}
    states={}
    def add(domain,dev_id,entity_id,value):
        entries[entity_id]=ent(domain,dev_id,entity_id)
        states[entity_id]=SimpleNamespace(state=value)
    add('cudy_router','ap_a','sensor.mesh_e0be_lan_ip','192.0.2.58')
    add('cudy_router','ap_b','sensor.arriere_lan_ip','192.0.2.52')
    for i,dev_id,ip,signal in [(1,'a1','192.0.2.63','-36 dBm'),(2,'a2','192.0.2.65','-64 dBm'),(3,'b1','192.0.2.53','-62 dBm')]:
        suffix='' if i==1 else f'_{i}'
        add('cudy_router',dev_id,'sensor.2_4g_wifi_ip_address'+suffix,ip)
        add('cudy_router',dev_id,'sensor.2_4g_wifi_signal'+suffix,signal)
    for i,dev_id,signal in [(1,'sh_a','-57'),(2,'sh_b','-18'),(3,'sh_c','-13'),(4,'sh_d','-55')]:
        add('shelly',dev_id,f'sensor.shellyplugsg3_0{i}_force_du_signal',signal)
    hass=SimpleNamespace(states=SimpleNamespace(get=states.get))
    payload=module.collect_radio_sources(hass,SimpleNamespace(devices=registry),SimpleNamespace(entities=entries))
    assert len(payload['access_points'])==2
    points={ap['name']:ap for ap in payload['access_points']}
    assert points['Avant']['ip']=='192.0.2.58'
    assert points['Arrière']['ip']=='192.0.2.52'
    assert len(points['Avant']['clients'])==2
    assert len(points['Arrière']['clients'])==1
    assert points['Arrière']['clients'][0]['signal_entity']=='sensor.2_4g_wifi_signal_3'
    assert points['Arrière']['clients'][0]['band']=='2,4 GHz'
    assert len(payload['shelly_signals'])==4
    assert any(x['mac']=='022233445503' for x in payload['shelly_signals'])
    assert not any('rssi' in c for ap in points.values() for c in ap['clients'])
