# Dashboard Grafana

Le dashboard **IoT Edge vs Cloud** est défini dans [`iot-edge-cloud.json`](iot-edge-cloud.json) et chargé depuis `dashboard/` par le provider de fichiers Grafana. Le dossier est monté en lecture seule dans le conteneur.

## Panneaux et filtres

Le dashboard contient quatre panneaux :

1. **Temps de traitement interne Edge vs Cloud (ms)** : champ `processing_ms`, affiché sur une échelle logarithmique.
2. **Débit (messages par seconde) Edge vs Cloud** : nombre de résultats par seconde, calculé sur des fenêtres de 10 secondes.
3. **Température en temps réel** : température Edge et moyenne glissante Cloud, avec le seuil d'alerte.
4. **Alertes détectées par l'Edge (par 10 s)** : somme des indicateurs `is_alert` transmis par l'Edge.

La variable **Capteur** filtre les séries par tag `sensor_id`. Les couleurs des séries sont fixes : Cloud en vert et Edge en jaune; le seuil de température est affiché en rouge.

Le panneau `processing_ms` présente le temps passé dans le service. Pour le Cloud, il n'inclut pas l'attente dans la file de traitement; ce n'est pas la latence de bout en bout mesurée par `benchmark.py`.

## Réexporter le dashboard

Dans Grafana, ouvrir le dashboard **IoT Edge vs Cloud**, puis choisir **Share → Export → Save to file**. Le montage Docker est en lecture seule : l'interface ne peut pas enregistrer directement dans le fichier versionné. Enregistrer l'export sur l'hôte et remplacer `dashboard/iot-edge-cloud.json`; le provider Grafana lit le dossier monté.
