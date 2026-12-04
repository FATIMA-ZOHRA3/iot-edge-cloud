# IoT Edge–Cloud avec capteurs simulés

Plateforme qui compare deux manières de traiter des mesures de capteurs :

- **Cloud** : chaque mesure est traitée par un service avec un délai artificiel; le traitement est séquentiel par défaut et peut être parallélisé.
- **Edge** : un service local applique le filtre séparément à chaque capteur et transmet toutes les alertes.

Tout tourne dans des conteneurs Docker, avec un broker MQTT, une base InfluxDB et un tableau de bord Grafana.

> Le délai du Cloud (0,2 s par mesure) est **artificiel**. Les résultats décrivent une simulation sur une seule machine, pas un déploiement distant.

## Architecture

```mermaid
flowchart LR
    S["Simulateur de capteurs"]
    M[("Mosquitto<br/>MQTT")]
    E["Edge<br/>1 mesure sur 5 par capteur + alertes"]
    C["Cloud simulé<br/>délai 0,2 s + moyenne glissante"]
    I[("InfluxDB")]
    G["Grafana"]

    S -- "iot/sensors/id" --> M
    M --> E
    M --> C
    E -- "iot/edge/results" --> M
    C -- "iot/cloud/results" --> M
    E -- "scenario=edge" --> I
    C -- "scenario=cloud" --> I
    I --> G
```

Les services Edge et Cloud s'abonnent au même flux de mesures et publient leurs résultats séparément. Ils sont dans des conteneurs distincts : le script de coupure peut arrêter le Cloud sans arrêter l'Edge.

## Prérequis

- Docker avec Docker Compose
- Git
- Python 3 (pour `benchmark.py`, `coupure.py` et les scripts d'analyse)

## Démarrage

```bash
git clone https://github.com/FATIMA-ZOHRA3/iot-edge-cloud.git
cd iot-edge-cloud
docker compose up -d --build
docker compose ps
```

Six services doivent être `running` : `mosquitto`, `influxdb`, `grafana`, `simulator`, `cloud`, `edge`.

| Service | Adresse | Identifiants (développement uniquement) |
|---------|---------|----------------------------------------|
| Grafana | http://localhost:3000 | `admin` / `motdepasse-iot-2026` |
| InfluxDB | http://localhost:8086 | `admin` / `motdepasse-iot-2026` |
| MQTT | `localhost:1883` | sans authentification |

Arrêter : `docker compose down` (les données d'InfluxDB et de Grafana sont conservées dans des volumes).

> Ces identifiants servent uniquement aux essais en local. Ne les réutilise pas ailleurs.

## Tableau de bord Grafana

Le dashboard **IoT Edge vs Cloud** est chargé automatiquement au démarrage : ouvrir http://localhost:3000 puis **Dashboards**. Il contient quatre panneaux :

1. **Temps de traitement interne Edge vs Cloud** : champ `processing_ms` en millisecondes, sur une échelle logarithmique.
2. **Débit** : résultats par seconde.
3. **Température en temps réel** : moyenne Cloud et valeurs Edge, avec le seuil d'alerte.
4. **Alertes détectées par l'Edge** : nombre d'alertes par fenêtre.

La variable **Capteur** filtre les panneaux. Les couleurs des séries sont fixes : Cloud en vert et Edge en jaune. `processing_ms` mesure le temps passé dans le service; il ne représente pas la latence de bout en bout mesurée par `benchmark.py`.

La configuration de la source et du chargement du dashboard se trouve dans `grafana/provisioning/`; le JSON versionné est dans `dashboard/iot-edge-cloud.json`.

## Voir les messages MQTT

```bash
docker compose exec mosquitto mosquitto_sub -h localhost -t "iot/#" -v
```

| Topic | Contenu |
|-------|---------|
| `iot/sensors/<id>` | mesure brute d'un capteur |
| `iot/edge/results` | mesure retenue par l'Edge et indicateur d'alerte |
| `iot/cloud/results` | moyenne glissante calculée par le Cloud |

## Configuration

Les réglages sont définis dans `docker-compose.yml`. Les valeurs provenant du fichier `.env.example` peuvent être personnalisées en copiant ce fichier vers `.env`; `.env` est ignoré par Git.

| Variable Compose | Service | Rôle | Valeur par défaut |
|------------------|---------|------|-------------------|
| `MQTT_HOST` | simulator, cloud, edge | nom du broker MQTT | `mosquitto` |
| `N_SENSORS` | simulator | nombre de capteurs | `1` |
| `INTERVAL_SECONDS` | simulator | intervalle de publication | `2` |
| `INFLUX_URL` | cloud, edge | adresse d'InfluxDB | `http://influxdb:8086` |
| `INFLUX_TOKEN` | cloud, edge, influxdb | jeton d'administration InfluxDB | `iot-token-dev` |
| `INFLUX_ORG` | cloud, edge | organisation InfluxDB | `ensah` |
| `INFLUX_BUCKET` | cloud, edge | bucket InfluxDB | `iot` |
| `CLOUD_DELAY_SECONDS` | cloud | délai artificiel par mesure | `0.2` |
| `WINDOW_SIZE` | cloud | taille de la moyenne glissante | `10` |
| `CLOUD_WORKERS` | cloud | traitements parallèles (`1` = séquentiel) | `1` |
| `INFLUX_BATCH_SIZE` | cloud, edge | taille des lots d'écriture | `50` |
| `INFLUX_FLUSH_MS` | cloud, edge | intervalle d'envoi des lots (ms) | `1000` |
| `EDGE_BATCH` | edge | filtre : une mesure sur N par capteur | `5` |
| `ALERT_THRESHOLD` | edge | seuil d'alerte en °C | `32.0` |
| `DOCKER_INFLUXDB_INIT_MODE` | influxdb | mode d'initialisation | `setup` |
| `DOCKER_INFLUXDB_INIT_USERNAME` | influxdb | utilisateur initial | `admin` |
| `DOCKER_INFLUXDB_INIT_PASSWORD` | influxdb | mot de passe initial | `INFLUX_PASSWORD` ou `motdepasse-iot-2026` |
| `DOCKER_INFLUXDB_INIT_ORG` | influxdb | organisation initiale | `ensah` |
| `DOCKER_INFLUXDB_INIT_BUCKET` | influxdb | bucket initial | `iot` |
| `DOCKER_INFLUXDB_INIT_ADMIN_TOKEN` | influxdb | jeton initial | `INFLUX_TOKEN` ou `iot-token-dev` |
| `GF_SECURITY_ADMIN_USER` | grafana | utilisateur administrateur | `admin` |
| `GF_SECURITY_ADMIN_PASSWORD` | grafana | mot de passe administrateur | `GRAFANA_PASSWORD` ou `motdepasse-iot-2026` |

`.env.example` fournit `INFLUX_TOKEN`, `INFLUX_PASSWORD`, `GRAFANA_PASSWORD`, `N_SENSORS`, `INTERVAL_SECONDS`, `CLOUD_WORKERS`, `INFLUX_BATCH_SIZE` et `INFLUX_FLUSH_MS`.

Pour lancer le simulateur avec plusieurs capteurs :

```bash
N_SENSORS=5 docker compose up -d --build
N_SENSORS=10 docker compose up -d --build
```

Le filtre Edge est appliqué indépendamment pour chaque capteur. Le ratio global du filtre ne change pas; les alertes restent transmises en plus des mesures filtrées.

## Benchmark

Pendant une durée donnée, `benchmark.py` mesure les messages, les octets et la latence moyenne de trois flux : `capteurs`, `cloud` et `edge`. La latence est calculée entre l'horodatage source et la réception du message de résultat par le benchmark.

```bash
python -m pip install -r requirements.txt
python benchmark.py --duration 120
```

Les services doivent tourner. Le résultat est affiché et écrit dans `results/benchmark.csv`. Les options `--output`, `--nb-capteurs` et `--essai` permettent de choisir le fichier et d'ajouter les métadonnées de l'essai.

Pour inclure les métadonnées d'un essai et choisir le chemin de sortie :

```bash
python benchmark.py --duration 120 --nb-capteurs 5 --essai 1 --output results/bench_5capteurs_essai1.csv
```

Le fichier agrégé actuellement disponible est [docs/resultats_charge.csv](docs/resultats_charge.csv). Il ne distingue pas le nombre de travailleurs Cloud; la comparaison des modes séquentiel et parallèle est donc présentée dans le tableau ci-dessous. Les essais automatisés effectuent trois essais de 120 secondes pour 1, 5, 10 et 20 capteurs par défaut :

```powershell
.\run_benchmarks.ps1
.\run_benchmarks.ps1 -Capteurs 1,5,10,20 -Essais 3 -Duree 120 -CloudWorkers 4
```

Après les essais, agrégez les CSV et créez les graphiques :

```powershell
python aggregate_results.py
python plot_results.py
```

`aggregate_results.py` écrit les moyennes et écarts-types dans `docs/resultats_charge.csv` et affiche le tableau Markdown. `plot_results.py` produit `docs/latence_moyenne.png`, `docs/messages_par_flux.png` et `docs/octets_par_flux.png`.

Avant de relancer les essais, sauvegardez le dossier `results/` : les fichiers CSV portant le même nom sont écrasés. Sous Windows PowerShell 5.1, le script doit être enregistré en UTF-8 avec BOM pour préserver les caractères accentués; le fichier actuellement présent dans le dépôt est sans BOM.

### Résultats

Latence moyenne de bout en bout, en millisecondes, moyennée sur trois essais de 120 secondes sur une seule machine :

| Capteurs | Cloud séquentiel | Cloud 4 travailleurs | Edge séquentiel | Edge 4 travailleurs |
|---------:|-----------------:|---------------------:|----------------:|--------------------:|
| 1 | 211 | 208 | 9,2 | 13,5 |
| 5 | 612 | 265 | 28,0 | 35,2 |
| 10 | 2 373 | 381 | 25,6 | 29,2 |
| 20 | 47 066 | 621 | 32,8 | 39,3 |

Part des messages sources traitée par le Cloud :

| Capteurs | Cloud séquentiel | Cloud 4 travailleurs |
|---------:|-----------------:|---------------------:|
| 1 | 100 % | 100 % |
| 5 | 99,5 % | 100 % |
| 10 | 98,5 % | 100 % |
| 20 | 49,8 % | 100 % |

L'Edge envoie environ 33 à 35 % des messages et 54 à 58 % des octets des capteurs. Le Cloud envoie environ 170 % des octets des capteurs, car ses résultats contiennent des champs supplémentaires. Ces ratios de bande passante sont identiques avant et après les optimisations.

### Ce qui a changé

1. **Filtre Edge par capteur** : chaque capteur a son propre compteur. Cela évite de toujours retenir les mêmes capteurs lorsque leurs publications suivent le même ordre; le ratio global du filtre ne change pas. Aucun effet mesurable sur la bande passante n'est attendu.
2. **Écritures InfluxDB par lots** : Edge et Cloud utilisent `INFLUX_BATCH_SIZE=50` et `INFLUX_FLUSH_MS=1000` au lieu d'écritures bloquantes par message. Cela réduit le coût d'une écriture par message; une donnée peut toutefois apparaître jusqu'à une seconde plus tard dans InfluxDB.
3. **Parallélisme Cloud optionnel** : `CLOUD_WORKERS=1` garde le traitement séquentiel; une valeur de `4` permet de traiter plusieurs messages simultanément. Un verrou protège les fenêtres glissantes, mais l'ordre de traitement de deux messages d'un même capteur n'est alors pas garanti. Les latences mesurées figurent dans les tableaux ci-dessus.
4. **Robustesse** : healthchecks et dépendances conditionnelles, redémarrage des services, reconnexion MQTT, rejet des messages invalides et fermeture avec vidage du tampon. Ces mécanismes réduisent les échecs de démarrage et de fermeture; aucun effet de performance distinct n'a été mesuré.
5. **Essais reproductibles** : `run_benchmarks.ps1` relance les services entre les essais; `aggregate_results.py` calcule moyennes et écarts-types; `plot_results.py` produit les graphiques. Les options de `benchmark.py` associent un nombre de capteurs et un numéro à chaque essai.
6. **Dashboard Grafana** : ajout de la variable « Capteur », du panneau « Alertes détectées par l'Edge » et de couleurs fixes. Cela facilite la lecture par capteur; aucun effet sur les mesures de performance.

Avec `CLOUD_WORKERS=1`, le Cloud séquentiel traite environ 5 messages par seconde (un message par délai de 0,2 s). Avec quatre travailleurs, la capacité théorique est d'environ 20 messages par seconde.

## Scénario de coupure du Cloud

```bash
python coupure.py
```

`coupure.py` arrête le service Cloud, attend la durée demandée (20 secondes par défaut), puis le redémarre. Le script ne met pas de messages en tampon et ne vérifie pas leur rattrapage.

Équivalent manuel : `docker compose stop cloud`, puis `docker compose start cloud`.

## Structure du dépôt

```
simulator/        capteurs simulés (sensors.py) et publication MQTT (publisher.py)
edge/             service Edge (processor.py)
cloud/            service Cloud simulé (consumer.py)
grafana/          configuration automatique de Grafana (source InfluxDB, dashboards)
dashboard/        dashboard Grafana au format JSON
docs/             rapport, schéma d'architecture, captures et tableau des résultats
results/          mesures du benchmark (CSV, non versionnés)
benchmark.py      messages, octets et latence par flux
run_benchmarks.ps1 essais de charge automatisés
aggregate_results.py agrégation des essais et tableau Markdown
plot_results.py   génération des graphiques de résultats
coupure.py        simulation d'une coupure du Cloud
requirements.txt  dépendances Python des outils
docker-compose.yml  tous les services
mosquitto.conf    configuration du broker (essais locaux uniquement)
```

Voir aussi [l'architecture détaillée](docs/ARCHITECTURE.md), [les résultats agrégés](docs/resultats_charge.csv) et le [README du dashboard](dashboard/README.md).

## Limites

- La simulation se déroule sur une seule machine. Le délai Cloud de 0,2 s est artificiel et explique l'essentiel de l'écart de latence à faible charge; seuls la bande passante et le comportement sous charge sont des résultats robustes.
- À 20 capteurs, la latence Cloud séquentielle d'environ 47 secondes n'est pas stable : la file grossit pendant la mesure et les messages encore en attente ne sont pas comptés.
- Le simulateur publie les capteurs l'un après l'autre sans délai entre eux, puis attend l'intervalle : les publications arrivent donc en rafale, ce qui augmente la latence Cloud avec le nombre de capteurs même sans saturation.
- La latence Edge varie fortement à faible charge; à un capteur, les essais vont de 3,5 à 15,2 ms.
- Les anciennes valeurs (un seul essai) étaient, à 1, 5 et 10 capteurs, respectivement 212 / 634 / 4 912 ms pour le Cloud et 11,9 / 26,7 / 44,0 ms pour l'Edge. En particulier, le point à 10 capteurs ne permet pas de calculer un pourcentage précis.
- `processing_ms` dans Grafana mesure le temps passé dans le service, sans l'attente en file; ce n'est pas la latence de bout en bout de `benchmark.py`.

## Rapport

Voir [docs/RAPPORT_partie_A.md](docs/RAPPORT_partie_A.md) (introduction, problématique, architecture et choix techniques) et [son PDF](docs/Rapport_partie_A.pdf).

## Auteurs

Projet réalisé par Fatima Zohra (Dev A) et Safaa (Dev B), ENSAH.
