//! Mesin Keadaan Klien OTA 10-Keadaan Sesuai Kontrak Lampiran B (Gambar 10.1 & Tabel B.2)
//! Mendukung:
//! - Penolakan penurunan versi (`versi_turun`, T-OTA-06)
//! - Pemeriksaan ruang slot pasif (`ukuran_melebihi_slot`)
//! - Penulisan potongan idempoten berdasarkan `offset = seq * chunk_size_byte` (T-OTA-07)
//! - Verifikasi SHA-256 sebelum boot (`hash_tidak_cocok`, T-OTA-02)
//! - Uji mandiri 3-butir pasca-boot & pemulihan slot lama (`ROLLED_BACK`, T-OTA-04 & T-OTA-05)

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum OtaState {
    Idle,
    Offered,
    Downloading,
    Verifying,
    ReadyToBoot,
    Rebooting,
    SelfTest,
    Confirmed,
    Failed,
    RolledBack,
}

impl OtaState {
    pub const fn as_str(&self) -> &'static str {
        match self {
            OtaState::Idle => "IDLE",
            OtaState::Offered => "OFFERED",
            OtaState::Downloading => "DOWNLOADING",
            OtaState::Verifying => "VERIFYING",
            OtaState::ReadyToBoot => "READY_TO_BOOT",
            OtaState::Rebooting => "REBOOTING",
            OtaState::SelfTest => "SELF_TEST",
            OtaState::Confirmed => "CONFIRMED",
            OtaState::Failed => "FAILED",
            OtaState::RolledBack => "ROLLED_BACK",
        }
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum OtaReason {
    None,
    KampanyeSelesai,
    KampanyeDibatalkan,
    RollbackSelesai,
    ManifesTidakSah,
    VersiTurun,
    UkuranMelebihiSlot,
    UnduhTidakLengkap,
    HashTidakCocok,
    TulisFlashGagal,
    SelfTestGagal,
    SelfTestTimeout,
    BootGagalWatchdog,
}

impl OtaReason {
    pub const fn as_opt_str(&self) -> Option<&'static str> {
        match self {
            OtaReason::None => None,
            OtaReason::KampanyeSelesai => Some("kampanye_selesai"),
            OtaReason::KampanyeDibatalkan => Some("kampanye_dibatalkan"),
            OtaReason::RollbackSelesai => Some("rollback_selesai"),
            OtaReason::ManifesTidakSah => Some("manifes_tidak_sah"),
            OtaReason::VersiTurun => Some("versi_turun"),
            OtaReason::UkuranMelebihiSlot => Some("ukuran_melebihi_slot"),
            OtaReason::UnduhTidakLengkap => Some("unduh_tidak_lengkap"),
            OtaReason::HashTidakCocok => Some("hash_tidak_cocok"),
            OtaReason::TulisFlashGagal => Some("tulis_flash_gagal"),
            OtaReason::SelfTestGagal => Some("self_test_gagal"),
            OtaReason::SelfTestTimeout => Some("self_test_timeout"),
            OtaReason::BootGagalWatchdog => Some("boot_gagal_watchdog"),
        }
    }
}

#[derive(Debug, Clone, Copy)]
pub struct OtaManifest {
    pub fw_version_code: u32,
    pub min_fw_version_code: u32,
    pub allow_downgrade: bool,
    pub fw_size_byte: u32,
    pub chunk_size_byte: u32,
    pub chunk_count: u32,
    pub timeout_unduh_s: u32,
    pub timeout_self_test_s: u32,
}

pub struct OtaFsm {
    pub state: OtaState,
    pub prev_state: OtaState,
    pub last_reason: OtaReason,
    pub current_fw_code: u32,
    pub slot_max_bytes: u32,
    pub active_manifest: Option<OtaManifest>,
    pub received_chunks: u32,
}

impl OtaFsm {
    pub const fn new(current_fw_code: u32, slot_max_bytes: u32) -> Self {
        Self {
            state: OtaState::Idle,
            prev_state: OtaState::Idle,
            last_reason: OtaReason::None,
            current_fw_code,
            slot_max_bytes,
            active_manifest: None,
            received_chunks: 0,
        }
    }

    fn transition(&mut self, next: OtaState, reason: OtaReason) {
        self.prev_state = self.state;
        self.state = next;
        self.last_reason = reason;
    }

    /// Menerima manifes di topik `ota/offer` (Tabel B.1)
    pub fn on_offer(&mut self, m: OtaManifest) -> OtaState {
        self.transition(OtaState::Offered, OtaReason::None);

        if m.chunk_size_byte == 0 || m.chunk_count == 0 || m.fw_size_byte == 0 {
            self.transition(OtaState::Failed, OtaReason::ManifesTidakSah);
            return self.state;
        }
        if !m.allow_downgrade && m.fw_version_code <= self.current_fw_code {
            self.transition(OtaState::Failed, OtaReason::VersiTurun);
            return self.state;
        }
        if self.current_fw_code < m.min_fw_version_code {
            self.transition(OtaState::Failed, OtaReason::ManifesTidakSah);
            return self.state;
        }
        if m.fw_size_byte > self.slot_max_bytes {
            self.transition(OtaState::Failed, OtaReason::UkuranMelebihiSlot);
            return self.state;
        }

        self.active_manifest = Some(m);
        self.received_chunks = 0;
        self.transition(OtaState::Downloading, OtaReason::None);
        self.state
    }

    /// Menghitung offset flash idempoten untuk `seq` (Lampiran B.2: mencegah kerusakan akibat duplikat QoS 1)
    pub fn chunk_flash_offset(&self, seq: u32) -> Option<u32> {
        let m = self.active_manifest?;
        if seq >= m.chunk_count {
            return None;
        }
        seq.checked_mul(m.chunk_size_byte)
    }

    /// Verifikasi hash akhir sebelum menandai partisi pasif dapat di-boot (O2)
    pub fn on_verify_result(&mut self, sha256_matches: bool) -> OtaState {
        self.transition(OtaState::Verifying, OtaReason::None);
        if sha256_matches {
            self.transition(OtaState::ReadyToBoot, OtaReason::None);
        } else {
            self.transition(OtaState::Failed, OtaReason::HashTidakCocok);
        }
        self.state
    }

    /// Uji mandiri 3-butir setelah boot pertama dari slot baru (Lampiran B.4)
    pub fn on_self_test(&mut self, adc_ok: bool, infer_ok: bool, mqtt_ok: bool) -> OtaState {
        self.transition(OtaState::SelfTest, OtaReason::None);
        if adc_ok && infer_ok && mqtt_ok {
            self.transition(OtaState::Confirmed, OtaReason::None);
        } else {
            self.transition(OtaState::RolledBack, OtaReason::SelfTestGagal);
        }
        self.state
    }

    pub fn on_download_timeout(&mut self) -> OtaState {
        self.transition(OtaState::Failed, OtaReason::UnduhTidakLengkap);
        self.state
    }

    pub fn on_rebooting(&mut self) -> OtaState {
        self.transition(OtaState::Rebooting, OtaReason::None);
        self.state
    }

    pub fn on_watchdog_rollback(&mut self) -> OtaState {
        self.transition(OtaState::RolledBack, OtaReason::BootGagalWatchdog);
        self.state
    }

    pub fn on_return_idle(&mut self, reason: OtaReason) -> OtaState {
        self.transition(OtaState::Idle, reason);
        self.state
    }
}
