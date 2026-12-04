import json
import os
import time
from collections import defaultdict
from datetime import datetime, timezone

import paho.mqtt.client as mqtt
from influxdb_client import InfluxDBClient, Point
from influxdb_client.client.write_api import WriteOptions

# Configuration MQTT
MQTT_HOST = os.getenv("MQTT_HOST", "mosquitto")
MQTT_PORT = int(os.getenv("MQTT_PORT", "1883"))
EDGE_BATCH = int(os.getenv("EDGE_BATCH", "5"))
ALERT_THRESHOLD = float(os.getenv("ALERT_THRESHOLD", "32.0"))

TOPIC_IN = "iot/sensors/#"
TOPIC_OUT = "iot/edge/results"

# Configuration InfluxDB
INFLUX_URL = os.getenv("INFLUX_URL", "http://influxdb:8086")
INFLUX_TOKEN = os.getenv("INFLUX_TOKEN", "iot-token-dev")
INFLUX_ORG = os.getenv("INFLUX_ORG", "ensah")
INFLUX_BUCKET = os.getenv("INFLUX_BUCKET", "iot")
INFLUX_BATCH_SIZE = int(os.getenv("INFLUX_BATCH_SIZE", "50"))
INFLUX_FLUSH_MS = int(os.getenv("INFLUX_FLUSH_MS", "1000"))
RETRY_SECONDS = 2


def influx_error_callback(conf, data, exception) -> None:
    print(f"Erreur InfluxDB : {exception}")


# Initialisation InfluxDB
influx_client = InfluxDBClient(url=INFLUX_URL, token=INFLUX_TOKEN, org=INFLUX_ORG)
write_api = influx_client.write_api(
    write_options=WriteOptions(
        batch_size=INFLUX_BATCH_SIZE,
        flush_interval=INFLUX_FLUSH_MS,
    ),
    error_callback=influx_error_callback,
)

# Compteur de messages reçus, PAR capteur (le filtre 1 sur N est appliqué à chaque capteur)
message_counts = defaultdict(int)


def utc_now() -> str:
    """Heure actuelle en UTC, au format ISO 8601."""
    return datetime.now(timezone.utc).isoformat()


def on_connect(client, userdata, flags, reason_code, properties):
    """S'abonne aux mesures dès que la connexion au broker est établie."""
    if reason_code.is_failure:
        print(f"Connexion refusée : {reason_code}")
        return
    print(f"Edge connecté à {MQTT_HOST}:{MQTT_PORT}")
    print(f"Configuration : Filtre 1 sur {EDGE_BATCH} par capteur | Alerte > {ALERT_THRESHOLD}°C")
    client.subscribe(TOPIC_IN, qos=1)


def on_message(client, userdata, msg):
    """Filtre la mesure, publie le résultat sur MQTT puis l'écrit dans InfluxDB."""
    start = time.perf_counter()

    # --- Lecture et filtrage ---
    try:
        data = json.loads(msg.payload)
        sensor_id = data["sensor_id"]
        temperature = float(data["temperature"])
        source_timestamp = data["timestamp"]
    except (ValueError, KeyError, TypeError) as err:
        print(f"Message ignoré ({err!r}) : {msg.payload[:80]!r}")
        return

    message_counts[sensor_id] += 1
    message_count = message_counts[sensor_id]
    is_alert = temperature > ALERT_THRESHOLD

    # On garde 1 mesure sur EDGE_BATCH pour chaque capteur, et toutes les alertes
    if message_count % EDGE_BATCH != 0 and not is_alert:
        return

    # --- Construction du résultat ---
    result = {
        "scenario": "edge",
        "sensor_id": sensor_id,
        "source_timestamp": source_timestamp,
        "processed_timestamp": utc_now(),
        "temperature": temperature,
        "is_alert": is_alert,
        "processing_ms": round((time.perf_counter() - start) * 1000, 2),
    }

    # 1. Publication MQTT d'abord (même ordre que le service Cloud)
    client.publish(TOPIC_OUT, json.dumps(result), qos=1)

    # 2. Une seule écriture dans InfluxDB
    point = (
        Point("iot_results")
        .tag("scenario", "edge")
        .tag("sensor_id", sensor_id)
        .field("temperature", temperature)
        .field("is_alert", 1 if is_alert else 0)
        .field("processing_ms", result["processing_ms"])
        .time(result["processed_timestamp"])
    )
    write_api.write(bucket=INFLUX_BUCKET, org=INFLUX_ORG, record=point)

    if is_alert:
        print(f"🚨 [EDGE] ALERTE ({temperature}°C) -> InfluxDB "
              f"(capteur {sensor_id}, message n°{message_count})")
    else:
        print(f"[EDGE] Capteur {sensor_id}, message n°{message_count} "
              f"-> InfluxDB : {temperature}°C")


def connect_with_retry(client: mqtt.Client) -> None:
    """Réessaie tant que le broker n'est pas joignable."""
    while True:
        try:
            client.connect(MQTT_HOST, MQTT_PORT, keepalive=60)
            return
        except OSError as err:
            print(f"Broker indisponible ({err}), nouvel essai dans {RETRY_SECONDS} s...")
            time.sleep(RETRY_SECONDS)


def main() -> None:
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="edge-processor")
    client.on_connect = on_connect
    client.on_message = on_message

    print("Démarrage de l'Edge...")
    connect_with_retry(client)
    try:
        client.loop_forever()
    except KeyboardInterrupt:
        print("Arrêt demandé.")
    finally:
        try:
            write_api.close()
        finally:
            client.disconnect()


if __name__ == "__main__":
    main()