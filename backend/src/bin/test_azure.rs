//! Standalone Azure IoT Hub Test Binary
use std::time::{Duration, SystemTime, UNIX_EPOCH};
use rumqttc::{AsyncClient, MqttOptions, Transport, QoS, Event, Packet};
use hmac::{Hmac, Mac, KeyInit};
use sha2::Sha256;
use base64::prelude::*;

fn generate_sas(host_name: &str, device_id: &str, shared_access_key: &str) -> String {
    let now = SystemTime::now().duration_since(UNIX_EPOCH).unwrap().as_secs();
    let expiry = now + 3600;
    let resource_uri = format!("{}/devices/{}", host_name, device_id);
    let encoded_uri = urlencoding::encode(&resource_uri);
    let string_to_sign = format!("{}\n{}", encoded_uri, expiry);

    let key_bytes = BASE64_STANDARD.decode(shared_access_key).unwrap();
    type HmacSha256 = Hmac<Sha256>;
    let mut mac = HmacSha256::new_from_slice(&key_bytes).unwrap();
    mac.update(string_to_sign.as_bytes());
    let sig_bytes = mac.finalize().into_bytes();
    let sig_base64 = BASE64_STANDARD.encode(sig_bytes);
    let encoded_sig = urlencoding::encode(&sig_base64);

    format!("SharedAccessSignature sr={}&sig={}&se={}", encoded_uri, encoded_sig, expiry)
}

#[tokio::main]
async fn main() {
    println!("--- Testing Azure IoT Hub MQTT TLS Connection ---");
    dotenvy::dotenv().ok();

    let cs = std::env::var("AZURE_DEVICE_CONNECTION_STRING").expect("AZURE_DEVICE_CONNECTION_STRING must be set");
    
    let mut host_name = String::new();
    let mut device_id = String::new();
    let mut key = String::new();
    for part in cs.split(';') {
        let mut kv = part.splitn(2, '=');
        if let (Some(k), Some(v)) = (kv.next(), kv.next()) {
            match k.trim() {
                "HostName" => host_name = v.trim().to_string(),
                "DeviceId" => device_id = v.trim().to_string(),
                "SharedAccessKey" => key = v.trim().to_string(),
                _ => {}
            }
        }
    }

    println!("Host: {}", host_name);
    println!("Device: {}", device_id);

    let mut mqttoptions = MqttOptions::new(&device_id, &host_name, 8883);
    let username = format!("{}/{}/?api-version=2021-04-12", host_name, device_id);
    let sas_token = generate_sas(&host_name, &device_id, &key);

    mqttoptions.set_credentials(username, sas_token);
    mqttoptions.set_keep_alive(Duration::from_secs(30));
    mqttoptions.set_transport(Transport::tls_with_default_config());

    let (client, mut eventloop) = AsyncClient::new(mqttoptions, 20);
    let topic = format!("devices/{}/messages/events/", device_id);

    println!("Attempting MQTT TLS Handshake...");

    let mut published = 0;
    let mut acked = 0;

    for _ in 1..=20 {
        match eventloop.poll().await {
            Ok(Event::Incoming(Packet::ConnAck(connack))) => {
                println!("[SUCCESS] ConnAck received! Code: {:?}", connack.code);
                
                let test_payload = format!(r#"{{"sensor":"TGS-2602","pkt":{},"coffee":"Robusta Dampit"}}"#, published + 1);
                println!("Publishing packet #{}...", published + 1);
                client.publish(&topic, QoS::AtLeastOnce, false, test_payload.as_bytes().to_vec()).await.unwrap();
                published += 1;
            },
            Ok(Event::Incoming(Packet::PubAck(puback))) => {
                acked += 1;
                println!("[SUCCESS] PubAck #{} received for packet ID {:?}!", acked, puback.pkid);
                if published < 5 {
                    let test_payload = format!(r#"{{"sensor":"TGS-2602","pkt":{},"coffee":"Robusta Dampit"}}"#, published + 1);
                    println!("Publishing packet #{}...", published + 1);
                    client.publish(&topic, QoS::AtLeastOnce, false, test_payload.as_bytes().to_vec()).await.unwrap();
                    published += 1;
                } else if acked >= 5 {
                    println!(">>> ALL 5 TELEMETRY PACKETS CONFIRMED BY AZURE IOT HUB! <<<");
                    break;
                }
            },
            Ok(event) => {
                println!("[Event] {:?}", event);
            },
            Err(e) => {
                println!("[Error] {:?}", e);
                break;
            }
        }
    }
}
