#!/usr/bin/env python3
"""
platform/broker/pelanggan_pencatat.py — Pelanggan Pencatat (Subscriber Logger) Milestone M1/M2
Berlangganan iot5/# pada broker uji 5C dan mencetak + mencatat setiap pesan yang masuk.
"""

import argparse
import os
from datetime import datetime, timezone
from pathlib import Path
import paho.mqtt.client as mqtt


def main():
    p = argparse.ArgumentParser(description="Pelanggan Pencatat Broker Uji 5C (Milestone M1/M2)")
    p.add_argument("--broker", default=os.getenv("MQTT_BROKER_HOST", "127.0.0.1"))
    p.add_argument("--port", type=int, default=int(os.getenv("MQTT_BROKER_PORT", "1883")))
    p.add_argument("--topic", default="iot5/#")
    p.add_argument("--log", default="hasil/pelanggan_pencatat.log")
    args = p.parse_args()

    log_path = Path(args.log)
    log_path.parent.mkdir(parents=True, exist_ok=True)

    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="logger-5c-m1")
    if os.getenv("MQTT_USERNAME"):
        client.username_pw_set(os.getenv("MQTT_USERNAME"), os.getenv("MQTT_PASSWORD", ""))

    def on_connect(cl, userdata, flags, rc, props=None):
        print(f"[LOGGER 5C] Terhubung ke {args.broker}:{args.port}, subscribe '{args.topic}' (rc={rc})")
        cl.subscribe(args.topic, qos=1)

    def on_message(cl, userdata, msg):
        ts = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        body = msg.payload.decode("utf-8", errors="replace")
        line = f"[{ts}] qos={msg.qos} retain={int(msg.retain)} topic={msg.topic} bytes={len(msg.payload)} payload={body}"
        print(line)
        with open(log_path, "a", encoding="utf-8") as f:
            f.write(line + "\n")

    client.on_connect = on_connect
    client.on_message = on_message
    client.connect(args.broker, args.port, keepalive=30)
    client.loop_forever()


if __name__ == "__main__":
    main()
