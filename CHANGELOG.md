# Changelog

## Optimisations du benchmark

### Filtre Edge appliqué par capteur

- **Fichiers :** `edge/processor.py`, `README.md`, `docs/ARCHITECTURE.md`.
- **Raison :** un compteur global biaisait le filtre lorsque les capteurs publiaient dans le même ordre; certains capteurs étaient retenus plus souvent que d'autres.
- **Effet mesuré :** aucun effet mesurable sur la bande passante; le ratio global du filtre ne change pas.

### Écritures InfluxDB par lots

- **Fichiers :** `edge/processor.py`, `cloud/consumer.py`, `docker-compose.yml`, `.env.example`, `README.md`, `docs/ARCHITECTURE.md`.
- **Raison :** remplacer l'écriture bloquante à chaque message par des lots, avec les mêmes paramètres dans Edge et Cloud.
- **Effet mesuré :** l'effet propre des lots sur la latence n'a pas été isolé dans les essais. Une donnée peut apparaître jusqu'à une seconde plus tard dans InfluxDB.

### Parallélisme Cloud configurable

- **Fichiers :** `cloud/consumer.py`, `docker-compose.yml`, `.env.example`, `run_benchmarks.ps1`, `README.md`, `docs/ARCHITECTURE.md`, `docs/RAPPORT_partie_A.md`.
- **Raison :** comparer le traitement séquentiel par défaut avec un traitement parallèle, tout en protégeant les fenêtres glissantes par un verrou.
- **Effet mesuré :** latence moyenne Cloud séquentielle puis avec quatre travailleurs : 211 → 208 ms à un capteur, 612 → 265 ms à cinq, 2 373 → 381 ms à dix et 47 066 → 621 ms à vingt. À vingt capteurs en séquentiel, cette latence n'est pas stable : la file grandit et les messages en attente ne sont pas comptés. En parallèle, l'ordre de traitement de deux messages du même capteur n'est pas garanti.

### Robustesse des services

- **Fichiers :** `docker-compose.yml`, `simulator/publisher.py`, `edge/processor.py`, `cloud/consumer.py`, `README.md`, `docs/ARCHITECTURE.md`.
- **Raison :** attendre la disponibilité des dépendances, réessayer la connexion MQTT, ignorer les messages invalides et vider le tampon InfluxDB lors d'un arrêt propre.
- **Effet mesuré :** aucun effet distinct sur les mesures de latence ou de bande passante n'a été isolé.

### Essais reproductibles et analyse

- **Fichiers :** `run_benchmarks.ps1`, `benchmark.py`, `aggregate_results.py`, `plot_results.py`, `requirements.txt`, `docs/resultats_charge.csv`, `README.md`.
- **Raison :** répéter les essais avec les mêmes durées et paramètres, ajouter les métadonnées des essais, puis calculer les moyennes et écarts-types et générer les graphiques.
- **Effet mesuré :** les résultats comparatifs sont calculés sur trois essais de 120 secondes par configuration; l'automatisation ne constitue pas un gain de performance en soi.

### Dashboard Grafana

- **Fichiers :** `dashboard/iot-edge-cloud.json`, `dashboard/README.md`, `README.md`.
- **Raison :** filtrer l'affichage par capteur, rendre les alertes Edge visibles et garder des couleurs cohérentes.
- **Effet mesuré :** aucun effet sur les mesures du benchmark; il s'agit d'une amélioration de visualisation.
