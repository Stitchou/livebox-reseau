"""Inventaire Wi-Fi Cudy et capteurs RSSI Shelly (lecture seule).

Le registre des appareils fournit les vraies relations via_device_id Cudy.
Les MAC servent exclusivement à enrichir les nœuds déjà connus d'Orange,
sans réaffecter les prises Shelly à un autre point d'accès.
"""

from __future__ import annotations

import re
from collections import defaultdict
from typing import Any


def canonical_mac(value: Any) -> str:
    compact = re.sub(r"[^a-fA-F0-9]", "", str(value or "")).upper()
    return compact if re.fullmatch(r"[0-9A-F]{12}", compact) else ""


def device_mac(device: Any) -> str:
    if device is None:
        return ""
    for kind, value in getattr(device, "connections", ()) or ():
        if kind == "mac":
            mac = canonical_mac(value)
            if mac:
                return mac
    return ""


def _state(hass: Any, entity_id: str) -> str:
    s = hass.states.get(entity_id)
    return str(s.state).strip() if s is not None else ""


def collect_radio_sources(hass: Any, devices: Any, entities: Any) -> dict:
    """Extrait uniquement les IP/MAC/capteurs nécessaires au dashboard.

    On n'infère jamais un lien physique depuis un nom ou un port Ethernet.
    Les clients Wi-Fi Cudy sont rattachés par via_device_id exclusivement.
    """
    registry_devices = devices.devices
    cudy_entities: dict[str, list[str]] = defaultdict(list)
    shelly_entities: dict[str, list[str]] = defaultdict(list)
    for entry in entities.entities.values():
        device_id = getattr(entry, "device_id", None)
        eid = getattr(entry, "entity_id", "")
        if not device_id or device_id not in registry_devices or not eid.startswith("sensor."):
            continue
        if getattr(entry, "platform", "") == "cudy_router":
            cudy_entities[device_id].append(eid)
        elif getattr(entry, "platform", "") == "shelly":
            shelly_entities[device_id].append(eid)

    access_points = {}
    for device_id, entity_ids in cudy_entities.items():
        dev = registry_devices[device_id]
        # Le firmware peut enregistrer un AP mesh comme enfant d'un autre AP.
        # Sa présence d'un capteur LAN IP le distingue d'un client Wi-Fi.
        if getattr(dev, "via_device_id", None) and not any(
            eid.endswith("_lan_ip") for eid in entity_ids
        ):
            continue
        ip = ""
        for eid in sorted(entity_ids):
            if eid.endswith("_lan_ip") or eid.endswith("_wan_ip"):
                value = _state(hass, eid)
                if value and value not in ("unknown", "unavailable"):
                    if eid.endswith("_lan_ip") or not ip:
                        ip = value
        access_points[device_id] = {
            "id": str(device_id),
            "name": str(getattr(dev, "name_by_user", None) or getattr(dev, "name", None) or "Cudy")[:100],
            "mac": device_mac(dev),
            "ip": ip[:55],
            "clients": [],
        }

    seen = set()
    for device_id, entity_ids in cudy_entities.items():
        dev = registry_devices[device_id]
        parent = getattr(dev, "via_device_id", None)
        if parent not in access_points:
            continue
        mac = device_mac(dev)
        if not mac or mac in seen:
            continue
        ip_entity = next((e for e in sorted(entity_ids) if re.search(r"_ip_address(?:_\d+)?$", e)), None)
        signal_entity = next((e for e in sorted(entity_ids) if re.search(r"_signal(?:_\d+)?$", e)), None)
        if not ip_entity or not signal_entity:
            continue
        ip = _state(hass, ip_entity)
        if not ip or ip in ("unknown", "unavailable"):
            continue
        seen.add(mac)
        client = {
            "mac": mac,
            "ip": ip[:55],
            "name": str(getattr(dev, "name_by_user", None) or getattr(dev, "name", None) or "Client Cudy")[:100],
            "signal_entity": signal_entity,
        }
        if re.search(r"2[._]4g|2\.4g", ip_entity, re.I):
            client["band"] = "2,4 GHz"
        elif re.search(r"(?:^|_)5g", ip_entity, re.I):
            client["band"] = "5 GHz"
        access_points[parent]["clients"].append(client)

    signals = []
    seen_shelly = set()
    for device_id, entity_ids in shelly_entities.items():
        mac = device_mac(registry_devices[device_id])
        if not mac or mac in seen_shelly:
            continue
        eid = next((e for e in sorted(entity_ids) if e.endswith((
            "_force_du_signal", "_signal_strength", "_wifi_signal", "_rssi"
        ))), None)
        if eid:
            signals.append({"mac": mac, "entity_id": eid})
            seen_shelly.add(mac)

    return {
        "access_points": list(access_points.values())[:40],
        "shelly_signals": signals[:250],
    }
