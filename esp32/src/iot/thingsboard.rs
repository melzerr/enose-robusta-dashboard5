//! Direct ThingsBoard Cloud HTTP Client untuk ESP32-S3 (Pure Wireless IoT)
//!
//! Mengirim telemetri sensor + hasil inferensi TinyML langsung ke ThingsBoard Cloud
//! (`POST /api/v1/{THINGSBOARD_TOKEN}/attributes` dan `/telemetry`) serta mengambil
//! perintah kendali jarak jauh (`cloud_cmd`: START / STOP / PURGE) tanpa kabel COM/USB.

use core::fmt::Write as _;
use embassy_net::dns::DnsQueryType;
use embassy_net::tcp::TcpSocket;
use embassy_net::{IpAddress, Stack};
use embassy_time::Duration;
use esp_println::println;

use crate::config::THINGSBOARD_TOKEN;
use crate::json::FW_VERSION;
use crate::uart::SerialCommand;

const TB_HOST: &str = "thingsboard.cloud";
const TB_PORT: u16 = 80;
/// Fallback IPv4 thingsboard.cloud apabila DNS sedang lambat
const TB_FALLBACK_IP: IpAddress = IpAddress::v4(54, 208, 96, 163);

static mut TB_RX: [u8; 1024] = [0u8; 1024];
static mut TB_TX: [u8; 2560] = [0u8; 2560];

fn find_bytes(hay: &[u8], needle: &[u8]) -> Option<usize> {
    if needle.len() > hay.len() {
        return None;
    }
    'outer: for i in 0..=(hay.len() - needle.len()) {
        for (j, &b) in needle.iter().enumerate() {
            if hay[i + j] != b {
                continue 'outer;
            }
        }
        return Some(i);
    }
    None
}

async fn resolve_tb_ip(stack: Stack<'static>) -> IpAddress {
    match embassy_time::with_timeout(
        Duration::from_secs(3),
        stack.dns_query(TB_HOST, DnsQueryType::A),
    )
    .await
    {
        Ok(Ok(addrs)) if !addrs.is_empty() => addrs[0],
        _ => TB_FALLBACK_IP,
    }
}

/// Kirim `live_telemetry` + `fw_version` + `status` ke ThingsBoard Client Attributes
/// agar langsung terbaca oleh Dashboard & ThingsBoard Cloud.
pub async fn push_live_telemetry(stack: Stack<'static>, telemetry_json: &str) -> bool {
    if THINGSBOARD_TOKEN.is_empty() || !stack.is_config_up() {
        return false;
    }

    let ip = resolve_tb_ip(stack).await;
    let (rx, tx) = unsafe { (&mut *(&raw mut TB_RX), &mut *(&raw mut TB_TX)) };
    let mut sock = TcpSocket::new(stack, rx, tx);
    sock.set_timeout(Some(Duration::from_secs(5)));

    if sock.connect((ip, TB_PORT)).await.is_err() {
        println!(">>> [THINGSBOARD] Gagal koneksi TCP ke {}:{}", TB_HOST, TB_PORT);
        return false;
    }

    let mut body: heapless::String<1792> = heapless::String::new();
    let _ = write!(
        body,
        "{{\"live_telemetry\":{},\"status\":\"online\",\"fw_version\":\"{}\"}}",
        telemetry_json.trim(),
        FW_VERSION
    );

    let mut req: heapless::String<2304> = heapless::String::new();
    let _ = write!(
        req,
        "POST /api/v1/{}/attributes HTTP/1.1\r\nHost: {}\r\nContent-Type: application/json\r\nContent-Length: {}\r\nConnection: close\r\n\r\n{}",
        THINGSBOARD_TOKEN,
        TB_HOST,
        body.len(),
        body
    );

    let ok = if sock.write(req.as_bytes()).await.is_ok() {
        let mut resp = [0u8; 128];
        match sock.read(&mut resp).await {
            Ok(n) if n > 0 => find_bytes(&resp[..n], b"200").is_some(),
            _ => false,
        }
    } else {
        false
    };
    sock.close();
    ok
}

/// Kirim muatan JSON Kontrak IoT5 v1.0 (9 medan wajib, Bagian 9.5) langsung ke ThingsBoard `/telemetry`.
pub async fn push_iot5_telemetry(stack: Stack<'static>, iot5_json: &str) -> bool {
    if THINGSBOARD_TOKEN.is_empty() || !stack.is_config_up() {
        return false;
    }

    let ip = resolve_tb_ip(stack).await;
    let (rx, tx) = unsafe { (&mut *(&raw mut TB_RX), &mut *(&raw mut TB_TX)) };
    let mut sock = TcpSocket::new(stack, rx, tx);
    sock.set_timeout(Some(Duration::from_secs(5)));

    if sock.connect((ip, TB_PORT)).await.is_err() {
        return false;
    }

    let body = iot5_json.trim();
    let mut req: heapless::String<2048> = heapless::String::new();
    let _ = write!(
        req,
        "POST /api/v1/{}/telemetry HTTP/1.1\r\nHost: {}\r\nContent-Type: application/json\r\nContent-Length: {}\r\nConnection: close\r\n\r\n{}",
        THINGSBOARD_TOKEN,
        TB_HOST,
        body.len(),
        body
    );

    let ok = if sock.write(req.as_bytes()).await.is_ok() {
        let mut resp = [0u8; 128];
        match sock.read(&mut resp).await {
            Ok(n) if n > 0 => find_bytes(&resp[..n], b"200").is_some(),
            _ => false,
        }
    } else {
        false
    };
    sock.close();
    ok
}

/// Laporkan status OTA (`fw_state`, `fw_error`) ke ThingsBoard Cloud `/telemetry` (Prinsip O5).
pub async fn push_ota_state(stack: Stack<'static>, fw_state: &str, fw_error: Option<&str>) -> bool {
    if THINGSBOARD_TOKEN.is_empty() || !stack.is_config_up() {
        return false;
    }
    let mut body: heapless::String<256> = heapless::String::new();
    match fw_error {
        Some(err) => {
            let _ = write!(
                body,
                "{{\"fw_state\":\"{}\",\"fw_error\":\"{}\",\"current_fw_version\":\"{}\"}}",
                fw_state, err, FW_VERSION
            );
        }
        None => {
            let _ = write!(
                body,
                "{{\"fw_state\":\"{}\",\"current_fw_version\":\"{}\"}}",
                fw_state, FW_VERSION
            );
        }
    }
    push_iot5_telemetry(stack, body.as_str()).await
}

/// Ambil perintah kendali jarak jauh (`cloud_cmd`, `cmd_seq`) dari ThingsBoard Cloud.
pub async fn poll_cloud_command(
    stack: Stack<'static>,
    last_seq: &mut u32,
) -> Option<SerialCommand> {
    if THINGSBOARD_TOKEN.is_empty() || !stack.is_config_up() {
        return None;
    }

    let ip = resolve_tb_ip(stack).await;
    let (rx, tx) = unsafe { (&mut *(&raw mut TB_RX), &mut *(&raw mut TB_TX)) };
    let mut sock = TcpSocket::new(stack, rx, tx);
    sock.set_timeout(Some(Duration::from_secs(4)));

    if sock.connect((ip, TB_PORT)).await.is_err() {
        return None;
    }

    let mut req: heapless::String<384> = heapless::String::new();
    let _ = write!(
        req,
        "GET /api/v1/{}/attributes?clientKeys=cloud_cmd,cmd_seq HTTP/1.1\r\nHost: {}\r\nConnection: close\r\n\r\n",
        THINGSBOARD_TOKEN, TB_HOST
    );

    if sock.write(req.as_bytes()).await.is_err() {
        sock.close();
        return None;
    }

    let mut resp = [0u8; 768];
    let n = match sock.read(&mut resp).await {
        Ok(n) if n > 0 => n,
        _ => {
            sock.close();
            return None;
        }
    };
    sock.close();

    let slice = &resp[..n];
    if find_bytes(slice, b"200").is_none() {
        return None;
    }

    // Parse cmd_seq integer
    let seq_key = b"\"cmd_seq\":";
    let seq_val = if let Some(pos) = find_bytes(slice, seq_key) {
        let rest = &slice[pos + seq_key.len()..];
        let mut end = 0;
        while end < rest.len() && rest[end].is_ascii_digit() {
            end += 1;
        }
        core::str::from_utf8(&rest[..end])
            .ok()
            .and_then(|s| s.parse::<u32>().ok())
            .unwrap_or(0)
    } else {
        0
    };

    if seq_val == 0 || seq_val == *last_seq {
        return None;
    }
    *last_seq = seq_val;

    // Parse cloud_cmd string
    let cmd_key = b"\"cloud_cmd\":\"";
    let start = find_bytes(slice, cmd_key)? + cmd_key.len();
    let end = find_bytes(&slice[start..], b"\"")?;
    let cmd_str = core::str::from_utf8(&slice[start..start + end]).ok()?;

    println!(">>> [THINGSBOARD CMD] Diterima perintah cloud: {} (seq={})", cmd_str, seq_val);
    if cmd_str.eq_ignore_ascii_case("START") {
        Some(SerialCommand::Start)
    } else if cmd_str.eq_ignore_ascii_case("STOP") {
        Some(SerialCommand::Stop)
    } else if cmd_str.eq_ignore_ascii_case("PURGE") {
        Some(SerialCommand::Purge)
    } else {
        None
    }
}
