# Livebox Réseau — topologie pour Home Assistant

[![Home Assistant](https://img.shields.io/badge/Home%20Assistant-int%C3%A9gration%20personnalis%C3%A9e-41BDF5)](https://www.home-assistant.io/)
[![HACS](https://img.shields.io/badge/HACS-d%C3%A9p%C3%B4t%20personnalis%C3%A9-41BDF5)](https://www.hacs.xyz/)
![Version](https://img.shields.io/badge/version-v0.8.0-blue)

**Version 0.8.0 — Métro adaptatif et fiche appareil en fenêtre modale.** Le métro est la vue principale par défaut, la vue classique reste accessible. Les associations Orange/Linksys/Cudy et les RSSI Shelly sont conservés sans changement de topologie. Les tests automatisés sont passés sur données fictives ; la validation sur une installation Home Assistant réelle reste à effectuer.

Carte Lovelace affichant les ports de la Livebox, les équipements reliés et la hiérarchie des connexions. Les relations sont entièrement automatiques : pas de déplacement manuel des appareils. Les anciens réglages enregistrés dans `.storage/livebox_reseau_map` restent sur disque, mais **ne modifient plus la topologie**. Les options de la carte concernent son titre, les libellés de routeur et la vue au démarrage.

## Les deux vues (données synthétiques)

![Vue métro de la carte v0.8.0 sur PC](assets/metro-pc-fictif.png)

[Vue métro mobile](assets/metro-mobile-fictif.png) · [Fiche appareil mobile](assets/fiche-mobile-fictive.png)

- **Métro** : colonnes par interface sur une largeur de carte d'au moins 1100 px, branches verticales en dessous de ce seuil. Les couleurs et les relations parent/enfant sont conservées ; les appareils sont représentés par des stations sans bulles individuelles.
- **Classique** : ancien rendu graphique, accessible depuis la barre d'outils.
- Les deux vues utilisent les mêmes filtres et données. Les ports peuvent être dépliés/repliés ; dans le métro, les sous-branches disposent également d'un bouton dédié. Le choix via la barre d'outils est local à la carte ; la vue au démarrage se configure dans l'éditeur ou dans le YAML (`view: metro` ou `view: classic`). Une configuration existante sans `view` ouvre le métro.
- Au clic sur un appareil, les informations IP, MAC, type, connexion, fréquence, RSSI disponibles et état sont affichées dans une fenêtre modale centrée. Fermeture par Échap, croix, bouton Fermer ou clic à l'extérieur. Le bouton **Fiche HA** émet le même événement `hass-more-info` qu'avant et reste désactivé pour un nœud sans `device_tracker`.

## Aperçu de la vue classique (données synthétiques)

![Capture de test du composant v0.7.7 avec nœuds sans IP masqués, sans nom ni adresse personnelle](assets/topologie-exemple-fictif.png)

*Capture de référence de la vue classique réalisée avec le composant JavaScript et des appareils fictifs, avec des adresses de documentation `192.0.2.0/24`. L'image n'est pas une maquette artistique et ne représente pas les appareils du réseau réel.*

**Exemple du filtre v0.7.7 :** [case décochée (14 appareils)](assets/topologie-sans-ip-fictif.png) · [case cochée (19 appareils)](assets/topologie-sans-ip-affiches-fictif.png) · [vue mobile](assets/topologie-sans-ip-mobile-fictif.png).

## Dépendances

- **Obligatoire :** [Orange Livebox pour Home Assistant (`cyr-ius/hass-livebox-component`)](https://github.com/cyr-ius/hass-livebox-component), installée et configurée. L'API interne `TopologyDiagnostics` doit être accessible.
- **Facultative, mais recommandée pour les Velop :** [Linksys Velop (`uvjim/linksys_velop`)](https://github.com/uvjim/linksys_velop). Elle fournit les vrais clients Wi-Fi par nœud dans les capteurs `Connected Devices`.
- **Facultative, pour les clients Cudy :** intégration **Cudy Router** (`cudy_router`) configurée et remontant les capteurs d'IP et de signal des clients.
- **Facultative, pour les prises Shelly :** intégration officielle **Shelly** et ses capteurs « Force du signal ».
- **Inutiles pour cette version :** HomePlug AV, TP-Link WPA Powerline, accès administrateur aux CPL ou configuration cloud.

## Fonctionnement de la v0.8.0

### 1. Topologie Orange — source principale

La hiérarchie est importée depuis `TopologyDiagnostics → Children`. **Aucune branche n'est imposée à ETH2, ETH3 ou ETH4** : déplacer un CPL, switch, répéteur ou point d'accès ne nécessite pas de modifier les règles.

Les nœuds matériels sont reconnus à l'aide du champ Orange **`DeviceType`**, notamment :

| Type Livebox | Représentation |
| --- | --- |
| `HomePlug` | Bulle violette (indépendamment du nom) |
| `ExtenderWiFiPlus` | Candidat Velop ; vert lorsque les associations sont disponibles |
| `Switch`, `Switch4`, `Switch8` | Intermédiaire identifié par Orange |
| `Access Point` | Appareil et liaison selon la topologie Orange |
| Autres | Appareil standard ; pas de nœud intermédiaire fictif |

**Exemple concret de structure :** sous un port ETH donné, `CPL Master`, `CPL Spare1` et `Device-2536` sont trois frères si la Livebox les décrit au même niveau. `Device-2536` est violet parce que son `DeviceType` vaut `HomePlug`, même si son nom ne contient pas « CPL ». Un Cudy déclaré dans ses `Children` s'affiche en dessous.

**Correctif v0.7.5 :** pour tout équipement `HomePlug` qui dessert des appareils ordinaires (Cudy, téléphone, prise, etc.), la carte crée automatiquement une **zone violette « Équipements derrière CPL – NOM »**. Les équipements restent rattachés au CPL et au même niveau entre eux si c'est ainsi qu'Orange les déclare. Cela ne les transforme **pas** en clients Wi-Fi du Cudy. Un CPL intermédiaire qui ne dessert que d'autres CPL conserve de simples liaisons, sans cadre superflu.

### 2. Interfaces radio d'un CPL

On conserve les entités de l'adaptateur physique et les interfaces radio, **sans les fusionner**. Les suffixes `_2.4` / `_5` (et quelques variantes orthographiques) ne servent qu'à associer les radios à un **parent déjà identifié comme `HomePlug` par Orange**. Ils ne servent pas à classifier un appareil comme CPL.

```text
Port ETH courant
├── Adaptateur CPL principal (HomePlug)
├── Adaptateur CPL Wi-Fi (HomePlug)
│   └── Réseau Wi-Fi CPL (cadre violet)
│       ├── Adaptateur Wi-Fi_2.4 → clients 2,4 GHz
│       └── Adaptateur Wi-Fi_5   → clients 5 GHz, si présent
└── Autre adaptateur CPL (HomePlug)
    └── Équipements derrière CPL (cadre violet)
        ├── Point d'accès extérieur (si Children le confirme)
        └── Autres appareils déclarés sous cet adaptateur
```

Lorsque **une seule radio** est identifiée sous un adaptateur, les clients directs sous ce même adaptateur sont regroupés dans cette bande. Avec **plusieurs radios**, les clients non attribués explicitement par la Livebox restent sous l'adaptateur plutôt que d'être placés au hasard en 2,4 ou 5 GHz. La v0.7.7 ne sait pas interroger directement les clients Wi-Fi des CPL TP-Link.

### 3. Clients Velop — source Linksys

La carte détecte les capteurs Linksys `sensor.*connected_devices` dont l'attribut `devices` contient des clients. Le capteur est associé à un équipement Orange **déjà identifié comme `ExtenderWiFiPlus`** par la correspondance de son libellé `Connected Devices` et du nom du Velop. Les clients sont ensuite reliés par **MAC exacte**.

Seules les entrées Linksys `type: wireless` sont reconnues comme clients Wi-Fi du Velop. Les entrées `type: wired` (qui peuvent inclure d'autres équipements du LAN en mode pont) **ne sont pas regroupées sous ce Velop**. Si deux capteurs déclarent la même MAC, le rattachement est laissé incertain : on ne devine pas. Le détail de la fiche peut afficher la bande radio, le RSSI et le débit de liaison négocié.

**Limite :** si le capteur Linksys est renommé, absent ou ne fournit pas les clients, les associations Wi-Fi ne peuvent pas être garanties automatiquement. On conserve alors les relations `Children` de la Livebox sans appliquer de corrections manuelles.

### 4. Clients Cudy — source Cudy Router

Le composant Python interroge **en lecture seule** les registres HA pour retrouver les relations réelles `via_device_id` des clients vers les points d'accès Cudy. Il résout les deux points d'accès par **MAC ou IP**, les associe aux appareils déjà vus par Orange, puis relie chaque client par **MAC** en évitant les doublons. Les clients non présents dans les trackers Orange restent visibles si Cudy fournit leur IP et leur capteur de signal.

La **branche physique CPL/Ethernet est toujours celle d'Orange** : si l'AP n'y est pas retrouvé, sa bulle est affichée dans « Cudy · branche non identifiée » sans inventer une connexion. La mesure de puissance du client est lue depuis son capteur `sensor.*_signal` Cudy lors d'un clic : `Signal Cudy : -62 dBm`. Les valeurs sont rafraîchies dans Home Assistant et les associations recalculées toutes les 60 secondes.

### 5. RSSI des prises Shelly — sans déplacement

Les capteurs Shelly `sensor.shellyplugsg3_*_force_du_signal` sont rapprochés des appareils déjà affichés par **MAC**. La fiche de la prise affiche par exemple `Signal Shelly : -18 dBm`. **Ce mécanisme ne modifie aucun parent ni aucun groupe.** Shelly beem, Shelly IzyPortail et Shelly Sunflower restent derrière TP-Link Spare1 ; Shelly IzyJardin peut afficher à la fois son signal Shelly et celui mesuré par Cudy Arrière.

### 6. Trackers désactivés

L'intégration lit également l'inventaire déjà présent dans le coordinateur de l'intégration Orange. Les nouveaux appareils peuvent donc être affichés **même si leur `device_tracker` est désactivé dans Home Assistant**, dès lors qu'ils sont connus d'Orange et identifiables par MAC. L'inventaire transmis au navigateur se limite au nom, MAC, IP, type, interface et état actif ; aucun mot de passe ou donnée d'authentification.

### 7. Masquer ou afficher les appareils sans IP

La barre d'outils propose deux filtres indépendants : **« En ligne »** et **« Afficher sans IP »**.

- **Par défaut : case « Afficher sans IP » décochée.** Les `Device-xxxx` intermittents et les autres bulles sans adresse IP sont masqués uniquement à l'écran.
- **Case cochée :** toutes les bulles sans IP connues de la carte redeviennent visibles (y compris les adaptateurs CPL physiques). Cela permet de vérifier manuellement ce qui était caché.
- **Case décochée de nouveau :** la vue compacte revient immédiatement, sans nouvelle requête à la Livebox ni redémarrage de Home Assistant.
- Les nœuds masqués restent **dans le modèle interne** : leurs liaisons `Children` continuent de déterminer la structure. Si un CPL `HomePlug` sans IP dessert un Cudy ou des appareils avec IP, sa bulle disparaît, mais son **cadre violet garde le nom du CPL** et ses descendants visibles.
- Un intermédiaire non CPL sans IP peut être visuellement transparent : ses enfants avec IP restent visibles dans la branche Orange. Aucun équipement n'est effacé de l'inventaire Home Assistant.
- Les compteurs de la carte suivent le mode d'affichage : « appareils avec IP » lorsque les bulles sans IP sont masquées ; « appareils affichés » lorsque la case est cochée.

La case est un contrôle d'affichage local à la carte ; son état revient à **décoché après rechargement complet de la page**. Aucune modification du stockage HAOS ou du mapping n'est nécessaire.

### 8. Rafraîchissement, confidentialité, synchronisation

- Cache partagé du diagnostic Orange pendant 15 minutes pour éviter de surcharger la Livebox.
- Bouton **Actualiser** : demande une lecture forcée, limitée côté serveur à **une fois toutes les 45 secondes**.
- Les données Linksys viennent des états Home Assistant existants et ne nécessitent pas de requête réseau supplémentaire depuis la carte.
- Les associations Cudy/Shelly sont lues en WebSocket depuis les registres HA toutes les **60 secondes** et au clic sur « Actualiser » ; la carte ne commande aucun équipement. Le RSSI actuel est lu dans `hass.states` au moment d'ouvrir la fiche.
- Diagnostic exportable **sans MAC ni adresses IP** (mais il conserve les noms, donc à vérifier avant partage public).
- Aucun mapping manuel : la fiche appareil contient uniquement « Fiche HA » et le bouton de fermeture. Les anciens `overrides` HAOS sont préservés pour compatibilité, mais ignorés par la carte.
- Aucun changement au recorder, à MariaDB, aux équipements réseau ou à la politique de purge de Home Assistant.

## Installation avec HACS

1. Ajouter le dépôt GitHub `https://github.com/Stitchou/livebox-reseau` comme **intégration** personnalisée dans HACS si ce n'est pas déjà fait.
2. Après publication de la release `v0.8.0` sur GitHub, installer ou mettre à jour depuis HACS. Pour une installation manuelle, copier le dossier `custom_components/livebox_reseau` du ZIP dans `/config/custom_components/livebox_reseau` en remplaçant les fichiers existants, **sans désinstaller** l’intégration.
3. Redémarrer uniquement **Home Assistant Core** lors de la première installation, de la migration vers ce chargeur ou d’une modification Python.
4. Vérifier l'URL de la ressource Lovelace : `/livebox-reseau/livebox-topologie-loader.js` (mise à jour automatique en mode stockage, sinon corriger la ressource manuelle).
5. Recharger le navigateur (`Ctrl + Maj + R`) si l'ancienne carte est encore dans le cache.

### Mises à jour graphiques sans redémarrage Core

À partir de la v0.8.0, une ressource Lovelace permanente charge le fichier de la carte avec un paramètre unique à chaque nouveau chargement de page. Le serveur statique conserve ses en-têtes de cache longue durée désactivés. Le chargeur ne consulte pas la Livebox et ne lance aucune tâche périodique.

- **Première migration vers ce chargeur :** redémarrer Core une fois pour migrer automatiquement l’ancienne ressource. En mode YAML, remplacer l’ancienne URL par `/livebox-reseau/livebox-topologie-loader.js`, type `module`, puis recharger les ressources.
- **Mises à jour exclusivement frontend :** installer via HACS, puis recharger complètement le navigateur (Firefox : `Ctrl + Maj + R`) ; sur mobile, recharger l’application ou réinitialiser son cache frontend si nécessaire. Une carte déjà ouverte ne change pas de code sans rechargement de page.
- **Modifications Python, dépendances ou API backend :** redémarrer Core. En cas de doute sur le contenu d’une mise à jour, redémarrer Core.
- HACS peut continuer à demander un redémarrage : ce dépôt reste une intégration. Le chargeur ne modifie ni HACS ni ses notifications.
- Garder une seule ressource Livebox Réseau, celle du chargeur ; si une ancienne ressource a été ajoutée manuellement en double, la retirer des ressources Lovelace. Les autres ressources ne sont pas modifiées.

Les mises à jour ne suppriment pas `.storage/livebox_reseau_map`. Une sauvegarde Home Assistant reste recommandée avant toute mise à jour.

## Validation et limites

Tests fournis dans `tests/` :

```bash
python -m compileall -q custom_components/livebox_reseau
pytest -q tests/test_topology.py tests/test_backend.py
node --check custom_components/livebox_reseau/frontend/livebox-topologie-card.js
node --input-type=module --check < custom_components/livebox_reseau/frontend/livebox-topologie-loader.js
node --experimental-vm-modules tests/test_frontend_reload.cjs
node tests/test_v074_dynamic.cjs
node tests/test_grid_options.cjs
node tests/test_v078_radio.cjs
pytest -q tests/test_v078_radio.py tests/test_v078_ui.py tests/test_v080_ui.py
python tests/test_v074_ui.py
python tests/test_v075_ui.py        # Nécessite Playwright + Chromium
python tests/test_v076_ui.py        # Teste la fiche sans mapping manuel
python tests/test_v077_no_ip.py     # Masqué -> affiché -> masqué, sur PC et mobile
```

Les scénarios de test comprennent : trois HomePlug au même niveau, nouveau CPL de nom neutre, Cudy et trois appareils frères sous le même CPL avec cadre violet, absence de faux rattachement au Cudy, deux radios distinctes, déplacement ETH, clients Linksys Wi-Fi vs wired, conflit entre deux Velop, inventaire sans tracker et affichage mobile 375 px.

**Non vérifié :** fonctionnement de la v0.8.0 sur une instance HAOS réelle, rendu dans les tableaux de bord et ouverture effective de la fiche HA (l’événement est testé en navigateur). Les tests utilisent des jeux de données fictifs, dont un navigateur Chromium, et vérifient la conservation des parents Spare1. Le modèle d'attribution par fréquence des CPL reste limité par les détails réellement remontés dans `Children`.

## Documentation complémentaire

Historique : [CHANGELOG.md](CHANGELOG.md). Projet : [Stitchou/livebox-reseau](https://github.com/Stitchou/livebox-reseau).
