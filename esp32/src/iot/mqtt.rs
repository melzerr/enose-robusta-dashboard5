//! Klien & Pemformat Protokol MQTT Kontrak IoT5 v1.0 (`iot5/{tenant}/{device_id}/...`)
//! Memenuhi Bagian 9 (M1-M7, Tabel 9.1, LWT) dan Lampiran A (9 medan wajib, QoS 0/1, pembatasan laju).

use core::fmt::Write;
use crate::config::{DEVICE_ID, MQTT_TENANT};
use crate::json::{FW_VERSION, write_sensor_float};
use crate::model_iot5::{JUMLAH_KELAS, LABEL_KELAS, MODEL_SHA256};

pub const MAX_PUBLISH_INTERVAL_MS: u64 = 1000; // M6: maks 1 pesan inferensi / detik

pub struct MqttPublisher {
    pub connected: bool,
    pub msg_seq: u32,
    pub last_pub_ms: u64,
    pub dropped_rate_limit: u32,
    pub packet_id: u16,
}

impl MqttPublisher {
    pub const fn new() -> Self {
        Self {
            connected: false,
            msg_seq: 0,
            last_pub_ms: 0,
            dropped_rate_limit: 0,
            packet_id: 1,
        }
    }

    pub fn next_msg_id(&mut self, prefix: &str) -> heapless::String<48> {
        self.msg_seq = self.msg_seq.wrapping_add(1);
        let mut s: heapless::String<48> = heapless::String::new();
        let _ = write!(s, "{}-{}-{:07}", DEVICE_ID, prefix, self.msg_seq);
        s
    }

    /// Menegakkan pembatasan laju di sisi perangkat (Aturan M6 & T-MQTT-02)
    pub fn allow_publish(&mut self, now_ms: u64, min_interval_ms: u64) -> bool {
        if self.last_pub_ms > 0 && now_ms.saturating_sub(self.last_pub_ms) < min_interval_ms {
            self.dropped_rate_limit = self.dropped_rate_limit.wrapping_add(1);
            return false;
        }
        self.last_pub_ms = now_ms;
        true
    }

    pub fn topic_for(subtopik: &str) -> heapless::String<96> {
        let mut t: heapless::String<96> = heapless::String::new();
        let _ = write!(t, "iot5/{}/{}/{}", MQTT_TENANT, DEVICE_ID, subtopik);
        t
    }

    /// Menyusun muatan JSON Kontrak v1.0 untuk `telemetry/inference` (Lampiran A.3.1)
    pub fn format_inference_v1(
        &mut self,
        uptime_ms: u64,
        mode: &str,
        label_idx: usize,
        skor: &[f32; JUMLAH_KELAS],
        latensi_us: u64,
        sumber_cuplikan: &str,
        out: &mut heapless::String<1024>,
    ) {
        out.clear();
        let msg_id = self.next_msg_id("inf");
        let label = if label_idx < JUMLAH_KELAS {
            LABEL_KELAS[label_idx]
        } else {
            "unknown"
        };
        let _ = write!(
            out,
            "{{\"schema_version\":\"1.0\",\"device_id\":\"{}\",\"msg_id\":\"{}\",\"ts\":\"1970-01-01T00:00:00Z\",\"ts_sync\":false,\"uptime_ms\":{},\"fw_version\":\"{}\",\"mode\":\"{}\",\"synthetic\":false,\"model_id\":\"P2-D2-int8-v1\",\"model_sha256\":\"{}\",\"tugas\":\"klasifikasi\",\"label\":\"{}\",\"label_idx\":{},\"skor\":[",
            DEVICE_ID, msg_id, uptime_ms, FW_VERSION, mode, MODEL_SHA256, label, label_idx
        );
        for (i, &p) in skor.iter().enumerate() {
            if i > 0 {
                let _ = write!(out, ",");
            }
            write_sensor_float(out, p);
        }
        let _ = write!(
            out,
            "],\"nilai\":null,\"nilai_satuan\":null,\"latensi_inferensi_us\":{},\"sumber_cuplikan\":\"{}\"}}",
            latensi_us, sumber_cuplikan
        );
    }

    /// Menyusun muatan JSON Kontrak v1.0 untuk `state/online` (daring, shutdown, atau will LWT)
    pub fn format_state_online_v1(
        &mut self,
        uptime_ms: u64,
        mode: &str,
        status: &str,
        alasan: &str,
        slot_aktif: &str,
        out: &mut heapless::String<512>,
    ) {
        out.clear();
        let msg_id = self.next_msg_id("state");
        let _ = write!(
            out,
            "{{\"schema_version\":\"1.0\",\"device_id\":\"{}\",\"msg_id\":\"{}\",\"ts\":\"1970-01-01T00:00:00Z\",\"ts_sync\":false,\"uptime_ms\":{},\"fw_version\":\"{}\",\"mode\":\"{}\",\"synthetic\":false,\"status\":\"{}\",\"alasan\":\"{}\",\"slot_aktif\":\"{}\"}}",
            DEVICE_ID, msg_id, uptime_ms, FW_VERSION, mode, status, alasan, slot_aktif
        );
    }

    /// Menyusun muatan JSON Kontrak v1.0 untuk `ota/status` (Lampiran B.3)
    pub fn format_ota_status_v1(
        &mut self,
        uptime_ms: u64,
        campaign_id: &str,
        state: &str,
        state_sebelumnya: &str,
        alasan: Option<&str>,
        chunk_diterima: u32,
        chunk_total: u32,
        fw_sasaran: &str,
        slot_aktif: &str,
        slot_sasaran: &str,
        out: &mut heapless::String<768>,
    ) {
        out.clear();
        let msg_id = self.next_msg_id("ota");
        let _ = write!(
            out,
            "{{\"schema_version\":\"1.0\",\"device_id\":\"{}\",\"msg_id\":\"{}\",\"ts\":\"1970-01-01T00:00:00Z\",\"ts_sync\":false,\"uptime_ms\":{},\"fw_version\":\"{}\",\"mode\":\"live\",\"synthetic\":false,\"campaign_id\":\"{}\",\"state\":\"{}\",\"state_sebelumnya\":\"{}\",\"alasan\":",
            DEVICE_ID, msg_id, uptime_ms, FW_VERSION, campaign_id, state, state_sebelumnya
        );
        match alasan {
            Some(a) => { let _ = write!(out, "\"{}\"", a); }
            None => { let _ = write!(out, "null"); }
        }
        let _ = write!(
            out,
            ",\"chunk_diterima\":{},\"chunk_total\":{},\"fw_version_berjalan\":\"{}\",\"fw_version_sasaran\":\"{}\",\"slot_aktif\":\"{}\",\"slot_sasaran\":\"{}\"}}",
            chunk_diterima, chunk_total, FW_VERSION, fw_sasaran, slot_aktif, slot_sasaran
        );
    }

    /// Membangun bingkai MQTT 3.1.1 CONNECT lengkap dengan Last Will & Testament (LWT retained QoS 1)
    pub fn encode_connect_with_lwt(
        client_id: &str,
        will_topic: &str,
        will_payload: &str,
        out: &mut heapless::Vec<u8, 1024>,
    ) -> bool {
        out.clear();
        let var_len = 10usize;
        let pay_len = 2 + client_id.len() + 2 + will_topic.len() + 2 + will_payload.len();
        let rem_len = var_len + pay_len;
        if rem_len + 4 > out.capacity() {
            return false;
        }
        let _ = out.push(0x10); // CONNECT
        encode_remaining_length(rem_len, out);
        let _ = out.extend_from_slice(&[0x00, 0x04, b'M', b'Q', b'T', b'T', 0x04]); // MQTT 3.1.1
        // Connect flags: CleanSession(0x02) | WillFlag(0x04) | WillQoS1(0x08) | WillRetain(0x20) = 0x2E
        let _ = out.push(0x2E);
        let _ = out.extend_from_slice(&[0x00, 30]); // keepalive 30s
        push_mqtt_str(client_id.as_bytes(), out);
        push_mqtt_str(will_topic.as_bytes(), out);
        push_mqtt_str(will_payload.as_bytes(), out);
        true
    }

    /// Membangun bingkai MQTT 3.1.1 PUBLISH (QoS 0 atau QoS 1, opsional retain)
    pub fn encode_publish(
        &mut self,
        topic: &str,
        payload: &str,
        qos: u8,
        retain: bool,
        out: &mut heapless::Vec<u8, 1536>,
    ) -> bool {
        out.clear();
        let mut header: u8 = 0x30;
        if qos == 1 { header |= 0x02; }
        if retain { header |= 0x01; }
        let pkt_id_len = if qos == 1 { 2 } else { 0 };
        let rem_len = 2 + topic.len() + pkt_id_len + payload.len();
        if rem_len + 5 > out.capacity() {
            return false;
        }
        let _ = out.push(header);
        encode_remaining_length(rem_len, out);
        push_mqtt_str(topic.as_bytes(), out);
        if qos == 1 {
            let pid = self.packet_id;
            self.packet_id = self.packet_id.wrapping_add(1).max(1);
            let _ = out.extend_from_slice(&pid.to_be_bytes());
        }
        let _ = out.extend_from_slice(payload.as_bytes());
        true
    }
}

fn encode_remaining_length<const N: usize>(mut x: usize, out: &mut heapless::Vec<u8, N>) {
    loop {
        let mut byte = (x % 128) as u8;
        x /= 128;
        if x > 0 {
            byte |= 0x80;
        }
        let _ = out.push(byte);
        if x == 0 {
            break;
        }
    }
}

fn push_mqtt_str<const N: usize>(s: &[u8], out: &mut heapless::Vec<u8, N>) {
    let len = s.len() as u16;
    let _ = out.extend_from_slice(&len.to_be_bytes());
    let _ = out.extend_from_slice(s);
}
