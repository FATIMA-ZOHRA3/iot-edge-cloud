# Architecture

## Vue d'ensemble : un broker, deux traitements

```mermaid
flowchart LR
    S["Simulateur"]
    M[("Mosquitto<br/>broker MQTT unique")]
    E["Edge<br/>filtre par capteur + alertes"]
    C["Cloud<br/>moyenne glissante"]
    I[("InfluxDB<br/>iot_results")]
    G["Grafana"]
    B["benchmark.py"]

    S -- "iot/sensors/<id>" --> M
    M -- "iot/sensors/#" --> E
    M -- "iot/sensors/#" --> C
    E -- "iot/edge/results" --> M
    C -- "iot/cloud/results" --> M
    E --> I
    C --> I
    I --> G
    M -. "3 flux MQTT" .-> B
```

Le simulateur publie les mesures sur un broker Mosquitto. Edge et Cloud s'abonnent au même topic générique et traitent chaque mesure indépendamment. Ils publient leurs résultats sur deux topics distincts et les écrivent dans InfluxDB. `benchmark.py` écoute le flux brut et les deux flux de résultats.

Les services sont orchestrés par [Docker Compose](../docker-compose.yml). Les descriptions des traitements se trouvent dans [edge/processor.py](../edge/processor.py), [cloud/consumer.py](../cloud/consumer.py) et [simulator/](../simulator/).

## Pourquoi cette architecture

- **Un broker partagé** : Edge et Cloud reçoivent les mêmes mesures brutes; le simulateur n'a pas à connaître les consommateurs.
- **Deux services séparés** : Edge et Cloud ont chacun leur conteneur et leur logique de traitement. Le Cloud peut être arrêté sans arrêter l'Edge.
- **Filtrage local** : Edge compte les mesures par capteur, conserve une mesure sur `EDGE_BATCH` pour chacun et transmet toutes les alertes qui dépassent `ALERT_THRESHOLD`.
- **Traitement Cloud configurable** : par défaut, le Cloud traite les messages séquentiellement. `CLOUD_WORKERS` permet d'utiliser plusieurs travailleurs; un verrou protège chaque mise à jour des fenêtres glissantes.
- **Mesure distincte du stockage** : le benchmark écoute MQTT; InfluxDB conserve les champs de résultats et Grafana les visualise.

## Contrat entre les services

### Topics MQTT

| Topic | Publié par | Abonnés | Contenu |
|-------|------------|---------|---------|
| `iot/sensors/<id>` | Simulateur | Edge, Cloud, benchmark | Mesure brute d'un capteur |
| `iot/edge/results` | Edge | benchmark | Mesure conservée et indicateur d'alerte |
| `iot/cloud/results` | Cloud | benchmark | Moyenne glissante et informations de traitement |

Edge et Cloud s'abonnent à `iot/sensors/#`. Les publications MQTT utilisent QoS 1.

### Contenu des messages JSON

Dans les exemples ci-dessous, les chaînes entre chevrons sont des placeholders. Les champs `temperature`, `humidity`, `vibration`, `processing_ms` et `avg_temperature` sont des nombres; `is_alert` est un booléen et `window_size` un entier.

La mesure brute produite par [simulator/sensors.py](../simulator/sensors.py) contient :

```json
{
  "sensor_id": "<identifiant du capteur>",
  "timestamp": "<horodatage UTC>",
  "temperature": "<nombre>",
  "humidity": "<nombre>",
  "vibration": "<nombre>"
}
```

Le résultat Edge contient les champs suivants :

```json
{
  "scenario": "edge",
  "sensor_id": "<identifiant du capteur>",
  "source_timestamp": "<horodatage source>",
  "processed_timestamp": "<horodatage de traitement>",
  "temperature": "<température>",
  "is_alert": "<booléen>",
  "processing_ms": "<durée en millisecondes>"
}
```

Le résultat Cloud contient les champs suivants :

```json
{
  "scenario": "cloud",
  "sensor_id": "<identifiant du capteur>",
  "source_timestamp": "<horodatage source>",
  "processed_timestamp": "<horodatage de traitement>",
  "avg_temperature": "<moyenne de la fenêtre>",
  "window_size": "<nombre de valeurs dans la fenêtre>",
  "processing_ms": "<durée en millisecondes>"
}
```

`processing_ms` est le temps de traitement interne. Côté Cloud, il ne comprend pas l'attente éventuelle dans la file avant qu'un travailleur prenne le message.

### InfluxDB

Les deux services écrivent dans la mesure `iot_results`, dans le bucket `iot`. Les tags communs sont `scenario` (`edge` ou `cloud`) et `sensor_id`.

| Service | Champs écrits |
|---------|---------------|
| Edge | `temperature`, `is_alert`, `processing_ms` |
| Cloud | `temperature` (valeur de `avg_temperature` dans le JSON), `processing_ms` |

`window_size` et `avg_temperature` ne sont pas des champs InfluxDB. Les écritures sont mises en lots; à l'arrêt propre, les services ferment l'API d'écriture pour vider le tampon.

## Ce que mesure `benchmark.py`

Le benchmark s'abonne à trois flux MQTT :

| Nom du flux | Topic | Mesures |
|-------------|-------|---------|
| `capteurs` | `iot/sensors/#` | nombre de messages, octets reçus et latence moyenne |
| `cloud` | `iot/cloud/results` | nombre de résultats, octets reçus et latence moyenne |
| `edge` | `iot/edge/results` | nombre de résultats, octets reçus et latence moyenne |

La latence de bout en bout est calculée entre l'horodatage de la mesure source et l'heure de réception du message par le benchmark. Pour les résultats, le code utilise `source_timestamp`; pour les mesures brutes, il utilise `timestamp`. Cette mesure n'est pas le champ `processing_ms`.

## Limites

- La simulation se déroule sur une seule machine et utilise un seul broker. Le délai Cloud configuré à `0,2 s` est artificiel; il ne représente pas un réseau distant.
- Le simulateur publie les capteurs les uns à la suite des autres, sans pause entre deux capteurs, puis attend l'intervalle suivant. Les mesures arrivent donc par rafales.
- Avec `CLOUD_WORKERS` supérieur à un, le verrou protège les fenêtres glissantes, mais l'ordre de traitement de deux messages du même capteur n'est pas garanti.
- Les écritures InfluxDB sont différées par le tampon, selon `INFLUX_BATCH_SIZE` et `INFLUX_FLUSH_MS`.
- `coupure.py` arrête le conteneur Cloud, attend, puis le redémarre; il ne met pas les messages en tampon et ne vérifie pas leur rattrapage.

L'ancienne description mentionnait deux brokers, `EDGE_MODE`, les scénarios A/B, les topics `iot/uplink/*` et `iot/edge/local`, ainsi que `UPLINK_BUFFER_MAX`. Aucun de ces éléments n'existe dans le code actuel; ils ont été retirés de cette architecture.
