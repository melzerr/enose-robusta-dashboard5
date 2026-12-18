//! =========================================================
//! ELECTRONIC NOSE - ESP32-S3 BARE-METAL (NO_STD) VERSION
//! Robusta Coffee Headspace Aroma Profiler Firmware
//! Full Rust & Full Wireless Wi-Fi (SSID/Password via env WIFI_SSID / WIFI_PASSWORD)
//! =========================================================

#![no_std]
#![no_main]

pub mod config;
pub mod state;
pub mod timing;
pub mod led;
pub mod uart;
pub mod json;
pub mod sensors;
pub mod acquisition;
pub mod simulation;
pub mod tinyml;
pub mod iot;
pub mod model_iot5;
pub mod vektor_acuan_iot5;

#[path = "../models/mod.rs"]
pub mod models;

use embassy_time::{Duration, Timer};
use esp_backtrace as _;
use esp_println::println;
use esp_hal::{
    clock::CpuClock,
    delay::Delay,
    gpio::{DriveMode, Flex, InputConfig, Level, Output, OutputConfig, Pull},
    i2c::master::{Config, I2c},
    rng::Rng,
    time::Rate,
    timer::timg::TimerGroup,
    uart::Uart,
};
use esp_radio::wifi::{
    AuthenticationMethodConfig, Config as WifiConfig, ControllerConfig,
    Interface, WifiController, sta::StationConfig,
};

use state::{SystemState, get_elapsed_time};
use timing::millis;
use uart::{UartHandler, SerialCommand};
use json::send_json;
use sensors::{read_sensors, OldPin, read_dht_pair};
use led::StatusLed;

// ESP-IDF Application Descriptor untuk bootloader & espflash
esp_bootloader_esp_idf::esp_app_desc!();

// Static cell untuk alokasi memori Stack Embassy Network (6 socket: DHCP, DNS, UDP, OTA, ThingsBoard)
static STACK_RESOURCES: static_cell::StaticCell<embassy_net::StackResources<6>> = static_cell::StaticCell::new();

// Static buffers untuk UDP Wireless Telemetry
static mut UDP_META_RX: [embassy_net::udp::PacketMetadata; 2] = [embassy_net::udp::PacketMetadata::EMPTY; 2];
static mut UDP_META_TX: [embassy_net::udp::PacketMetadata; 2] = [embassy_net::udp::PacketMetadata::EMPTY; 2];
static mut UDP_BUF_RX: [u8; 512] = [0u8; 512];
static mut UDP_BUF_TX: [u8; 1536] = [0u8; 1536];
// Static buffer di BSS untuk 1000 pengukuran waktu inferensi (Bagian 7.5 & T-INF-03)
static mut LATENSI_US_BUF: [u32; 1000] = [0u32; 1000];

/// Menjalankan pengujian offline Kelas 5A langsung di CPU ESP32-S3 (tanpa menyalakan jaringan):
/// 1) T-INF-01 & T-INF-02: 100 vektor uji acuan D2 (B8..B10) termasuk nilai ekstrem & kelas terjarang
/// 2) T-INF-03: 1000 pengulangan waktu inferensi (240 MHz, cache panas) -> median, p95, maksimum
/// 3) T-RPL-01: Mode replay berlabel dengan muatan JSON Kontrak MQTT v1.0
/// 4) T-OTA-01..07: Verifikasi 10-keadaan OTA FSM + SHA-256 + self-test di papan
fn jalankan_verifikasi_iot5_di_papan(mqtt: &mut iot::mqtt::MqttPublisher, adc_ok: bool) {
    println!("@IOT5_BENCH_BEGIN,fw={},cpu_mhz=240,cache=panas,model_sha256={}", json::FW_VERSION, model_iot5::MODEL_SHA256);

    // 1. Uji 100 Vektor Acuan (T-INF-01 & T-INF-02)
    let mut selisih_maks: f32 = 0.0;
    let mut selisih_total: f32 = 0.0;
    let mut beda_label_py: u32 = 0;
    let mut cocok_asli: u32 = 0;
    let mut first_vec_ok = false;

    let mut i = 0usize;
    while i < vektor_acuan_iot5::JUMLAH_VEKTOR_ACUAN {
        let (idx_uji, batch_no, lbl_asli, pred_py, skor_py) = vektor_acuan_iot5::META_VEKTOR_ACUAN[i];
        let t0 = timing::micros();
        let out = tinyml::quantized_iot5::inferensi_int8(
            &vektor_acuan_iot5::VEKTOR_UJI_ACUAN[i],
            &model_iot5::FITUR_RERATA,
            &model_iot5::FITUR_SKALA,
            &model_iot5::BOBOT_Q,
            model_iot5::BOBOT_SKALA,
            &model_iot5::BIAS,
        );
        let lat_us = timing::micros().saturating_sub(t0);
        let selisih = libm::fabsf(out.skor_maks - skor_py);
        if selisih > selisih_maks {
            selisih_maks = selisih;
        }
        selisih_total += selisih;
        if out.label_idx != pred_py as usize {
            beda_label_py += 1;
        }
        if out.label_idx == lbl_asli as usize {
            cocok_asli += 1;
        }
        if i == 0 {
            first_vec_ok = (out.label_idx == pred_py as usize) && (selisih <= vektor_acuan_iot5::AMBANG_SELISIH_ACUAN);
        }
        println!(
            "@ACUAN,{},{},{},{},{:.6},{},{:.6},{:.6},{}",
            idx_uji, batch_no, lbl_asli, pred_py, skor_py, out.label_idx, out.skor_maks, selisih, lat_us
        );

        // 3. Mode replay (T-RPL-01) untuk seluruh 100 vektor acuan berlabel + contoh JSON Kontrak MQTT v1.0
        println!(
            "@REPLAY_CSV,{},B{},{},{},{:.6},{}",
            idx_uji, batch_no, lbl_asli, out.label_idx, out.skor_maks, lat_us
        );
        if i < 5 {
            let mut sumber: heapless::String<32> = heapless::String::new();
            let _ = core::fmt::Write::write_fmt(&mut sumber, format_args!("D2:B{}:idx{}", batch_no, idx_uji));
            let mut pay: heapless::String<1024> = heapless::String::new();
            mqtt.format_inference_v1(timing::millis(), "replay", out.label_idx, &out.skor, lat_us, sumber.as_str(), &mut pay);
            let topic = iot::mqtt::MqttPublisher::topic_for("telemetry/inference");
            println!("@MQTT_V1,{},{}", topic.as_str(), pay.as_str());
        }
        i += 1;
    }
    let selisih_rerata = selisih_total / (vektor_acuan_iot5::JUMLAH_VEKTOR_ACUAN as f32);
    let lulus_ambang = selisih_maks <= vektor_acuan_iot5::AMBANG_SELISIH_ACUAN;
    println!(
        "@ACUAN_RINGKASAN,jumlah={},selisih_maks={:.6},selisih_rerata={:.6},ambang={:.4},beda_label_vs_python={},cocok_label_asli={},lulus={}",
        vektor_acuan_iot5::JUMLAH_VEKTOR_ACUAN,
        selisih_maks,
        selisih_rerata,
        vektor_acuan_iot5::AMBANG_SELISIH_ACUAN,
        beda_label_py,
        cocok_asli,
        lulus_ambang
    );

    // 2. Pengukuran Waktu Inferensi >= 1000 pengulangan (Bagian 7.5 & T-INF-03, cache panas)
    // Pemanasan cache (10 iterasi)
    let mut w = 0usize;
    while w < 10 {
        let _ = tinyml::quantized_iot5::inferensi_int8(
            &vektor_acuan_iot5::VEKTOR_UJI_ACUAN[w % vektor_acuan_iot5::JUMLAH_VEKTOR_ACUAN],
            &model_iot5::FITUR_RERATA,
            &model_iot5::FITUR_SKALA,
            &model_iot5::BOBOT_Q,
            model_iot5::BOBOT_SKALA,
            &model_iot5::BIAS,
        );
        w += 1;
    }
    let lbuf = unsafe { &mut *(&raw mut LATENSI_US_BUF) };
    let mut it = 0usize;
    while it < 1000 {
        let v_idx = it % vektor_acuan_iot5::JUMLAH_VEKTOR_ACUAN;
        let t0 = timing::micros();
        let out = tinyml::quantized_iot5::inferensi_int8(
            &vektor_acuan_iot5::VEKTOR_UJI_ACUAN[v_idx],
            &model_iot5::FITUR_RERATA,
            &model_iot5::FITUR_SKALA,
            &model_iot5::BOBOT_Q,
            model_iot5::BOBOT_SKALA,
            &model_iot5::BIAS,
        );
        let dt = timing::micros().saturating_sub(t0) as u32;
        core::hint::black_box(out.label_idx);
        lbuf[it] = dt;
        println!("@LATENSI,{},{}", it + 1, dt);
        it += 1;
    }
    // Urutkan salinan untuk hitung median, p95, dan maksimum langsung di papan
    lbuf.sort_unstable();
    let lat_med = lbuf[500];
    let lat_p95 = lbuf[950];
    let lat_max = lbuf[999];
    println!(
        "@LATENSI_RINGKASAN,n=1000,cpu_mhz=240,cache=panas,median_us={},p95_us={},maks_us={}",
        lat_med, lat_p95, lat_max
    );

    // 4. Uji FSM OTA 10-Keadaan + SHA-256 + Self-Test 3-Butir (T-OTA-01..07)
    iot::ota::jalankan_verifikasi_fsm_ota_papan(mqtt, adc_ok, first_vec_ok, true);
    println!("@IOT5_BENCH_END");
}

// =========================================================
// ENTRY POINT ASYNCHRONOUS UTAMA (EMBASSY EXECUTOR)
// =========================================================

#[esp_hal::main]
async fn main(spawner: embassy_executor::Spawner) -> ! {
    // 0. Konfigurasi Jam CPU Maksimal (240 MHz) & Inisialisasi Periferal
    let hal_config = esp_hal::Config::default().with_cpu_clock(CpuClock::max());
    let peripherals = esp_hal::init(hal_config);
    let delay = Delay::new();

    // 1. Inisialisasi Allocator Heap Dinamis (72 KB) yang dibutuhkan esp-radio
    esp_alloc::heap_allocator!(size: 72 * 1024);

    // 2. Inisialisasi RTOS Scheduler & Embassy Time Driver
    let timg0 = TimerGroup::new(peripherals.TIMG0);
    esp_rtos::start(timg0.timer0, peripherals.FROM_CPU_INTR0);

    // 3. Konfigurasi Stasiun Wi-Fi (SSID dari WIFI_SSID di .env)
    println!(">>> [NETWORK] Menyiapkan modul nirkabel Wi-Fi ESP32-S3 (Target SSID: {})...", crate::config::WIFI_SSID);
    let station_config = WifiConfig::Station(
        StationConfig::default()
            .with_ssid(crate::config::WIFI_SSID.try_into().unwrap())
            .with_authentication(AuthenticationMethodConfig::Wpa2Personal(
                crate::config::WIFI_PASSWORD.try_into().unwrap(),
            )),
    );

    let wifi_interface = Interface::station();
    let controller = WifiController::new(
        peripherals.WIFI,
        ControllerConfig::default().with_initial_config(station_config),
    ).expect("Failed to initialize WifiController");

    let net_config = embassy_net::Config::dhcpv4(Default::default());
    let rng = Rng::new();
    let seed = (rng.random() as u64) << 32 | rng.random() as u64;

    let resources = STACK_RESOURCES.init(embassy_net::StackResources::<6>::new());
    let (stack, runner) = embassy_net::new(
        wifi_interface,
        net_config,
        resources,
        seed,
    );

    // Inisialisasi UDP Socket untuk Telemetri Nirkabel (Port 5005)
    let (rx_meta, tx_meta, rx_buf, tx_buf) = unsafe {
        (&raw mut UDP_META_RX, &raw mut UDP_META_TX, &raw mut UDP_BUF_RX, &raw mut UDP_BUF_TX)
    };
    let mut udp_sock = unsafe {
        embassy_net::udp::UdpSocket::new(
            stack,
            &mut *rx_meta,
            &mut *rx_buf,
            &mut *tx_meta,
            &mut *tx_buf,
        )
    };
    let _ = udp_sock.bind(5005);

    // 4. Jalankan Background Task Koneksi Wi-Fi, Runner Jaringan, & ThingsBoard OTA Client
    spawner.spawn(iot::wifi::wifi_connection_task(controller).unwrap());
    spawner.spawn(iot::wifi::wifi_net_task(runner).unwrap());
    spawner.spawn(iot::ota::ota_client_task(stack).unwrap());

    // 5. Inisialisasi UART0 pada pin TX=GPIO43, RX=GPIO44 untuk debugging & komunikasi serial
    let mut uart = Uart::new(peripherals.UART0, esp_hal::uart::Config::default())
        .expect("Failed to initialize UART0")
        .with_tx(peripherals.GPIO43)
        .with_rx(peripherals.GPIO44);

    // 6. Inisialisasi I2C (SDA = GPIO8, SCL = GPIO9, 400 kHz)
    let i2c_config = Config::default().with_frequency(Rate::from_khz(400));
    let mut i2c = I2c::new(peripherals.I2C0, i2c_config)
        .expect("Failed to initialize I2C")
        .with_sda(peripherals.GPIO8)
        .with_scl(peripherals.GPIO9);

    // 7. Inisialisasi Driver A (Inlet Pump & Valve)
    let out_config = OutputConfig::default();
    let mut in1_a = Output::new(peripherals.GPIO10, Level::Low, out_config);
    let mut in2_a = Output::new(peripherals.GPIO17, Level::Low, out_config);
    let mut in3_a = Output::new(peripherals.GPIO14, Level::Low, out_config);
    let mut in4_a = Output::new(peripherals.GPIO19, Level::Low, out_config);

    // 8. Inisialisasi Driver B (Outlet Pump & Valve)
    let mut in1_b = Output::new(peripherals.GPIO16, Level::Low, out_config);
    let mut in2_b = Output::new(peripherals.GPIO4, Level::Low, out_config);
    let mut in3_b = Output::new(peripherals.GPIO45, Level::Low, out_config);
    let mut in4_b = Output::new(peripherals.GPIO20, Level::Low, out_config);

    // Pastikan semua pompa berhenti di awal
    driver_stop!(in1_a, in2_a, in3_a, in4_a);
    driver_stop!(in1_b, in2_b, in3_b, in4_b);

    // 9. Inisialisasi DHT22 pins menggunakan Open Drain & Flex Driver (Pin Data DHT1 = GPIO5)
    let mut dht1_flex = Flex::new(peripherals.GPIO5);
    dht1_flex.apply_input_config(&InputConfig::default().with_pull(Pull::Up));
    dht1_flex.apply_output_config(&OutputConfig::default().with_drive_mode(DriveMode::OpenDrain));
    dht1_flex.set_input_enable(true);
    dht1_flex.set_output_enable(true);
    let mut dht1_pin = OldPin(dht1_flex);

    let mut dht2_flex = Flex::new(peripherals.GPIO11);
    dht2_flex.apply_input_config(&InputConfig::default().with_pull(Pull::Up));
    dht2_flex.apply_output_config(&OutputConfig::default().with_drive_mode(DriveMode::OpenDrain));
    dht2_flex.set_input_enable(true);
    dht2_flex.set_output_enable(true);
    let mut dht2_pin = OldPin(dht2_flex);

    // 10. Inisialisasi Status LED Fisik (GPIO48) & Jalankan Splash Konfirmasi Boot
    let mut status_led = {
        let rmt = esp_hal::rmt::Rmt::new(peripherals.RMT, Rate::from_mhz(80)).expect("Failed to init RMT");
        StatusLed::new_rgb(rmt.channel0, peripherals.GPIO48)
    };

    status_led.flash_boot_fanfare(&delay);

    #[cfg(feature = "v101")]
    println!(">>> [FIRMWARE v1.0.1-RGB ACTIVE] System ready on ESP32-S3 (WS2812 RGB LED 1s Color Cycle on GPIO48)");

    #[cfg(feature = "v102")]
    println!(">>> [FIRMWARE v1.0.2-RGB ACTIVE] System ready on ESP32-S3 (WS2812 RGB Pink -> Cyan -> Hijau 1s Cycle on GPIO48)");

    #[cfg(feature = "v103")]
    println!(">>> [FIRMWARE v1.0.3-RGB ACTIVE] System ready on ESP32-S3 (WS2812 RGB Ungu -> Oranye -> Cyan 1s Cycle on GPIO48)");

    #[cfg(feature = "v104")]
    println!(">>> [FIRMWARE v1.0.4-TINYML ACTIVE] System ready on ESP32-S3 (On-Device TinyML Coffee Quality Classifier + RGB LED Cycle on GPIO48)");

    #[cfg(feature = "v105")]
    println!(">>> [FIRMWARE v1.0.5-AURA ACTIVE] System ready on ESP32-S3 (Cyber-Pulse Dynamic RGB Pattern + On-Device TinyML on GPIO48)");

    println!(">>> [WIRELESS READY] ESP32-S3 Full Rust Stack active. Waiting for Hotspot: '{}'...", crate::config::WIFI_SSID);

    // Power-On Self-Test (POST): Nyalakan semua pompa selama 3 detik saat pertama kali boot
    println!(">>> Running Power-On Self-Test (All Pumps ON for 3s)...");
    driver_start!(in1_a, in2_a, in3_a, in4_a);
    driver_start!(in1_b, in2_b, in3_b, in4_b);
    Timer::after(Duration::from_millis(3000)).await;
    driver_stop!(in1_a, in2_a, in3_a, in4_a);
    driver_stop!(in1_b, in2_b, in3_b, in4_b);
    println!(">>> Self-Test Complete. Pumps OFF.");

    let mut state = SystemState::new();
    let mut mqtt_pub = iot::mqtt::MqttPublisher::new();
    let mut cmd_buf = [0u8; 64];
    let mut cmd_len = 0;
    let mut wifi_reported = false;
    let mut tb_push_tick: u32 = 0;
    let mut last_tb_cmd_seq: u32 = 0;

    // Baca sensor sekali untuk cek perangkat keras ADC, lalu jalankan verifikasi IoT5 (T-INF-01..03, T-RPL-01, T-OTA-01..07)
    read_sensors(&mut state, &mut i2c, &delay);
    let adc_ok = state.sensors.mq6.is_finite() && state.sensors.tgs2600.is_finite();
    jalankan_verifikasi_iot5_di_papan(&mut mqtt_pub, adc_ok);

    // Terbitkan pesan state/online Kontrak MQTT v1.0 saat boot
    {
        let mut st_pay: heapless::String<512> = heapless::String::new();
        mqtt_pub.format_state_online_v1(millis(), "live", "online", "boot", "A", &mut st_pay);
        let st_top = iot::mqtt::MqttPublisher::topic_for("state/online");
        println!("@MQTT_V1,{},{}", st_top.as_str(), st_pay.as_str());
    }

    loop {
        let now = millis();

        // Cek status DHCP Wi-Fi secara non-blocking
        if !wifi_reported && stack.is_config_up() {
            if let Some(cfg) = stack.config_v4() {
                println!(">>> [WIFI] ===============================================");
                println!(">>> [WIFI] IP ADDRESS: {}", cfg.address);
                if let Some(gw) = cfg.gateway {
                    println!(">>> [WIFI] GATEWAY: {}", gw);
                }
                println!(">>> [WIFI] FULL WIRELESS ONLINE! ESP32 tersambung ke '{}'", crate::config::WIFI_SSID);
                println!(">>> [WIFI] ===============================================");
                wifi_reported = true;
            }
        }

        // BACA COMMAND DARI UART0 SECARA NON-BLOCKING
        let mut cmd = UartHandler::poll_command(&mut uart, &mut cmd_buf, &mut cmd_len);

        // BACA COMMAND NIRKABEL DARI WIRELESS UDP (Timeout 2ms)
        if cmd.is_none() && stack.is_config_up() {
            let mut udp_rx_buf = [0u8; 64];
            if let Ok(Ok((len, _from))) = embassy_time::with_timeout(Duration::from_millis(2), udp_sock.recv_from(&mut udp_rx_buf)).await {
                if let Ok(cmd_str) = core::str::from_utf8(&udp_rx_buf[..len]) {
                    let trimmed = cmd_str.trim();
                    if trimmed.eq_ignore_ascii_case("START") {
                        cmd = Some(SerialCommand::Start);
                    } else if trimmed.eq_ignore_ascii_case("STOP") {
                        cmd = Some(SerialCommand::Stop);
                    } else if trimmed.eq_ignore_ascii_case("PURGE") {
                        cmd = Some(SerialCommand::Purge);
                    }
                }
            }
        }

        if let Some(c) = cmd {
            match c {
                SerialCommand::Start if !state.running => {
                    println!(">>> START");
                    state.running = true;
                    state.cycle_start_ms = millis();
                    state.elapsed_ticks = 0;

                    driver_stop!(in1_a, in2_a, in3_a, in4_a);
                    driver_stop!(in1_b, in2_b, in3_b, in4_b);
                    state.driver1_active = false;
                    state.driver2_active = false;

                    println!(">>> Fase 1: Semua mati (1-70s)");
                    read_sensors(&mut state, &mut i2c, &delay);
                    state.last_inference = Some(tinyml::inference::CoffeeQualityEngine::infer(&state.sensors));
                    send_json(&state);
                    state.last_sensor_read_ms = millis();
                }
                SerialCommand::Stop if state.running => {
                    println!(">>> STOP");
                    state.running = false;
                    driver_stop!(in1_a, in2_a, in3_a, in4_a);
                    driver_stop!(in1_b, in2_b, in3_b, in4_b);
                    state.driver1_active = false;
                    state.driver2_active = false;
                    send_json(&state);
                }
                SerialCommand::Purge => {
                    println!(">>> PURGE (Outlet Pompa Aktif Membersihkan Chamber)");
                    state.running = false;
                    driver_stop!(in1_a, in2_a, in3_a, in4_a);
                    driver_start!(in1_b, in2_b, in3_b, in4_b);
                    state.driver1_active = false;
                    state.driver2_active = true;
                    send_json(&state);
                }
                SerialCommand::Iot5Bench => {
                    let adc_now_ok = state.sensors.mq6.is_finite() && state.sensors.tgs2600.is_finite();
                    jalankan_verifikasi_iot5_di_papan(&mut mqtt_pub, adc_now_ok);
                }
                _ => {}
            }
        }

        // BACA SENSOR SETIAP 1 DETIK
        if now.saturating_sub(state.last_sensor_read_ms) >= 1000 {
            if state.running {
                state.elapsed_ticks += 1;
            }

            // Baca DHT22 Sensor 1 & 2
            let dht = read_dht_pair(
                &mut dht1_pin,
                &mut dht2_pin,
                &delay,
                state.sensors.dht1_temp,
                state.sensors.dht1_hum,
                state.sensors.dht2_temp,
                state.sensors.dht2_hum,
            );
            state.sensors.dht1_temp = dht.dht1_temp;
            state.sensors.dht1_hum = dht.dht1_hum;
            state.sensors.dht2_temp = dht.dht2_temp;
            state.sensors.dht2_hum = dht.dht2_hum;

            // Baca 8 sensor gas array (ADS1 & ADS2) — Mode LIVE (Bagian 8.3 & T-LIV-01)
            read_sensors(&mut state, &mut i2c, &delay);
            let inf = tinyml::inference::CoffeeQualityEngine::infer(&state.sensors);
            state.last_inference = Some(inf);
            send_json(&state);
            println!(
                "@LIVE_CSV,{},{:.4},{:.4},{:.4},{:.4},{:.4},{:.4},{:.4},{:.4},{:.2},{:.2}",
                now,
                state.sensors.mq6, state.sensors.mq135, state.sensors.mq3, state.sensors.mq7,
                state.sensors.tgs2611, state.sensors.tgs2602, state.sensors.tgs2600, state.sensors.tgs2620,
                state.sensors.dht1_temp, state.sensors.dht1_hum
            );
            // Terbitkan telemetri/inference Kontrak MQTT v1.0 dengan pembatasan laju (M6)
            if mqtt_pub.allow_publish(now, iot::mqtt::MAX_PUBLISH_INTERVAL_MS) {
                // Petakan 8 pembacaan sensor live ke vektor fitur 128-elemen (hanya untuk bukti rantai live, BUKAN klaim akurasi UCI)
                let mut live_vec = [0.0f32; model_iot5::JUMLAH_FITUR];
                let s8 = [
                    state.sensors.mq6, state.sensors.mq135, state.sensors.mq3, state.sensors.mq7,
                    state.sensors.tgs2611, state.sensors.tgs2602, state.sensors.tgs2600, state.sensors.tgs2620,
                ];
                let mut idx_f = 0usize;
                while idx_f < model_iot5::JUMLAH_FITUR {
                    live_vec[idx_f] = s8[idx_f % 8];
                    idx_f += 1;
                }
                let t0_live = timing::micros();
                let out_live = tinyml::quantized_iot5::inferensi_int8(
                    &live_vec,
                    &model_iot5::FITUR_RERATA,
                    &model_iot5::FITUR_SKALA,
                    &model_iot5::BOBOT_Q,
                    model_iot5::BOBOT_SKALA,
                    &model_iot5::BIAS,
                );
                let lat_live_us = timing::micros().saturating_sub(t0_live);
                let mut m_pay: heapless::String<1024> = heapless::String::new();
                mqtt_pub.format_inference_v1(now, "live", out_live.label_idx, &out_live.skor, lat_live_us, "live:ads1115", &mut m_pay);
                let top = iot::mqtt::MqttPublisher::topic_for("telemetry/inference");
                println!("@MQTT_V1,{},{}", top.as_str(), m_pay.as_str());
                if stack.is_config_up() && tb_push_tick % 2 == 1 {
                    if iot::thingsboard::push_iot5_telemetry(stack, m_pay.as_str()).await {
                        println!(">>> [THINGSBOARD IoT5] ✅ Muatan Kontrak v1.0 (9 medan wajib) terkirim ke /telemetry!");
                    }
                }
            }

            // Transmisi Nirkabel Wi-Fi: UDP LAN + Direct ThingsBoard Cloud Internet (Pure IoT)
            if stack.is_config_up() {
                let mut json_buf: heapless::String<1536> = heapless::String::new();
                json::format_json(&state, &mut json_buf);
                let bcast = (embassy_net::IpAddress::v4(255, 255, 255, 255), 5005);
                let _ = udp_sock.send_to(json_buf.as_bytes(), bcast).await;

                tb_push_tick = tb_push_tick.wrapping_add(1);
                if tb_push_tick % 2 == 0 {
                    if iot::thingsboard::push_live_telemetry(stack, json_buf.as_str()).await {
                        println!(">>> [THINGSBOARD] ✅ Telemetri & TinyML terkirim ke thingsboard.cloud!");
                    }
                    if let Some(tb_cmd) = iot::thingsboard::poll_cloud_command(stack, &mut last_tb_cmd_seq).await {
                        match tb_cmd {
                            SerialCommand::Start if !state.running => {
                                state.running = true;
                                state.cycle_start_ms = millis();
                                state.elapsed_ticks = 0;
                                driver_stop!(in1_a, in2_a, in3_a, in4_a);
                                driver_stop!(in1_b, in2_b, in3_b, in4_b);
                                state.driver1_active = false;
                                state.driver2_active = false;
                            }
                            SerialCommand::Stop if state.running => {
                                state.running = false;
                                driver_stop!(in1_a, in2_a, in3_a, in4_a);
                                driver_stop!(in1_b, in2_b, in3_b, in4_b);
                                state.driver1_active = false;
                                state.driver2_active = false;
                            }
                            SerialCommand::Purge => {
                                state.running = false;
                                driver_stop!(in1_a, in2_a, in3_a, in4_a);
                                driver_start!(in1_b, in2_b, in3_b, in4_b);
                                state.driver1_active = false;
                                state.driver2_active = true;
                            }
                            _ => {}
                        }
                    }
                }
            }

            // Log status pompa & hasil inferensi TinyML secara human-readable
            println!(">>> STATUS POMPA - Inlet: {} | Outlet: {} (Elapsed: {}s) | [TinyML] {} ({})",
                if state.driver1_active { "ON" } else { "OFF" },
                if state.driver2_active { "ON" } else { "OFF" },
                get_elapsed_time(&state),
                inf.label,
                inf.latency_us
            );

            state.last_sensor_read_ms = now;
        }

        // LOGIKA STATE PUMP & VALVE CYCLE
        if state.running {
            let elapsed = get_elapsed_time(&state);

            if elapsed >= 1 && elapsed <= config::PHASE_1_END_SEC {
                if state.driver1_active {
                    driver_stop!(in1_a, in2_a, in3_a, in4_a);
                    state.driver1_active = false;
                }
                if state.driver2_active {
                    driver_stop!(in1_b, in2_b, in3_b, in4_b);
                    state.driver2_active = false;
                }
            } else if elapsed > config::PHASE_1_END_SEC && elapsed <= config::PHASE_2_END_SEC {
                if !state.driver1_active {
                    driver_start!(in1_a, in2_a, in3_a, in4_a);
                    state.driver1_active = true;
                    state.driver2_active = false;
                    println!(">>> Fase 2: Inlet ON (71-170s) - 100 detik");
                }
            } else if elapsed > config::PHASE_2_END_SEC && elapsed <= config::PHASE_SENSING_END_SEC {
                if state.driver1_active || state.driver2_active {
                    println!(">>> Fase Sensing: Semua mati (171-230s) - 60 detik");
                }
                driver_stop!(in1_a, in2_a, in3_a, in4_a);
                driver_stop!(in1_b, in2_b, in3_b, in4_b);
                state.driver1_active = false;
                state.driver2_active = false;
            } else if elapsed > config::PHASE_SENSING_END_SEC && elapsed <= config::PHASE_3_END_SEC {
                if state.driver1_active {
                    driver_stop!(in1_a, in2_a, in3_a, in4_a);
                    state.driver1_active = false;
                }
                if !state.driver2_active {
                    println!(">>> Fase 3: Outlet ON (231-360s) - 130 detik");
                }
                driver_start!(in1_b, in2_b, in3_b, in4_b);
                state.driver2_active = true;
            } else if elapsed > config::PHASE_3_END_SEC {
                println!(">>> Cycle complete! Restarting cycle...");
                state.elapsed_ticks = 0;
                driver_stop!(in1_a, in2_a, in3_a, in4_a);
                driver_stop!(in1_b, in2_b, in3_b, in4_b);
                state.driver1_active = false;
                state.driver2_active = false;
                println!(">>> Fase 1: Semua mati (1-70s)");
                send_json(&state);
            }
        }

        // Update pola ritme Status LED
        status_led.update(state.running, get_elapsed_time(&state), now);

        // Cooperative async sleep (memungkinkan network runner dan wifi tasks berjalan bebas)
        Timer::after(Duration::from_millis(10)).await;
    }
}
