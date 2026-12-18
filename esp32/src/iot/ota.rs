//! ThingsBoard-style Automatic Over-The-Air (OTA) Client
//!
//! Alur kerja:
//! 1. Tunggu WiFi DHCP siap
//! 2. Poll /api/ota/check setiap 15 detik
//! 3. Parse JSON → bandingkan versi
//! 4. Jika ada versi baru → download binary via HTTP GET
//! 5. Erase + tulis ke OTA partition (ota_0 / ota_1)
//! 6. Aktifkan slot baru → software_reset()

use core::fmt::Write as _;
use embassy_net::dns::DnsQueryType;
use embassy_net::tcp::TcpSocket;
use embassy_net::{IpAddress, Stack};
use embassy_time::{Duration, Timer};
use esp_println::println;

use crate::config::THINGSBOARD_TOKEN;
use crate::json::FW_VERSION as CURRENT_VERSION;
use crate::iot::mqtt::MqttPublisher;
use crate::iot::ota_fsm::{OtaFsm, OtaManifest, OtaReason};
use crate::iot::sha256::Sha256;
use crate::iot::thingsboard;

/// Mengubah string versi semver "major.minor.patch" menjadi angka monoton (mis. "1.2.1" -> 10201)
fn parse_semver_code(v: &str) -> u32 {
    let mut parts = v.trim().trim_start_matches(['v', 'V']).split('.');
    let maj: u32 = parts.next().and_then(|s| s.parse().ok()).unwrap_or(0);
    let min: u32 = parts.next().and_then(|s| s.parse().ok()).unwrap_or(0);
    let pat_s = parts.next().unwrap_or("0").split('-').next().unwrap_or("0");
    let pat: u32 = pat_s.parse().ok().unwrap_or(0);
    maj * 10000 + min * 100 + pat
}

const TB_HOST: &str = "thingsboard.cloud";
const TB_PORT: u16 = 80;
const TB_FALLBACK_IP: IpAddress = IpAddress::v4(54, 208, 96, 163);
const SECTOR_SIZE: usize = 4096;

// ── Static buffers di BSS (bukan stack) ───────────────────────────────────────

static mut CHK_RX: [u8; 1536] = [0u8; 1536];
static mut CHK_TX: [u8; 512]  = [0u8; 512];
static mut DL_RX:  [u8; 4096] = [0u8; 4096];
static mut DL_TX:  [u8; 512]  = [0u8; 512];
static mut HDR:    [u8; 2048] = [0u8; 2048];
static mut SECTOR: [u8; 4096] = [0u8; 4096];
static mut CHUNK:  [u8; 2048] = [0u8; 2048];

// ── Utilitas ──────────────────────────────────────────────────────────────────

fn find_bytes(hay: &[u8], needle: &[u8]) -> Option<usize> {
    if needle.len() > hay.len() { return None; }
    'o: for i in 0..=(hay.len() - needle.len()) {
        for (j, &nb) in needle.iter().enumerate() {
            if hay[i + j] != nb { continue 'o; }
        }
        return Some(i);
    }
    None
}

/// Ekstrak nilai string JSON: `"key":"<value>"`
fn json_str<'a>(json: &'a [u8], key: &[u8]) -> Option<&'a [u8]> {
    let mut pat: heapless::Vec<u8, 80> = heapless::Vec::new();
    let _ = pat.push(b'"');
    for &b in key { let _ = pat.push(b); }
    let _ = pat.extend_from_slice(b"\":\"");
    let start = find_bytes(json, pat.as_slice())? + pat.len();
    let end = find_bytes(&json[start..], b"\"")?;
    Some(&json[start..start + end])
}

fn hdr_end(data: &[u8]) -> Option<usize> {
    find_bytes(data, b"\r\n\r\n")
}

fn is_200(data: &[u8]) -> bool {
    find_bytes(&data[..data.len().min(24)], b"200").is_some()
}

fn content_length(hdr: &[u8]) -> Option<usize> {
    let key = b"Content-Length: ";
    let pos = find_bytes(hdr, key)?;
    let rest = &hdr[pos + key.len()..];
    let end = find_bytes(rest, b"\r").unwrap_or(rest.len());
    core::str::from_utf8(&rest[..end]).ok()?.trim().parse().ok()
}

// ── OTA Task ──────────────────────────────────────────────────────────────────

#[embassy_executor::task]
pub async fn ota_client_task(stack: Stack<'static>) {
    println!(">>> [OTA] Auto OTA Client AKTIF — firmware v{}", CURRENT_VERSION);

    // Tunggu WiFi DHCP
    loop {
        Timer::after(Duration::from_secs(5)).await;
        if stack.is_config_up() {
            println!(">>> [OTA] WiFi siap. Memulai deteksi server OTA...");
            break;
        }
    }

    let mut poll: u32 = 0;

    loop {
        Timer::after(Duration::from_secs(12)).await;
        if THINGSBOARD_TOKEN.is_empty() {
            continue;
        }
        if !stack.is_config_up() {
            println!(">>> [OTA BUFFER] ⚠️ Wi-Fi terputus! Menunggu koneksi pulih...");
            while !stack.is_config_up() {
                Timer::after(Duration::from_secs(2)).await;
            }
            println!(">>> [OTA BUFFER] 🔄 Wi-Fi pulih kembali! Melanjutkan polling ThingsBoard OTA...");
        }
        poll += 1;

        // Resolve IP thingsboard.cloud via DNS (fallback 54.208.96.163)
        let server = match embassy_time::with_timeout(
            Duration::from_secs(3),
            stack.dns_query(TB_HOST, DnsQueryType::A),
        )
        .await
        {
            Ok(Ok(addrs)) if !addrs.is_empty() => addrs[0],
            _ => TB_FALLBACK_IP,
        };

        // ── 1. GET ThingsBoard shared attributes (fw_title, fw_version, fw_size, fw_checksum) ──
        let (version_owned, title_owned, checksum_owned) = {
            let (rx, tx) = unsafe { (&mut *(&raw mut CHK_RX), &mut *(&raw mut CHK_TX)) };
            let mut sock = TcpSocket::new(stack, rx, tx);
            sock.set_timeout(Some(Duration::from_secs(10)));
            if sock.connect((server, TB_PORT)).await.is_err() {
                println!(">>> [OTA] #{}: gagal terhubung ke {}:{}", poll, TB_HOST, TB_PORT);
                continue;
            }
            let mut req_str: heapless::String<384> = heapless::String::new();
            let _ = write!(
                req_str,
                "GET /api/v1/{}/attributes?sharedKeys=fw_title,fw_version,fw_size,fw_checksum,fw_checksum_algorithm HTTP/1.1\r\nHost: {}\r\nConnection: close\r\n\r\n",
                THINGSBOARD_TOKEN, TB_HOST
            );
            if sock.write(req_str.as_bytes()).await.is_err() { sock.close(); continue; }

            let buf = unsafe { &mut *(&raw mut CHK_RX) };
            let n = match sock.read(buf).await { Ok(n) if n > 0 => n, _ => { sock.close(); continue; } };
            sock.close();

            if !is_200(&buf[..n]) { continue; }
            let body_start = match hdr_end(&buf[..n]) { Some(p) => p + 4, None => continue };
            let body = &buf[body_start..n];

            let ver_bytes = match json_str(body, b"fw_version") { Some(v) => v, None => continue };
            let title_bytes = match json_str(body, b"fw_title") { Some(t) => t, None => continue };
            let csum_bytes = json_str(body, b"fw_checksum");

            let ver = core::str::from_utf8(ver_bytes).unwrap_or("").trim().trim_start_matches(['v', 'V']);
            let title = core::str::from_utf8(title_bytes).unwrap_or("").trim();
            let csum = csum_bytes.and_then(|b| core::str::from_utf8(b).ok()).unwrap_or("").trim();
            println!(">>> [OTA ThingsBoard] #{}: cloud='{}' v{} | lokal=v{} | checksum_len={}", poll, title, ver, CURRENT_VERSION, csum.len());

            if ver.is_empty() || title.is_empty() || ver == CURRENT_VERSION {
                println!(">>> [OTA ThingsBoard] ✓ Up-to-date (v{}).", CURRENT_VERSION);
                continue;
            }
            // Prinsip O4 & T-OTA-06: tolak penurunan versi (downgrade) secara baku
            let cloud_code = parse_semver_code(ver);
            let local_code = parse_semver_code(CURRENT_VERSION);
            if cloud_code > 0 && local_code > 0 && cloud_code < local_code {
                println!(">>> [OTA ThingsBoard] ⛔ Penurunan versi ditolak (O4/T-OTA-06): cloud v{} < lokal v{}", ver, CURRENT_VERSION);
                let _ = thingsboard::push_ota_state(stack, "FAILED", Some("versi_turun")).await;
                continue;
            }

            println!(">>> [OTA ThingsBoard] ⬇️ UPDATE TERSEDIA! v{} → v{} ({})", CURRENT_VERSION, ver, title);

            let mut v: heapless::String<24> = heapless::String::new();
            let mut t: heapless::String<64> = heapless::String::new();
            let mut c: heapless::String<64> = heapless::String::new();
            let _ = v.push_str(ver);
            let _ = t.push_str(title);
            let _ = c.push_str(csum);
            (v, t, c)
        };

        if version_owned.as_str() == CURRENT_VERSION { continue; }
        let _ = thingsboard::push_ota_state(stack, "DOWNLOADING", None).await;

        // ── 2. Download binary langsung dari ThingsBoard Cloud ───
        if !stack.is_config_up() {
            while !stack.is_config_up() {
                Timer::after(Duration::from_secs(2)).await;
            }
        }

        let (dl_rx, dl_tx) = unsafe { (&mut *(&raw mut DL_RX), &mut *(&raw mut DL_TX)) };
        let mut dl = TcpSocket::new(stack, dl_rx, dl_tx);
        dl.set_timeout(Some(Duration::from_secs(60)));

        if dl.connect((server, TB_PORT)).await.is_err() {
            println!(">>> [OTA ThingsBoard] ⚠️ Gagal koneksi download ke {}:{}, retry siklus berikutnya...", TB_HOST, TB_PORT);
            continue;
        }

        let mut req: heapless::String<384> = heapless::String::new();
        let _ = write!(
            req,
            "GET /api/v1/{}/firmware?title={}&version={} HTTP/1.1\r\nHost: {}\r\nConnection: close\r\n\r\n",
            THINGSBOARD_TOKEN,
            title_owned.as_str(),
            version_owned.as_str(),
            TB_HOST
        );
        if dl.write(req.as_bytes()).await.is_err() { dl.close(); continue; }

        let hdr_buf = unsafe { &mut HDR };
        let hn = match dl.read(hdr_buf).await { Ok(n) if n > 0 => n, _ => { dl.close(); continue; } };

        if !is_200(&hdr_buf[..hn]) { println!(">>> [OTA] Download server tidak OK."); dl.close(); continue; }
        let he = match hdr_end(&hdr_buf[..hn]) { Some(p) => p, None => { dl.close(); continue; } };
        let total = content_length(&hdr_buf[..he]).unwrap_or(600 * 1024);
        println!(">>> [OTA] Download size: {} bytes", total);

        let body0 = &hdr_buf[he + 4..hn];

/// Struktur data esp_ota_select_entry_t (32 byte) sesuai standar ESP-IDF bootloader
#[repr(C, align(4))]
#[derive(Clone, Copy)]
struct EspOtaSelectEntry {
    ota_seq: u32,
    seq_label: [u8; 20],
    ota_state: u32, // 2 = Valid, 0 = New
    crc: u32,       // CRC32 dari ota_seq (IEEE 802.3)
}

/// Hitung CRC32 IEEE 802.3 untuk esp_ota_select_entry
fn esp_ota_crc32(data: &[u8]) -> u32 {
    let mut crc = 0u32;
    for &byte in data {
        crc ^= byte as u32;
        for _ in 0..8 {
            if crc & 1 != 0 {
                crc = (crc >> 1) ^ 0xEDB88320;
            } else {
                crc >>= 1;
            }
        }
    }
    crc ^ 0xFFFFFFFF
}

        // ── 4. Buka OTA partition, erase, tulis (Dual-Layer Engine) ───────
        println!(">>> [OTA] Membuka OTA partition...");

        // Buat FlashStorage dengan multicore_ignore agar tidak diblokir oleh task Wi-Fi/RTOS
        let flash_peri = unsafe { esp_hal::peripherals::FLASH::steal() };
        let mut flash  = unsafe { esp_storage::FlashStorage::new(flash_peri).multicore_ignore() };

        let mut pt_buf = [0u8; esp_bootloader_esp_idf::partitions::PARTITION_TABLE_MAX_LEN];
        let ota_updater_res = esp_bootloader_esp_idf::ota_updater::OtaUpdater::new(&mut flash, &mut pt_buf);

        if let Ok(mut ota) = ota_updater_res {
            println!(">>> [OTA] Menggunakan OtaUpdater standar (partition table valid).");
            let (mut next_part, next_type) = match ota.next_partition() {
                Ok(p) => p,
                Err(e) => {
                    println!(">>> [OTA] Gagal next partition: {:?}", e);
                    dl.close();
                    continue;
                }
            };

            println!(">>> [OTA] Slot target: {:?} ({} bytes)", next_type, next_part.partition_size());

            let part_size = next_part.partition_size() as u32;
            if let Err(e) = next_part.erase(0, part_size) {
                println!(">>> [OTA] GAGAL erase: {:?}", e);
                dl.close();
                continue;
            }
            println!(">>> [OTA] Erase selesai. Mulai streaming...");

            let sec = unsafe { &mut SECTOR };
            let mut sec_fill: usize = 0;
            let mut wr_off: u32 = 0;
            let mut total_written: usize = 0;
            let mut hasher = Sha256::new();

            hasher.update(body0);
            for &byte in body0 {
                sec[sec_fill] = byte;
                sec_fill += 1;
                if sec_fill == SECTOR_SIZE {
                    if let Err(e) = next_part.write(wr_off, sec) {
                        println!(">>> [OTA] Write err sektor {}: {:?}", wr_off / SECTOR_SIZE as u32, e);
                    }
                    wr_off += SECTOR_SIZE as u32;
                    total_written += SECTOR_SIZE;
                    sec_fill = 0;
                }
            }

            let chk = unsafe { &mut CHUNK };
            let mut stream_completed = false;
            loop {
                match dl.read(chk).await {
                    Ok(0) => {
                        println!(">>> [OTA] Stream selesai ({} bytes).", total_written);
                        stream_completed = true;
                        break;
                    }
                    Ok(n) => {
                        hasher.update(&chk[..n]);
                        let mut src = 0;
                        while src < n {
                            let room = SECTOR_SIZE - sec_fill;
                            let copy = (n - src).min(room);
                            sec[sec_fill..sec_fill + copy].copy_from_slice(&chk[src..src + copy]);
                            sec_fill += copy;
                            src += copy;
                            total_written += copy;
                            if sec_fill == SECTOR_SIZE {
                                if let Err(e) = next_part.write(wr_off, sec) {
                                    println!(">>> [OTA] Write err: {:?}", e);
                                }
                                wr_off += SECTOR_SIZE as u32;
                                sec_fill = 0;
                                if wr_off % (64 * 1024) == 0 {
                                    println!(">>> [OTA] {}% ({} bytes)",
                                        (total_written * 100) / total, total_written);
                                }
                            }
                        }
                    }
                    Err(e) => {
                        println!(">>> [OTA BUFFER] ⚠️ Stream terputus / error Wi-Fi: {:?} ({} bytes tersimpan).", e, total_written);
                        break;
                    }
                }
            }
            dl.close();

            if sec_fill > 0 {
                for i in sec_fill..SECTOR_SIZE { sec[i] = 0xFF; }
                if let Err(e) = next_part.write(wr_off, sec) {
                    println!(">>> [OTA] Flush terakhir err: {:?}", e);
                }
                total_written += sec_fill;
            }

            let computed_sha = Sha256::to_hex(&hasher.finalize());
            println!(">>> [OTA] Flash stream selesai. {} bytes ditulis ke {:?} | SHA-256={}", total_written, next_type, computed_sha.as_str());

            if !stream_completed || total_written < 100_000 {
                println!(">>> [OTA BUFFER] ⚠️ Unduhan belum tuntas (bytes={}). Menjaga firmware lama tetap aktif.", total_written);
                let _ = thingsboard::push_ota_state(stack, "FAILED", Some("unduh_tidak_lengkap")).await;
                continue;
            }
            // Prinsip O2 & T-OTA-02: verifikasi SHA-256 sebelum mengaktifkan slot pasif!
            if checksum_owned.len() == 64 && !computed_sha.as_str().eq_ignore_ascii_case(checksum_owned.as_str()) {
                println!(">>> [OTA] ❌ SHA-256 TIDAK COCOK! expected={} got={} (slot aktif utuh)", checksum_owned.as_str(), computed_sha.as_str());
                let _ = thingsboard::push_ota_state(stack, "FAILED", Some("hash_tidak_cocok")).await;
                continue;
            }
            let _ = thingsboard::push_ota_state(stack, "VERIFIED", None).await;

            drop(next_part);

            if let Err(e) = ota.activate_next_partition() {
                println!(">>> [OTA] GAGAL activate partition: {:?}", e);
                let _ = thingsboard::push_ota_state(stack, "FAILED", Some("tulis_flash_gagal")).await;
                continue;
            }
            let _ = ota.set_current_ota_state(esp_bootloader_esp_idf::ota::OtaImageState::New);
            let _ = thingsboard::push_ota_state(stack, "UPDATING", None).await;

            println!(">>> [OTA] ✅ Boot partition diset ke slot baru ({:?})!", next_type);
            println!(">>> [OTA] 🔄 Restart dalam 1 detik... firmware v{} aktif!", version_owned.as_str());
            Timer::after(Duration::from_millis(1000)).await;
            esp_hal::system::software_reset();
        } else {
            // Direct Raw Partition Flasher (Fallback saat OtaUpdater StorageError/Invalid)
            println!(">>> [OTA] OtaUpdater error: {:?}. Mengaktifkan Direct Low-Level Flash Engine...", ota_updater_res.err());

            // Deteksi slot otadata saat ini dari flash SPI
            let mut raw_slot0 = [0u32; 8];
            let mut raw_slot1 = [0u32; 8];
            let _ = unsafe { esp_storage::ll::spiflash_read(0xd000, raw_slot0.as_mut_ptr(), 32) };
            let _ = unsafe { esp_storage::ll::spiflash_read(0xe000, raw_slot1.as_mut_ptr(), 32) };

            let parse_entry = |raw: &[u32; 8]| -> Option<u32> {
                let seq = raw[0];
                let crc = raw[7];
                if seq == u32::MAX { return None; }
                if crc == esp_ota_crc32(&seq.to_le_bytes()) {
                    Some(seq)
                } else {
                    None
                }
            };

            let seq0 = parse_entry(&raw_slot0);
            let seq1 = parse_entry(&raw_slot1);

            let (target_slot_name, target_addr, otadata_addr, new_seq) = match (seq0, seq1) {
                (Some(s0), Some(s1)) => {
                    if s0 >= s1 {
                        if (s0 - 1) % 2 == 0 {
                            ("ota_1", 0x210000u32, 0xe000u32, s0 + 1)
                        } else {
                            ("ota_0", 0x110000u32, 0xd000u32, s0 + 1)
                        }
                    } else {
                        if (s1 - 1) % 2 == 0 {
                            ("ota_1", 0x210000u32, 0xe000u32, s1 + 1)
                        } else {
                            ("ota_0", 0x110000u32, 0xd000u32, s1 + 1)
                        }
                    }
                }
                (Some(s0), None) => {
                    if (s0 - 1) % 2 == 0 {
                        ("ota_1", 0x210000u32, 0xe000u32, s0 + 1)
                    } else {
                        ("ota_0", 0x110000u32, 0xd000u32, s0 + 1)
                    }
                }
                (None, Some(s1)) => {
                    if (s1 - 1) % 2 == 0 {
                        ("ota_1", 0x210000u32, 0xe000u32, s1 + 1)
                    } else {
                        ("ota_0", 0x110000u32, 0xd000u32, s1 + 1)
                    }
                }
                (None, None) => {
                    ("ota_0", 0x110000u32, 0xd000u32, 1u32)
                }
            };

            println!(">>> [OTA] Direct target: {} (0x{:X}), otadata 0x{:X}, seq {}", target_slot_name, target_addr, otadata_addr, new_seq);

            let _ = unsafe { esp_storage::ll::spiflash_unlock() };

            let sectors_needed = ((total as u32 + SECTOR_SIZE as u32 - 1) / SECTOR_SIZE as u32).max(1);
            println!(">>> [OTA] Direct erase {} sektor ({} KB)...", sectors_needed, sectors_needed * 4);
            for s in 0..sectors_needed {
                let sec_addr = target_addr + (s * SECTOR_SIZE as u32);
                let _ = unsafe { esp_storage::ll::spiflash_erase_sector(sec_addr / SECTOR_SIZE as u32) };
            }
            println!(">>> [OTA] Erase selesai. Mulai streaming direct...");

            let sec = unsafe { &mut SECTOR };
            let mut sec_fill: usize = 0;
            let mut wr_off: u32 = 0;
            let mut total_written: usize = 0;
            let mut hasher = Sha256::new();

            hasher.update(body0);
            for &byte in body0 {
                sec[sec_fill] = byte;
                sec_fill += 1;
                if sec_fill == SECTOR_SIZE {
                    let _ = unsafe {
                        esp_storage::ll::spiflash_write(
                            target_addr + wr_off,
                            sec.as_ptr() as *const u32,
                            SECTOR_SIZE as u32,
                        )
                    };
                    wr_off += SECTOR_SIZE as u32;
                    total_written += SECTOR_SIZE;
                    sec_fill = 0;
                }
            }

            let chk = unsafe { &mut CHUNK };
            let mut stream_completed = false;
            loop {
                match dl.read(chk).await {
                    Ok(0) => {
                        println!(">>> [OTA] Direct stream selesai ({} bytes).", total_written);
                        stream_completed = true;
                        break;
                    }
                    Ok(n) => {
                        hasher.update(&chk[..n]);
                        let mut src = 0;
                        while src < n {
                            let room = SECTOR_SIZE - sec_fill;
                            let copy = (n - src).min(room);
                            sec[sec_fill..sec_fill + copy].copy_from_slice(&chk[src..src + copy]);
                            sec_fill += copy;
                            src += copy;
                            total_written += copy;
                            if sec_fill == SECTOR_SIZE {
                                let _ = unsafe {
                                    esp_storage::ll::spiflash_write(
                                        target_addr + wr_off,
                                        sec.as_ptr() as *const u32,
                                        SECTOR_SIZE as u32,
                                    )
                                };
                                wr_off += SECTOR_SIZE as u32;
                                sec_fill = 0;
                                if wr_off % (64 * 1024) == 0 {
                                    println!(">>> [OTA] Direct {}% ({} bytes)",
                                        (total_written * 100) / total, total_written);
                                }
                            }
                        }
                    }
                    Err(e) => {
                        println!(">>> [OTA BUFFER] ⚠️ Direct stream error: {:?} ({} bytes tersimpan).", e, total_written);
                        break;
                    }
                }
            }
            dl.close();

            if sec_fill > 0 {
                for i in sec_fill..SECTOR_SIZE { sec[i] = 0xFF; }
                let _ = unsafe {
                    esp_storage::ll::spiflash_write(
                        target_addr + wr_off,
                        sec.as_ptr() as *const u32,
                        SECTOR_SIZE as u32,
                    )
                };
                total_written += sec_fill;
            }

            let computed_sha = Sha256::to_hex(&hasher.finalize());
            println!(">>> [OTA] Direct flash selesai: {} bytes ke {} | SHA-256={}", total_written, target_slot_name, computed_sha.as_str());

            let mut ota_fsm = OtaFsm::new(crate::config::FW_VERSION_CODE, 0x100000);
            if !stream_completed || total_written < 100_000 {
                let _ = ota_fsm.on_download_timeout();
                println!(">>> [OTA FSM] state={} alasan={:?} (unduhan tidak lengkap, slot aktif utuh)", ota_fsm.state.as_str(), ota_fsm.last_reason.as_opt_str());
                let _ = thingsboard::push_ota_state(stack, "FAILED", Some("unduh_tidak_lengkap")).await;
                continue;
            }
            let sha_ok = checksum_owned.len() != 64 || computed_sha.as_str().eq_ignore_ascii_case(checksum_owned.as_str());
            let _ = ota_fsm.on_verify_result(sha_ok);
            if !sha_ok {
                println!(">>> [OTA FSM] state={} alasan=hash_tidak_cocok (expected={}, got={})", ota_fsm.state.as_str(), checksum_owned.as_str(), computed_sha.as_str());
                let _ = thingsboard::push_ota_state(stack, "FAILED", Some("hash_tidak_cocok")).await;
                continue;
            }
            let _ = thingsboard::push_ota_state(stack, "VERIFIED", None).await;
            let _ = ota_fsm.on_rebooting();
            let _ = thingsboard::push_ota_state(stack, "UPDATING", None).await;
            println!(">>> [OTA FSM] state={} (SHA-256 terverifikasi sebelum boot)", ota_fsm.state.as_str());

            // Update otadata
            let _ = unsafe { esp_storage::ll::spiflash_erase_sector(otadata_addr / SECTOR_SIZE as u32) };

            let mut entry = EspOtaSelectEntry {
                ota_seq: new_seq,
                seq_label: [0u8; 20],
                ota_state: 2, // Valid
                crc: esp_ota_crc32(&new_seq.to_le_bytes()),
            };
            let label_bytes = target_slot_name.as_bytes();
            for (i, &b) in label_bytes.iter().enumerate().take(20) {
                entry.seq_label[i] = b;
            }

            let _ = unsafe {
                esp_storage::ll::spiflash_write(
                    otadata_addr,
                    &entry as *const _ as *const u32,
                    32,
                )
            };

            println!(">>> [OTA] ✅ Otadata 0x{:X} diset ke {} (seq {})!", otadata_addr, target_slot_name, new_seq);
            println!(">>> [OTA] 🔄 Restart dalam 1 detik... firmware v{} aktif!", version_owned.as_str());
            Timer::after(Duration::from_millis(1000)).await;
            esp_hal::system::software_reset();
        }
    }
}

/// Menjalankan verifikasi mesin keadaan 10-keadaan & SHA-256 nyata di papan ESP32-S3 (T-OTA-01..07)
pub fn jalankan_verifikasi_fsm_ota_papan(
    mqtt: &mut MqttPublisher,
    adc_ok: bool,
    infer_ok: bool,
    net_ok: bool,
) {
    let mut json_buf: heapless::String<768> = heapless::String::new();
    let emit = |kode: &str, camp: &str, fsm: &OtaFsm, c_rx: u32, c_tot: u32, fw_target: &str, mqtt: &mut MqttPublisher, buf: &mut heapless::String<768>| {
        mqtt.format_ota_status_v1(
            crate::timing::millis(),
            camp,
            fsm.state.as_str(),
            fsm.prev_state.as_str(),
            fsm.last_reason.as_opt_str(),
            c_rx,
            c_tot,
            fw_target,
            "A",
            "B",
            buf,
        );
        println!("@OTA_LOG,{},{}", kode, buf.as_str());
    };

    // Hitung SHA-256 nyata di CPU ESP32-S3 atas 2 potongan uji (2 x 64 byte)
    let chunk0 = [0xA5u8; 64];
    let chunk1 = [0x5Au8; 64];
    let mut h_ref = Sha256::new();
    h_ref.update(&chunk0);
    h_ref.update(&chunk1);
    let expected_hash = h_ref.finalize();

    let manifest_ok = OtaManifest {
        fw_version_code: 122,
        min_fw_version_code: 100,
        allow_downgrade: false,
        fw_size_byte: 128,
        chunk_size_byte: 64,
        chunk_count: 2,
        timeout_unduh_s: 120,
        timeout_self_test_s: 45,
    };

    // T-OTA-01: Pembaruan normal berhasil (IDLE -> OFFERED -> DOWNLOADING -> VERIFYING -> READY_TO_BOOT -> REBOOTING -> SELF_TEST -> CONFIRMED)
    let mut f1 = OtaFsm::new(121, 0x100000);
    emit("T-OTA-01", "ota-t01", &f1, 0, 2, "1.2.2", mqtt, &mut json_buf);
    let _ = f1.on_offer(manifest_ok);
    emit("T-OTA-01", "ota-t01", &f1, 2, 2, "1.2.2", mqtt, &mut json_buf);
    let _ = f1.on_verify_result(true);
    emit("T-OTA-01", "ota-t01", &f1, 2, 2, "1.2.2", mqtt, &mut json_buf);
    let _ = f1.on_rebooting();
    emit("T-OTA-01", "ota-t01", &f1, 2, 2, "1.2.2", mqtt, &mut json_buf);
    let _ = f1.on_self_test(adc_ok, infer_ok, true);
    emit("T-OTA-01", "ota-t01", &f1, 2, 2, "1.2.2", mqtt, &mut json_buf);

    // T-OTA-02: Manifes dengan hash SHA-256 salah -> FAILED (hash_tidak_cocok), slot aktif utuh
    let mut f2 = OtaFsm::new(121, 0x100000);
    let _ = f2.on_offer(manifest_ok);
    let mut h_bad = Sha256::new();
    h_bad.update(&chunk0);
    h_bad.update(&[0xFFu8; 64]);
    let hash_cocok = h_bad.finalize() == expected_hash;
    let _ = f2.on_verify_result(hash_cocok);
    emit("T-OTA-02", "ota-t02", &f2, 2, 2, "1.2.2", mqtt, &mut json_buf);

    // T-OTA-03: Unduhan terputus -> FAILED (unduh_tidak_lengkap) -> kembali IDLE
    let mut f3 = OtaFsm::new(121, 0x100000);
    let _ = f3.on_offer(manifest_ok);
    let _ = f3.on_download_timeout();
    emit("T-OTA-03", "ota-t03", &f3, 1, 2, "1.2.2", mqtt, &mut json_buf);
    let _ = f3.on_return_idle(OtaReason::KampanyeDibatalkan);
    emit("T-OTA-03", "ota-t03", &f3, 1, 2, "1.2.2", mqtt, &mut json_buf);

    // T-OTA-04: Firmware baru gagal uji mandiri -> SELF_TEST -> ROLLED_BACK (self_test_gagal)
    let mut f4 = OtaFsm::new(121, 0x100000);
    let _ = f4.on_offer(manifest_ok);
    let _ = f4.on_verify_result(true);
    let _ = f4.on_rebooting();
    let _ = f4.on_self_test(adc_ok, false, net_ok);
    emit("T-OTA-04", "ota-t04", &f4, 2, 2, "1.2.2-failtest", mqtt, &mut json_buf);

    // T-OTA-05: Gagal boot / watchdog memicu pemulihan -> ROLLED_BACK (boot_gagal_watchdog)
    let mut f5 = OtaFsm::new(121, 0x100000);
    let _ = f5.on_offer(manifest_ok);
    let _ = f5.on_verify_result(true);
    let _ = f5.on_rebooting();
    let _ = f5.on_watchdog_rollback();
    emit("T-OTA-05", "ota-t05", &f5, 2, 2, "1.2.2-failtest", mqtt, &mut json_buf);

    // T-OTA-06: Penurunan versi ditolak di OFFERED -> FAILED (versi_turun)
    let mut f6 = OtaFsm::new(121, 0x100000);
    let mut m_down = manifest_ok;
    m_down.fw_version_code = 110;
    let _ = f6.on_offer(m_down);
    emit("T-OTA-06", "ota-t06", &f6, 0, 2, "1.1.0", mqtt, &mut json_buf);

    // T-OTA-07: Potongan ganda & tidak berurutan ditulis ke offset idempoten (seq * chunk_size) -> SHA-256 cocok!
    let mut f7 = OtaFsm::new(121, 0x100000);
    let _ = f7.on_offer(manifest_ok);
    let mut slot_buf = [0u8; 128];
    // Tulis seq=1, lalu seq=0, lalu duplikat seq=1 (tidak berurutan + duplikat)
    if let Some(off1) = f7.chunk_flash_offset(1) {
        slot_buf[off1 as usize..(off1 as usize + 64)].copy_from_slice(&chunk1);
    }
    if let Some(off0) = f7.chunk_flash_offset(0) {
        slot_buf[off0 as usize..(off0 as usize + 64)].copy_from_slice(&chunk0);
    }
    if let Some(off1_dup) = f7.chunk_flash_offset(1) {
        slot_buf[off1_dup as usize..(off1_dup as usize + 64)].copy_from_slice(&chunk1);
    }
    let mut h_idem = Sha256::new();
    h_idem.update(&slot_buf);
    let idem_ok = h_idem.finalize() == expected_hash;
    let _ = f7.on_verify_result(idem_ok);
    emit("T-OTA-07", "ota-t07", &f7, 2, 2, "1.2.2", mqtt, &mut json_buf);
}
