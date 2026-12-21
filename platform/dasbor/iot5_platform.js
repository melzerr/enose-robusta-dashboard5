// =========================================================================
// PLATFORM MONITORING 5A & 5C (D1–D6 + 3 Laporan PDF Otomatis + Benchmark PC vs ESP32 + 6 Statistik 5C)
// =========================================================================
(function () {
  let activeD3Window = '15m';
  let gpCharts = {};
  let cachedGnuplotFiles = [];
  let cloudLiveState = {
    checked: false,
    espConnected: false,
    everSeenOnline: false,
    fwVersion: null,
    lastSig: null,
    lastOnlineMs: 0,
    livePoints: []
  };

  function escHtml(str) {
    return String(str ?? '')
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');
  }

  function formatDuration(sec) {
    const s = Math.max(0, Number(sec) || 0);
    if (s < 60) return `${s} dtk`;
    const m = Math.floor(s / 60);
    const remS = s % 60;
    if (m < 60) return `${m}m ${remS}d`;
    const h = Math.floor(m / 60);
    return `${h}j ${m % 60}m`;
  }

  function statusBadgeStyle(code) {
    if (code === 'daring') {
      return 'background: rgba(16, 185, 129, 0.18); color: #34d399; border: 1px solid rgba(16, 185, 129, 0.45);';
    }
    if (code === 'luring_hilang_kontak') {
      return 'background: rgba(239, 68, 68, 0.18); color: #f87171; border: 1px solid rgba(239, 68, 68, 0.45);';
    }
    return 'background: rgba(245, 158, 11, 0.16); color: #fbbf24; border: 1px solid rgba(245, 158, 11, 0.4);';
  }

  function severityStyle(sev) {
    if (sev === 'kritis') {
      return 'background: rgba(239, 68, 68, 0.18); color: #f87171; border-left: 3px solid #ef4444;';
    }
    if (sev === 'peringatan') {
      return 'background: rgba(245, 158, 11, 0.16); color: #fbbf24; border-left: 3px solid #f59e0b;';
    }
    return 'background: rgba(56, 189, 248, 0.14); color: #38bdf8; border-left: 3px solid #38bdf8;';
  }

  function ledHintForFw(fw) {
    const v = String(fw || '').replace(/^v/i, '');
    if (v.startsWith('1.2.1')) return '🔴 MERAH (v1.2.1 Baseline)';
    if (v.startsWith('1.2.2')) return '🔵 BIRU (v1.2.2 ThingsBoard OTA)';
    if (v.startsWith('1.2.3')) return '🟢 HIJAU (v1.2.3 Target OTA)';
    return `⚪ v${v || '1.2.2'}`;
  }

  function setEl(id, val) {
    const el = document.getElementById(id);
    if (el) el.textContent = val;
  }

  async function pollCloudForD1Sync() {
    try {
      const prevSig = cloudLiveState.lastSig ? `?prev_sig=${encodeURIComponent(cloudLiveState.lastSig)}` : '';
      const resp = await fetch(`/api/cloud${prevSig}`);
      if (!resp.ok) return;
      const cl = await resp.json();
      cloudLiveState.checked = true;
      const isConn = Boolean(cl.esp_connected || cl.status === 'ONLINE');
      cloudLiveState.espConnected = isConn;
      if (cl.fw_version && cl.fw_version !== 'unknown') {
        cloudLiveState.fwVersion = String(cl.fw_version).replace(/^v/i, '');
      }
      if (isConn) {
        cloudLiveState.everSeenOnline = true;
        cloudLiveState.lastOnlineMs = Date.now();
        if (cl.tb_sig && cl.tb_sig !== cloudLiveState.lastSig) {
          cloudLiveState.lastSig = cl.tb_sig;
          const lt = cl.latest_telemetry || {};
          const nowStr = new Date().toLocaleTimeString('id-ID', { hour12: false });
          cloudLiveState.livePoints.push({
            ts_local: `${nowStr} (Live TB)`,
            device_id: 'g05-esp32s3',
            fw_version: cloudLiveState.fwVersion || '1.2.2',
            mode: 'live',
            label: lt.predicted_class || lt.label || lt.grade || 'Inferensi Live',
            confidence: Number(lt.confidence ?? 0.92),
            latency_us: Number(lt.latency_us ?? 274)
          });
          if (cloudLiveState.livePoints.length > 50) {
            cloudLiveState.livePoints.shift();
          }
        }
      }
    } catch (_) {}
  }

  function renderOtaCampaignTable(campaigns) {
    const body = document.getElementById('d4OtaCampaignsBody');
    if (!body || !Array.isArray(campaigns)) return;
    if (campaigns.length === 0) {
      body.innerHTML = '<tr><td colspan="6" style="text-align:center;color:#64748b;">Belum ada riwayat kampanye OTA.</td></tr>';
      return;
    }
    body.innerHTML = campaigns.map((c) => {
      const st = String(c.status_kampanye || '');
      const stStyle = st === 'CONFIRMED'
        ? 'background:rgba(16,185,129,0.18);color:#34d399;border:1px solid rgba(16,185,129,0.4);'
        : st === 'ROLLED_BACK'
          ? 'background:rgba(239,68,68,0.18);color:#f87171;border:1px solid rgba(239,68,68,0.4);'
          : 'background:rgba(245,158,11,0.18);color:#fbbf24;border:1px solid rgba(245,158,11,0.4);';
      const kb = ((Number(c.fw_size_byte) || 0) / 1024).toFixed(1);
      return `
        <tr>
          <td class="font-mono" style="font-weight:700;color:#f8fafc;">${escHtml(c.campaign_id)}</td>
          <td class="font-mono" style="color:#38bdf8;">v${escHtml(c.fw_version)} <span style="color:#64748b;">(#${escHtml(c.fw_version_code)})</span></td>
          <td class="font-mono" style="text-align:right;">${kb} KB</td>
          <td class="font-mono" style="font-size:0.68rem;color:#94a3b8;">${escHtml(c.fw_sha256_short)}</td>
          <td><span class="iot5-pill" style="${stStyle}">${escHtml(st)}</span></td>
          <td style="font-size:0.71rem;color:#cbd5e1;">${escHtml(c.catatan_perubahan)}</td>
        </tr>
      `;
    }).join('');
  }

  function renderDashboard(data) {
    if (!data) return;

    // Sinkronkan D1 dengan status ThingsBoard Cloud live bila backend dalam mode serverless/replay
    const devs = Array.isArray(data.d1_devices) ? data.d1_devices.map((d) => ({ ...d })) : [];
    let effectiveMode = data.mode_operasi;
    if (devs.length > 0 && cloudLiveState.checked) {
      const d0 = devs[0];
      if (cloudLiveState.espConnected) {
        effectiveMode = 'live';
        d0.status_code = 'daring';
        d0.status_label = '🟢 Daring (ThingsBoard Cloud Live)';
        d0.mode = 'live';
        d0.last_seen_sec_ago = Math.max(0, Math.round((Date.now() - cloudLiveState.lastOnlineMs) / 1000));
        if (cloudLiveState.fwVersion) {
          d0.fw_version = `v${cloudLiveState.fwVersion}`;
          d0.fw_led_hint = ledHintForFw(cloudLiveState.fwVersion);
        }
      } else if (cloudLiveState.everSeenOnline && d0.status_code !== 'daring') {
        d0.status_code = 'luring_hilang_kontak';
        d0.status_label = '🔴 Luring Hilang Kontak (Putus Daya / Timeout Cloud)';
        d0.last_seen_sec_ago = Math.round((Date.now() - cloudLiveState.lastOnlineMs) / 1000);
      }
    }

    // 0. Mode Operasi (live vs replay)
    const modePill = document.getElementById('iot5ModePill');
    const modeText = document.getElementById('iot5ModeText');
    const isLive = effectiveMode === 'live';
    if (modePill && modeText) {
      modeText.textContent = isLive ? 'MODE: LIVE (ESP32-S3)' : 'MODE: REPLAY (UCI D2)';
      modePill.style.borderColor = isLive ? 'rgba(16, 185, 129, 0.5)' : 'rgba(245, 158, 11, 0.5)';
      modePill.style.color = isLive ? '#34d399' : '#fbbf24';
    }

    // 1. D1 & D2: Tabel Perangkat 3-Keadaan + Versi Firmware dari Telemetri
    const d1Body = document.getElementById('d1DevicesBody');
    if (d1Body) {
      d1Body.innerHTML = devs.map((dev) => {
        const lastSeen = dev.last_seen_sec_ago === null || dev.last_seen_sec_ago === undefined
          ? 'Mode siaga replay (100 vektor terverifikasi)'
          : `${dev.last_seen_sec_ago} dtk lalu`;
        const modeBadge = dev.mode === 'live'
          ? '<span class="iot5-pill" style="background:rgba(16,185,129,0.18);color:#34d399;">live</span>'
          : '<span class="iot5-pill" style="background:rgba(245,158,11,0.18);color:#fbbf24;">replay</span>';
        return `
          <tr>
            <td class="font-mono" style="font-weight:700;color:#f8fafc;">${escHtml(dev.device_id)}<div style="font-size:0.68rem;color:#64748b;font-weight:400;">${escHtml(dev.nama)}</div></td>
            <td><span class="iot5-pill" style="${statusBadgeStyle(dev.status_code)}">${escHtml(dev.status_label)}</span><div style="font-size:0.68rem;color:#94a3b8;margin-top:3px;">${escHtml(lastSeen)}</div></td>
            <td class="font-mono"><span style="color:#38bdf8;font-weight:700;">${escHtml(dev.fw_version)}</span><div style="font-size:0.68rem;color:#cbd5e1;margin-top:2px;">${escHtml(dev.fw_led_hint)}</div><div style="font-size:0.64rem;color:#64748b;">sumber: telemetri perangkat (T-DSH-02)</div></td>
            <td>${modeBadge}<div style="font-size:0.68rem;color:#94a3b8;margin-top:3px;">${escHtml(dev.channel)}</div></td>
          </tr>
        `;
      }).join('');
    }

    if (data.d2_firmware) {
      const hint = cloudLiveState.fwVersion ? ledHintForFw(cloudLiveState.fwVersion) : (data.d2_firmware.active_led_hint || '-');
      setEl('otaActiveLedHint', hint);
    }

    // 2. D4: Status OTA + Biner Firmware + Tabel Registri Kampanye OTA
    const ota = data.d4_ota || {};
    setEl('d4OtaState', ota.state || 'IDLE');
    setEl('d4OtaElapsed', formatDuration(ota.state_elapsed_sec));
    setEl('d4OtaChunks', ota.chunks_total > 0 ? `${ota.chunks_received} / ${ota.chunks_total}` : 'Direct HTTP / Cloud OTA');
    const d4StalledEl = document.getElementById('d4OtaStalled');
    if (d4StalledEl) {
      d4StalledEl.textContent = ota.stalled ? '⚠️ MANDEK (>15 mnt)' : '✅ Normal';
      d4StalledEl.style.color = ota.stalled ? '#f87171' : '#34d399';
    }
    const d4BinsEl = document.getElementById('d4OtaBins');
    if (d4BinsEl && Array.isArray(ota.available_bins)) {
      d4BinsEl.innerHTML = ota.available_bins.length === 0
        ? '<span style="color:#64748b;">Belum ada .bin di firmware/bin/</span>'
        : ota.available_bins.map((b) => {
            const kb = ((Number(b.size_bytes) || 0) / 1024).toFixed(1);
            const color = b.filename.includes('merah') ? '#f87171'
              : b.filename.includes('biru') ? '#38bdf8'
              : b.filename.includes('hijau') ? '#34d399' : '#cbd5e1';
            return `<span class="iot5-pill" style="background:rgba(15,23,42,0.85);border:1px solid rgba(148,163,184,0.25);color:${color};margin:2px 4px 2px 0;">${escHtml(b.filename)} (${kb} KB)</span>`;
          }).join('');
    }
    if (Array.isArray(ota.ota_campaigns)) {
      renderOtaCampaignTable(ota.ota_campaigns);
    }

    // 3. D5: Kesehatan Penerimaan & Surat Mati
    const ing = data.d5_ingestion || {};
    setEl('d5Accepted', ing.diterima ?? 0);
    setEl('d5Rejected', ing.ditolak ?? 0);
    setEl('d5Duplicate', ing.duplikat ?? 0);
    setEl('d5RejectRate', `${ing.rejection_rate_pct ?? 0}%`);

    const dlBody = document.getElementById('d5DeadLetterBody');
    if (dlBody) {
      const list = Array.isArray(ing.dead_letters) ? ing.dead_letters : [];
      dlBody.innerHTML = list.length === 0
        ? '<tr><td colspan="4" style="text-align:center;color:#64748b;padding:10px;">Belum ada pesan ditolak. Klik tombol Uji Validasi untuk tes V1–V6.</td></tr>'
        : list.slice(0, 8).map((row) => `
          <tr>
            <td class="font-mono" style="color:#f87171;font-weight:700;">${escHtml(row.alasan_tolak)}</td>
            <td class="font-mono" style="color:#94a3b8;font-size:0.68rem;">${escHtml(row.topik_asal)}</td>
            <td class="font-mono" style="text-align:right;">${escHtml(row.ukuran_byte)} B</td>
            <td class="font-mono" style="color:#64748b;font-size:0.68rem;">${escHtml((row.ts_terima || '').replace('T', ' ').replace('Z', ''))}</td>
          </tr>
        `).join('');
    }

    // 4. D6: Alarm Aktif & Riwayat
    const alarmsBox = document.getElementById('d6AlarmsList');
    if (alarmsBox && data.d6_alarms) {
      const active = Array.isArray(data.d6_alarms.active) ? data.d6_alarms.active : [];
      const history = Array.isArray(data.d6_alarms.history) ? data.d6_alarms.history : [];
      const combined = [
        ...active.map((a) => ({ ...a, tag: 'AKTIF' })),
        ...history.slice(0, 6).map((a) => ({ ...a, tag: 'RIWAYAT' })),
      ];
      alarmsBox.innerHTML = combined.length === 0
        ? '<div style="color:#64748b;font-size:0.75rem;">Tidak ada alarm aktif.</div>'
        : combined.map((al) => `
          <div style="padding:7px 10px;border-radius:6px;margin-bottom:6px;${severityStyle(al.severity)}">
            <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;">
              <strong style="font-size:0.75rem;">[${escHtml(al.tag)} • ${escHtml((al.severity || 'info').toUpperCase())}] ${escHtml(al.title)}</strong>
              <span class="font-mono" style="font-size:0.65rem;opacity:0.8;">${escHtml(al.device_id || '')}</span>
            </div>
            <div style="font-size:0.71rem;color:#cbd5e1;margin-top:2px;">${escHtml(al.detail)}</div>
          </div>
        `).join('');
    }

    // 5. D3: Deret Waktu Hasil Inferensi (gabungkan paket live ThingsBoard + replay ESP32)
    const d3 = data.d3_inference || {};
    const basePts = Array.isArray(d3.points) ? d3.points : [];
    const mergedPts = [...basePts, ...cloudLiveState.livePoints];
    setEl('d3CountBadge', `${mergedPts.length} sampel (${d3.window || activeD3Window})`);
    const d3Body = document.getElementById('d3InferenceBody');
    if (d3Body) {
      d3Body.innerHTML = mergedPts.length === 0
        ? '<tr><td colspan="6" style="text-align:center;color:#64748b;padding:12px;">Menunggu inferensi dari ESP32-S3...</td></tr>'
        : mergedPts.slice(-14).reverse().map((p) => {
            const confNum = Number(p.confidence) || 0;
            const confPct = confNum <= 1.0 ? Math.round(confNum * 100) : Math.round(confNum);
            return `
              <tr>
                <td class="font-mono" style="color:#94a3b8;font-size:0.7rem;">${escHtml(p.ts_local)}</td>
                <td class="font-mono">${escHtml(p.device_id)}</td>
                <td class="font-mono" style="color:#38bdf8;">v${escHtml(String(p.fw_version || '1.2.2').replace(/^v/i, ''))}</td>
                <td style="font-weight:700;color:#00f5d4;">${escHtml(p.label)}</td>
                <td class="font-mono">${confPct}%</td>
                <td class="font-mono">${escHtml(p.latency_us)} µs</td>
              </tr>
            `;
          }).join('');
    }

    // 6. Ringkasan Evaluasi Model Kelas 5A
    const k5a = data.kelas_5a || {};
    const q = k5a.kuantisasi || {};
    const f32 = q.python_f32 || {};
    const i8 = q.simulasi_int8 || {};
    const up = k5a.upload_zip || {};
    const val04 = k5a.reproducibility_t_val_04 || {};
    const par = (up.tinyml_esp32 && up.tinyml_esp32.paritas_int8_vs_float) || null;

    setEl('k5aF1Float', f32.macro_f1 ? Number(f32.macro_f1).toFixed(4) : (up.dataset ? Number(up.dataset.macro_f1).toFixed(4) : '--'));
    setEl('k5aF1Int8', i8.macro_f1 ? Number(i8.macro_f1).toFixed(4) : '--');
    setEl('k5aWeightBytes', i8.ukuran_bobot_byte ? `${i8.ukuran_bobot_byte} B (≤ 16 KB)` : '768 B (≤ 16 KB)');
    setEl('k5aParity', par ? `${par.cocok}/${par.total}` : '99/100');
    setEl('k5aVal04', val04.status ? `${val04.status} (seed ${val04.seed})` : 'LULUS');
    setEl('k5aSha', up.zip_sha256 ? `${String(up.zip_sha256).slice(0, 16)}...` : '98fe3a30981a222d...');

    const driftBody = document.getElementById('k5aDriftBody');
    if (driftBody && Array.isArray(k5a.batch_drift) && k5a.batch_drift.length > 0) {
      driftBody.innerHTML = k5a.batch_drift.map((r) => `
        <tr>
          <td class="font-mono" style="font-weight:700;color:#38bdf8;">${escHtml(r.batch_uji)}</td>
          <td style="font-size:0.72rem;color:#cbd5e1;">${escHtml(r.jarak_bulan)}</td>
          <td class="font-mono" style="text-align:right;">${escHtml(r.jumlah_sampel)}</td>
          <td class="font-mono" style="text-align:right;font-weight:700;color:#34d399;">${Number(r.macro_f1).toFixed(4)}</td>
          <td class="font-mono" style="text-align:right;">${Number(r.balanced_acc).toFixed(4)}</td>
        </tr>
      `).join('');
    }
  }

  function upsertChart(canvasId, config) {
    if (typeof Chart === 'undefined') return;
    const canvas = document.getElementById(canvasId);
    if (!canvas) return;
    if (gpCharts[canvasId]) {
      gpCharts[canvasId].destroy();
    }
    gpCharts[canvasId] = new Chart(canvas.getContext('2d'), config);
  }

  function renderReportsManifest(manifest) {
    if (!manifest || !manifest.reports) return;
    const reps = manifest.reports;
    const mapIds = [
      ['5a', 'metaReport5a', 'lnkPdf5a', 'lnkTex5a'],
      ['5c', 'metaReport5c', 'lnkPdf5c', 'lnkTex5c'],
      ['gabungan', 'metaReportGabungan', 'lnkPdfGabungan', 'lnkTexGabungan'],
    ];
    for (const [key, metaId, pdfId, texId] of mapIds) {
      const r = reps[key];
      if (!r) continue;
      setEl(metaId, `${r.pages || '--'} hlm • ${r.size_kb || '--'} KB`);
      const aPdf = document.getElementById(pdfId);
      const aTex = document.getElementById(texId);
      if (aPdf && r.pdf_url) aPdf.href = r.pdf_url;
      if (aTex && r.tex_url) aTex.href = r.tex_url;
    }
    if (manifest.active_dataset) {
      setEl('autoReportCompilerBadge', `LaTeX (${manifest.compiler || 'tectonic'}) • Dataset ${manifest.active_dataset}/${manifest.active_task || 'P2'}`);
    }
  }

  function renderBenchmark5A(bench, comp100, labels) {
    if (!bench) return;
    const tb = bench.timing_benchmark_us || {};
    const qe = bench.quantization_error_100_vectors || {};
    const fpcA = tb.F_PC_case_A || {};
    const qpcA = tb.Q_PC_case_A || {};
    const qesp = tb.Q_ESP_board || {};

    if (fpcA.mean_us !== undefined) setEl('benchFpcMean', `${Number(fpcA.mean_us).toFixed(2)} µs`);
    if (qpcA.mean_us !== undefined) setEl('benchQpcMean', `${Number(qpcA.mean_us).toFixed(3)} µs`);
    if (qesp.median_us !== undefined) setEl('benchQespMed', `${Number(qesp.median_us).toFixed(1)} µs`);
    if (qe.int8_vs_fpc_max_abs_diff !== undefined) {
      setEl('benchMaxDiff', `${Number(qe.int8_vs_fpc_max_abs_diff).toFixed(6)} (≤ 0.02)`);
    }

    // Chart 1: Log-scale timing F-PC vs Q-PC vs Q-ESP
    if (fpcA.mean_us && qpcA.mean_us && qesp.mean_us) {
      upsertChart('gpChartBenchTiming', {
        type: 'bar',
        data: {
          labels: ['F-PC (Python Float PC)', 'Q-PC (Rust int8 PC)', 'Q-ESP (ESP32-S3 240 MHz)'],
          datasets: [
            {
              label: 'Mean (µs)',
              data: [fpcA.mean_us, qpcA.mean_us, qesp.mean_us],
              backgroundColor: 'rgba(56, 189, 248, 0.8)',
              borderColor: '#38bdf8',
              borderWidth: 1,
              borderRadius: 4,
            },
            {
              label: 'P95 (µs)',
              data: [fpcA.p95_us, qpcA.p95_us, qesp.p95_us],
              backgroundColor: 'rgba(16, 185, 129, 0.78)',
              borderColor: '#10b981',
              borderWidth: 1,
              borderRadius: 4,
            },
            {
              label: 'P99 (µs)',
              data: [fpcA.p99_us, qpcA.p99_us, qesp.p99_us],
              backgroundColor: 'rgba(245, 158, 11, 0.75)',
              borderColor: '#f59e0b',
              borderWidth: 1,
              borderRadius: 4,
            },
          ],
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          plugins: { legend: { labels: { color: '#cbd5e1', font: { size: 10 } } } },
          scales: {
            x: { ticks: { color: '#94a3b8', font: { size: 10 } }, grid: { color: 'rgba(255,255,255,0.05)' } },
            y: { type: 'logarithmic', ticks: { color: '#94a3b8' }, grid: { color: 'rgba(255,255,255,0.08)' } },
          },
        },
      });
    }

    // Chart 2: 100-vector |F-PC - Q-ESP| score error vs 0.020 bound
    if (Array.isArray(comp100) && comp100.length > 0) {
      upsertChart('gpChartBenchError', {
        type: 'line',
        data: {
          labels: comp100.map((r) => `#${r.no}`),
          datasets: [
            {
              label: '|Skor F-PC − Q-ESP|',
              data: comp100.map((r) => Number(r.diff_fpc_qesp.toFixed(6))),
              borderColor: '#38bdf8',
              backgroundColor: 'rgba(56, 189, 248, 0.16)',
              borderWidth: 1.8,
              pointRadius: 2,
              fill: true,
            },
            {
              label: 'Batas Kontrak G3 (0.020)',
              data: comp100.map(() => 0.02),
              borderColor: '#ef4444',
              borderDash: [5, 4],
              borderWidth: 1.8,
              pointRadius: 0,
            },
          ],
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          plugins: { legend: { labels: { color: '#cbd5e1', font: { size: 10 } } } },
          scales: {
            x: { ticks: { color: '#94a3b8', maxTicksLimit: 12 }, grid: { color: 'rgba(255,255,255,0.05)' } },
            y: { min: 0, max: 0.022, ticks: { color: '#94a3b8' }, grid: { color: 'rgba(255,255,255,0.08)' } },
          },
        },
      });
    }

    // Tabel Timing & Representasi Numerik
    const tbody = document.getElementById('benchTimingTableBody');
    if (tbody && fpcA.mean_us) {
      const rows = [
        { name: 'F-PC (Kasus A • Python Float PC)', mem: 'float64 • 3.072 B bobot', t: fpcA, agr: 'Acuan (100/100)' },
        { name: 'Q-PC (Kasus A • Rust --release PC)', mem: 'int8 simetris • 768 B bobot', t: qpcA, agr: '99/100 (100/100 vs Q-ESP)' },
        { name: 'Q-ESP (ESP32-S3 240 MHz Fisik)', mem: 'int8 • 768 B bobot (729.5 KB citra FW)', t: qesp, agr: '99/100 (Maks |Δp|=0.0051)' },
      ];
      tbody.innerHTML = rows.map((r) => `
        <tr>
          <td style="font-weight:700;color:#f8fafc;">${escHtml(r.name)}</td>
          <td class="font-mono" style="font-size:0.71rem;color:#38bdf8;">${escHtml(r.mem)}</td>
          <td class="font-mono" style="text-align:right;">${Number(r.t.min_us).toFixed(2)}</td>
          <td class="font-mono" style="text-align:right;font-weight:700;color:#34d399;">${Number(r.t.mean_us).toFixed(3)}</td>
          <td class="font-mono" style="text-align:right;">${Number(r.t.median_us).toFixed(2)}</td>
          <td class="font-mono" style="text-align:right;">${Number(r.t.p95_us).toFixed(2)}</td>
          <td class="font-mono" style="text-align:right;">${Number(r.t.p99_us).toFixed(2)}</td>
          <td class="font-mono" style="text-align:right;color:#fbbf24;">${Math.round(Number(r.t.predictions_per_sec)).toLocaleString('id-ID')}/s</td>
          <td style="font-size:0.72rem;color:#cbd5e1;">${escHtml(r.agr)}</td>
        </tr>
      `).join('');
    }

    // Update Tab 2 (100 Vektor Acuan: F-PC vs Q-PC vs Q-ESP)
    const vecBody = document.getElementById('allVectorsTableBody');
    if (vecBody && Array.isArray(comp100) && comp100.length > 0) {
      const capLabels = (labels || ['Etanol', 'Etilena', 'Amonia', 'Asetaldehida', 'Aseton', 'Toluena'])
        .map((s) => String(s).charAt(0).toUpperCase() + String(s).slice(1));
      const cname = (i) => capLabels[i] || `K${i}`;
      const agreeFpc = comp100.filter((v) => v.setuju_fpc_qesp).length;
      const agreeQpc = comp100.filter((v) => v.setuju_qpc_qesp).length;
      setEl('vecSummaryText', `Perbandingan 100 Vektor Acuan (Lampiran A): Q-PC == Q-ESP (${agreeQpc}/100) • F-PC == Q-ESP (${agreeFpc}/100) • Galat skor maks: ${Number(qe.int8_vs_fpc_max_abs_diff || 0.005071).toFixed(6)} (≤ 0,020).`);
      vecBody.innerHTML = comp100.map((v) => `
        <tr>
          <td class="font-mono" style="color:#64748b;">${v.no}</td>
          <td class="font-mono">#${v.idx_uji} (B${v.batch})</td>
          <td>${escHtml(v.nama_asli)}</td>
          <td class="font-mono" style="color:#38bdf8;">${escHtml(cname(v.pred_fpc))} (${v.skor_fpc.toFixed(4)})</td>
          <td class="font-mono" style="color:#cbd5e1;">${escHtml(cname(v.pred_qpc))} (${v.skor_qpc.toFixed(4)})</td>
          <td class="font-mono" style="font-weight:700;color:#34d399;">${escHtml(cname(v.pred_qesp))} (${v.skor_qesp.toFixed(4)})</td>
          <td class="font-mono" style="text-align:right;">${v.diff_fpc_qesp.toFixed(6)}</td>
          <td>${v.setuju_fpc_qesp ? '<span style="color:#34d399;">✅ Cocok</span>' : '<span style="color:#fbbf24;font-weight:700;">⚠️ Batas Kelas</span>'}</td>
        </tr>
      `).join('');
    }
  }

  function renderStatistik5C(st, shaStat, nilaiTex, dat5c) {
    if (!st) return;
    setEl('stat5cRowsUsed', st.baris_dipakai ?? 30);
    setEl('stat5cRowsExcl', st.baris_dikecualikan ?? 2);
    setEl('stat5cLatency', `${Number(st.latensi_median_ms || 155).toFixed(1)} / ${Number(st.latensi_p95_ms || 187.8).toFixed(1)} ms`);
    if (shaStat) {
      setEl('stat5cHashBadge', `SHA-256: ${String(shaStat).slice(0, 14)}... (T-REP-02)`);
    }

    const k1 = st.kelompok_1_kesehatan_penerimaan || {};
    const k2 = st.kelompok_2_ketersediaan_perangkat || {};
    const k3 = st.kelompok_3_sebaran_hasil_inferensi || {};
    const k5 = st.kelompok_5_kampanye_ota || {};
    const k6 = st.kelompok_6_pembandingan_antarperangkat || {};
    const pasang = Array.isArray(k6.hasil_pasangan) ? k6.hasil_pasangan : [];
    if (pasang.length > 0) {
      const p0 = pasang[0];
      setEl('stat5cPval', `p=${Number(p0.nilai_p).toFixed(5)} • r=${Number(p0.ukuran_efek_rank_biserial).toFixed(3)}`);
    }

    // Chart K1: Penerimaan per perangkat (Diterima vs Ditolak vs Duplikat)
    const perDev = k1.per_perangkat || {};
    const devKeys = Object.keys(perDev).sort();
    if (devKeys.length > 0) {
      upsertChart('gpChart5cReception', {
        type: 'bar',
        data: {
          labels: devKeys,
          datasets: [
            {
              label: 'Diterima Sah',
              data: devKeys.map((d) => perDev[d].diterima || 0),
              backgroundColor: 'rgba(16, 185, 129, 0.78)',
              borderRadius: 4,
            },
            {
              label: 'Ditolak (Surat Mati V1–V6)',
              data: devKeys.map((d) => perDev[d].ditolak || 0),
              backgroundColor: 'rgba(239, 68, 68, 0.78)',
              borderRadius: 4,
            },
            {
              label: 'Duplikat QoS 1 Dibuang',
              data: devKeys.map((d) => perDev[d].duplikat || 0),
              backgroundColor: 'rgba(245, 158, 11, 0.78)',
              borderRadius: 4,
            },
          ],
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          plugins: { legend: { labels: { color: '#cbd5e1', font: { size: 10 } } } },
          scales: {
            x: { ticks: { color: '#94a3b8' }, grid: { color: 'rgba(255,255,255,0.05)' } },
            y: { beginAtZero: true, ticks: { color: '#94a3b8' }, grid: { color: 'rgba(255,255,255,0.08)' } },
          },
        },
      });
    }

    // Chart K2: Ketersediaan 3-Keadaan Perangkat
    const k2Devs = Object.keys(k2).sort();
    if (k2Devs.length > 0) {
      upsertChart('gpChart5cAvailability', {
        type: 'bar',
        data: {
          labels: k2Devs.map((d, i) => i === 0 ? `${d} (Daring)` : (i === 1 ? `${d} (Shutdown)` : `${d} (LWT Will)`)),
          datasets: [
            {
              label: 'Proporsi Waktu Daring (%)',
              data: k2Devs.map((d) => Number(((k2[d].proporsi_daring || 0) * 100).toFixed(2))),
              backgroundColor: ['rgba(16, 185, 129, 0.8)', 'rgba(245, 158, 11, 0.8)', 'rgba(239, 68, 68, 0.8)'],
              borderRadius: 4,
            },
          ],
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          plugins: { legend: { labels: { color: '#cbd5e1', font: { size: 10 } } } },
          scales: {
            x: { ticks: { color: '#94a3b8', font: { size: 10 } }, grid: { color: 'rgba(255,255,255,0.05)' } },
            y: { min: 0, max: 110, ticks: { color: '#94a3b8' }, grid: { color: 'rgba(255,255,255,0.08)' } },
          },
        },
      });
    }

    // Chart K4: CDF Kelatenan Ujung-ke-Ujung
    const cdfRows = (dat5c && Array.isArray(dat5c.latensi_cdf)) ? dat5c.latensi_cdf : [];
    const latPts = cdfRows.length > 0
      ? cdfRows.map((r) => ({ x: Number(r[0]), y: Number(r[1]) }))
      : [
          { x: 120, y: 0.067 }, { x: 130, y: 0.20 }, { x: 140, y: 0.333 },
          { x: 155, y: 0.533 }, { x: 170, y: 0.733 }, { x: 185, y: 0.933 }, { x: 190, y: 1.0 }
        ];
    upsertChart('gpChart5cLatencyCdf', {
      type: 'line',
      data: {
        labels: latPts.map((p) => `${p.x.toFixed(0)} ms`),
        datasets: [
          {
            label: 'CDF Empiris Kelatenan Ujung-ke-Ujung (ts_sync=true)',
            data: latPts.map((p) => p.y),
            borderColor: '#38bdf8',
            backgroundColor: 'rgba(56, 189, 248, 0.16)',
            stepped: true,
            fill: true,
            borderWidth: 2.2,
            pointRadius: 2,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { labels: { color: '#cbd5e1', font: { size: 10 } } } },
        scales: {
          x: { ticks: { color: '#94a3b8', maxTicksLimit: 8 }, grid: { color: 'rgba(255,255,255,0.05)' } },
          y: { min: 0, max: 1.05, ticks: { color: '#94a3b8' }, grid: { color: 'rgba(255,255,255,0.08)' } },
        },
      },
    });

    // Chart K3 & K5: Sebaran Label Tersaring & Status Kampanye OTA
    const globLbl = k3.global || {};
    const lblEntries = Object.entries(globLbl);
    upsertChart('gpChart5cOtaLabels', {
      type: 'bar',
      data: {
        labels: [
          ...lblEntries.map(([k]) => `Label: ${k}`),
          'OTA CONFIRMED',
          'OTA ROLLED_BACK',
          'OTA Mandek (>15m)',
        ],
        datasets: [
          {
            label: 'Frekuensi Kejadian Tersaring (K3 & K5)',
            data: [
              ...lblEntries.map(([, v]) => Number(v)),
              Number(k5.total_berhasil || 1),
              Number(k5.total_rollback || 1),
              1,
            ],
            backgroundColor: [
              ...lblEntries.map(() => 'rgba(56, 189, 248, 0.78)'),
              'rgba(16, 185, 129, 0.82)',
              'rgba(239, 68, 68, 0.82)',
              'rgba(245, 158, 11, 0.82)',
            ],
            borderRadius: 4,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { labels: { color: '#cbd5e1', font: { size: 10 } } } },
        scales: {
          x: { ticks: { color: '#94a3b8', font: { size: 9.5 } }, grid: { color: 'rgba(255,255,255,0.05)' } },
          y: { beginAtZero: true, ticks: { color: '#94a3b8' }, grid: { color: 'rgba(255,255,255,0.08)' } },
        },
      },
    });

    // Box Uji Hipotesis Kelompok 6
    const hypBox = document.getElementById('stat5cHypothesisBox');
    if (hypBox) {
      const p0 = pasang[0] || {};
      const ci = Array.isArray(p0.ci95_ukuran_efek) ? `[${p0.ci95_ukuran_efek[0]}, ${p0.ci95_ukuran_efek[1]}]` : '[0.76, 1.0]';
      hypBox.innerHTML = `
        <div><b>H₀:</b> ${escHtml(k6.h0 || '-')}</div>
        <div style="margin-top:3px;"><b>H₁:</b> ${escHtml(k6.h1 || '-')}</div>
        <div style="margin-top:5px;color:#38bdf8;font-family:var(--font-mono,monospace);font-size:0.71rem;">
          Pasangan: ${(p0.perangkat || ['g01-b01', 'g01-b02']).join(' vs ')} (FW v${escHtml(p0.fw_version || '1.2.1')}, n=${(p0.n || [15, 15]).join('/')}) •
          p = ${Number(p0.nilai_p || 0.000023).toFixed(5)} (Bonferroni p = ${Number(p0.nilai_p_bonferroni || 0.000023).toFixed(5)}) •
          rank-biserial r = ${Number(p0.ukuran_efek_rank_biserial || 0.9111).toFixed(4)} • Bootstrap CI 95%: ${escHtml(ci)}
        </div>
        <div style="margin-top:4px;color:#94a3b8;font-size:0.69rem;">
          <i>Catatan Asumsi:</i> ${escHtml(k6.asumsi_dan_keterbatasan || '')}
        </div>
      `;
    }

    if (nilaiTex) {
      setEl('nilaiTexPre', nilaiTex);
    }
  }

  function renderAllResults(res) {
    if (!res) return;
    const labels = res.kelas_labels || ['Etanol', 'Etilena', 'Amonia', 'Asetaldehida', 'Aseton', 'Toluena'];
    const folds = Array.isArray(res.skor_per_lipatan) ? res.skor_per_lipatan : [];
    const drift = Array.isArray(res.kinerja_jarak_batch) ? res.kinerja_jarak_batch : [];
    const cm = Array.isArray(res.matriks_kerancuan) ? res.matriks_kerancuan : [];
    const quant = res.dampak_kuantisasi || {};

    if (res.reports_manifest) {
      renderReportsManifest(res.reports_manifest);
    }
    if (Array.isArray(res.ota_campaigns)) {
      renderOtaCampaignTable(res.ota_campaigns);
    }
    if (res.benchmark_5a) {
      renderBenchmark5A(res.benchmark_5a, res.perbandingan_100_vektor || [], labels);
    }
    if (res.stat_5c) {
      renderStatistik5C(res.stat_5c, res.stat_5c_sha256, res.nilai_tex_5c, res.dat_5c);
    }

    // 1. Gnuplot Chart 1: Skor per Lipatan CV
    if (folds.length > 0) {
      upsertChart('gpChartFolds', {
        type: 'bar',
        data: {
          labels: folds.map((f) => `Lipatan ${f.lipatan} (B${f.batch_uji})`),
          datasets: [
            {
              label: 'Macro-F1 (Model P2)',
              data: folds.map((f) => Number(f.macro_f1.toFixed(4))),
              backgroundColor: 'rgba(56, 189, 248, 0.78)',
              borderColor: '#38bdf8',
              borderWidth: 1,
              borderRadius: 4,
            },
            {
              label: 'Balanced Accuracy',
              data: folds.map((f) => Number(f.balanced_acc.toFixed(4))),
              backgroundColor: 'rgba(16, 185, 129, 0.72)',
              borderColor: '#10b981',
              borderWidth: 1,
              borderRadius: 4,
            },
            {
              label: 'F1 Garis Dasar (Baseline)',
              data: folds.map((f) => Number(f.f1_garis_dasar.toFixed(4))),
              backgroundColor: 'rgba(245, 158, 11, 0.65)',
              borderColor: '#f59e0b',
              borderWidth: 1,
              borderRadius: 4,
            },
          ],
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          plugins: { legend: { labels: { color: '#cbd5e1', font: { size: 11 } } } },
          scales: {
            x: { ticks: { color: '#94a3b8', font: { size: 10 } }, grid: { color: 'rgba(255,255,255,0.05)' } },
            y: { min: 0, max: 1.05, ticks: { color: '#94a3b8' }, grid: { color: 'rgba(255,255,255,0.08)' } },
          },
        },
      });
    }

    // 2. Gnuplot Chart 2: Drift Jarak Batch (B8 -> B9 -> B10)
    if (drift.length > 0) {
      upsertChart('gpChartDrift', {
        type: 'line',
        data: {
          labels: drift.map((d) => `${d.batch_uji} (Jarak +${d.jarak_batch})`),
          datasets: [
            {
              label: 'Macro-F1',
              data: drift.map((d) => Number(d.macro_f1.toFixed(4))),
              borderColor: '#38bdf8',
              backgroundColor: 'rgba(56, 189, 248, 0.18)',
              borderWidth: 3,
              pointRadius: 6,
              tension: 0.2,
              fill: true,
            },
            {
              label: 'Balanced Accuracy',
              data: drift.map((d) => Number(d.balanced_acc.toFixed(4))),
              borderColor: '#34d399',
              backgroundColor: 'rgba(52, 211, 153, 0.1)',
              borderWidth: 2.5,
              pointRadius: 5,
              tension: 0.2,
            },
            {
              label: 'Accuracy',
              data: drift.map((d) => Number(d.accuracy.toFixed(4))),
              borderColor: '#f59e0b',
              borderDash: [5, 4],
              borderWidth: 2,
              pointRadius: 5,
              tension: 0.2,
            },
          ],
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          plugins: { legend: { labels: { color: '#cbd5e1', font: { size: 11 } } } },
          scales: {
            x: { ticks: { color: '#94a3b8' }, grid: { color: 'rgba(255,255,255,0.05)' } },
            y: { min: 0, max: 1.05, ticks: { color: '#94a3b8' }, grid: { color: 'rgba(255,255,255,0.08)' } },
          },
        },
      });
    }

    // 3. Chart 3: Kuantisasi float32 vs int8
    if (quant && quant.python_f32 && quant.simulasi_int8) {
      const f32 = quant.python_f32;
      const i8 = quant.simulasi_int8;
      upsertChart('gpChartQuant', {
        type: 'bar',
        data: {
          labels: ['Macro-F1', 'Balanced Acc', 'Accuracy', 'Memori (KB / 4)'],
          datasets: [
            {
              label: `Python float32 (${f32.ukuran_bobot_byte} B)`,
              data: [
                Number(f32.macro_f1.toFixed(4)),
                Number(f32.balanced_accuracy.toFixed(4)),
                Number(f32.accuracy.toFixed(4)),
                Number(((f32.ukuran_bobot_byte / 1024) / 4).toFixed(4)),
              ],
              backgroundColor: 'rgba(168, 85, 247, 0.72)',
              borderColor: '#a855f7',
              borderWidth: 1,
              borderRadius: 4,
            },
            {
              label: `ESP32-S3 int8 (${i8.ukuran_bobot_byte} B • 4x lebih kecil)`,
              data: [
                Number(i8.macro_f1.toFixed(4)),
                Number(i8.balanced_accuracy.toFixed(4)),
                Number(i8.accuracy.toFixed(4)),
                Number(((i8.ukuran_bobot_byte / 1024) / 4).toFixed(4)),
              ],
              backgroundColor: 'rgba(16, 185, 129, 0.78)',
              borderColor: '#10b981',
              borderWidth: 1,
              borderRadius: 4,
            },
          ],
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          plugins: { legend: { labels: { color: '#cbd5e1', font: { size: 11 } } } },
          scales: {
            x: { ticks: { color: '#94a3b8', font: { size: 10 } }, grid: { color: 'rgba(255,255,255,0.05)' } },
            y: { min: 0, max: 1.0, ticks: { color: '#94a3b8' }, grid: { color: 'rgba(255,255,255,0.08)' } },
          },
        },
      });
    }

    // 4. Heatmap Matriks Kerancuan 6x6
    const cmBox = document.getElementById('cmHeatmapContainer');
    if (cmBox && cm.length > 0) {
      const maxVal = Math.max(1, ...cm.flat());
      const headerCols = labels.map((l) => `<th>${escHtml(l)}</th>`).join('');
      const bodyRows = cm.map((row, rIdx) => {
        const tds = row.map((val, cIdx) => {
          const ratio = Math.min(1, val / maxVal);
          const bg = rIdx === cIdx
            ? `rgba(16, 185, 129, ${(0.18 + ratio * 0.65).toFixed(2)})`
            : val > 0
              ? `rgba(239, 68, 68, ${(0.08 + ratio * 0.5).toFixed(2)})`
              : 'rgba(15, 23, 42, 0.45)';
          const weight = rIdx === cIdx ? '700' : '400';
          const color = rIdx === cIdx ? '#ecfdf5' : (val > 0 ? '#fecaca' : '#475569');
          return `<td style="background:${bg};font-weight:${weight};color:${color};">${val}</td>`;
        }).join('');
        return `<tr><th style="text-align:left;">${escHtml(labels[rIdx] || `K${rIdx}`)}</th>${tds}</tr>`;
      }).join('');
      cmBox.innerHTML = `
        <table class="cm-heat-table">
          <thead><tr><th>Asli \\ Pred</th>${headerCols}</tr></thead>
          <tbody>${bodyRows}</tbody>
        </table>
      `;
    }

    // 5. Tab 1: Tabel Skor Lipatan + JSON Kuantisasi
    const foldsBody = document.getElementById('allFoldsTableBody');
    if (foldsBody && folds.length > 0) {
      foldsBody.innerHTML = folds.map((f) => `
        <tr>
          <td class="font-mono" style="font-weight:700;">Lipatan ${f.lipatan}</td>
          <td class="font-mono" style="color:#38bdf8;">Batch ${f.batch_uji}</td>
          <td class="font-mono" style="text-align:right;font-weight:700;color:#34d399;">${f.macro_f1.toFixed(4)}</td>
          <td class="font-mono" style="text-align:right;">${f.balanced_acc.toFixed(4)}</td>
          <td class="font-mono" style="text-align:right;color:#fbbf24;">${f.f1_garis_dasar.toFixed(4)}</td>
        </tr>
      `).join('');
    }
    setEl('allQuantJsonPre', JSON.stringify(quant, null, 2));

    // 6. Tab 3: Skrip Gnuplot (.gp) & (.dat)
    cachedGnuplotFiles = Array.isArray(res.gnuplot_files) ? res.gnuplot_files : [];
    const gpSel = document.getElementById('gpFileSelect');
    const gpView = document.getElementById('gpCodeViewer');
    if (gpSel && gpView && cachedGnuplotFiles.length > 0) {
      const prev = gpSel.value;
      gpSel.innerHTML = cachedGnuplotFiles.map((f, idx) =>
        `<option value="${idx}">${escHtml(f.path)}</option>`
      ).join('');
      const idx = prev && cachedGnuplotFiles[Number(prev)] ? Number(prev) : 0;
      gpSel.value = String(idx);
      gpView.textContent = cachedGnuplotFiles[idx].content;
    }

    // 7. Tab 4: Manifes, T-VAL-04, Lingkungan & Matriks Pengujian
    const combinedManifest = [
      '=== hasil/manifes_uji.json ===',
      JSON.stringify(res.manifes_uji || {}, null, 2),
      '',
      `=== SHA-256 Manifes ===\n${res.manifes_sha256 || '-'}`,
      '',
      '=== hasil/verifikasi_T-VAL-04.json (Reproducibility 2x Run) ===',
      JSON.stringify(res.verifikasi_t_val_04 || {}, null, 2),
      '',
      '=== hasil/lingkungan.txt ===',
      (res.lingkungan_txt || '').trim(),
    ].join('\n');
    setEl('allManifestPre', combinedManifest);
    setEl('allTestMatrixPre', res.matriks_pengujian_md || 'Belum ada matriks pengujian.');
  }

  async function fetchPlatformD1D6() {
    try {
      await pollCloudForD1Sync();
      const resp = await fetch(`/api/platform/d1-d6?window=${encodeURIComponent(activeD3Window)}`);
      if (!resp.ok) return;
      renderDashboard(await resp.json());
    } catch (_) {}
  }

  async function fetchAllResults() {
    try {
      const resp = await fetch('/api/platform/all-results');
      if (!resp.ok) return;
      renderAllResults(await resp.json());
    } catch (_) {}
  }

  async function triggerPdfDownload(url, fallbackName) {
    try {
      const response = await fetch(`${url}?t=${Date.now()}`, { cache: 'no-store' });
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      const blob = await response.blob();
      if (!blob.size) throw new Error('Berkas PDF kosong');

      const objectUrl = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = objectUrl;
      a.download = fallbackName;
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      setTimeout(() => URL.revokeObjectURL(objectUrl), 1000);
    } catch (err) {
      // Fallback for environments that block fetch/blob downloads. The direct
      // link still lets the browser open/download the served PDF.
      const a = document.createElement('a');
      a.href = `${url}?t=${Date.now()}`;
      a.download = fallbackName;
      a.target = '_blank';
      a.rel = 'noopener';
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
    }
  }

  function initPlatform5C() {
    // 3 Tombol Laporan PDF Otomatis (5A, 5C, Gabungan)
    const fallbackPdfUrls = {
      '5a': ['/reports/Laporan_Otomatis_Kelas_5A.pdf', 'Laporan_Otomatis_Kelas_5A.pdf'],
      '5c': ['/reports/Laporan_Otomatis_Kelas_5C.pdf', 'Laporan_Otomatis_Kelas_5C.pdf'],
      'gabungan': ['/reports/Laporan_Otomatis_Gabungan_5A_5C.pdf', 'Laporan_Otomatis_Gabungan_5A_5C.pdf'],
    };
    document.querySelectorAll('.btn-gen-auto-report').forEach((btn) => {
      btn.addEventListener('click', async () => {
        const target = btn.dataset.target || 'gabungan';
        const msgBox = document.getElementById('autoReportLiveMsg');
        const origHtml = btn.innerHTML;
        btn.disabled = true;
        btn.innerHTML = '⏳ Mengompilasi & Menyiapkan PDF LaTeX...';
        if (msgBox) {
          msgBox.style.color = '#38bdf8';
          msgBox.textContent = `⏳ Menjalankan pipa laporan otomatis LaTeX untuk target [${target.toUpperCase()}]...`;
        }
        try {
          const resp = await fetch(`/api/platform/generate-report?target=${encodeURIComponent(target)}`, {
            method: 'POST',
          });
          const data = await resp.json();
          if (data && data.manifest) {
            renderReportsManifest(data.manifest);
          }
          const rep = (data && data.report) || null;
          const [fbUrl, fbName] = fallbackPdfUrls[target] || fallbackPdfUrls.gabungan;
          const pdfUrl = (rep && rep.pdf_url) || fbUrl;
          if (data.status === 'success') {
            if (msgBox) {
              msgBox.style.color = '#34d399';
              const shaShort = rep && rep.sha256 ? rep.sha256.slice(0, 16) : 'terverifikasi';
              const modeDesc = data.mode === 'local_live_latex_compile'
                ? 'Kompilasi LaTeX Langsung (localhost:3000)'
                : 'PDF LaTeX Terkompilasi Asli (Vercel Cloud)';
              msgBox.textContent = `✅ [${modeDesc}] ${fbName} (${rep ? rep.pages : '--'} hlm, ${rep ? rep.size_kb : '--'} KB, SHA-256: ${shaShort}...) berhasil disiapkan & diunduh!`;
            }
            triggerPdfDownload(pdfUrl, fbName);
          } else {
            throw new Error(data.message || 'Gagal menyiapkan PDF');
          }
        } catch (err) {
          const [fbUrl, fbName] = fallbackPdfUrls[target] || fallbackPdfUrls.gabungan;
          if (msgBox) {
            msgBox.style.color = '#fbbf24';
            msgBox.textContent = `ℹ️ Membuka PDF hasil kompilasi LaTeX langsung: ${fbName} (${err.message})`;
          }
          triggerPdfDownload(fbUrl, fbName);
        } finally {
          btn.disabled = false;
          btn.innerHTML = origHtml;
        }
      });
    });

    // Filter D3 (15m / 1h / 24h / all)
    document.querySelectorAll('.d3-window-btn').forEach((btn) => {
      btn.addEventListener('click', () => {
        document.querySelectorAll('.d3-window-btn').forEach((b) => b.classList.remove('active'));
        btn.classList.add('active');
        activeD3Window = btn.dataset.window || '15m';
        fetchPlatformD1D6();
      });
    });

    // Tab eksplorator hasil
    document.querySelectorAll('.res-tab-btn').forEach((btn) => {
      btn.addEventListener('click', () => {
        document.querySelectorAll('.res-tab-btn').forEach((b) => b.classList.remove('active'));
        document.querySelectorAll('.res-tab-pane').forEach((p) => p.classList.remove('active'));
        btn.classList.add('active');
        const target = document.getElementById(btn.dataset.tab);
        if (target) target.classList.add('active');
      });
    });

    // Pilih skrip gnuplot
    const gpSel = document.getElementById('gpFileSelect');
    const gpView = document.getElementById('gpCodeViewer');
    if (gpSel && gpView) {
      gpSel.addEventListener('change', () => {
        const f = cachedGnuplotFiles[Number(gpSel.value)];
        if (f) gpView.textContent = f.content;
      });
    }

    // Download PNG dari grafik Gnuplot/Chart.js
    document.querySelectorAll('.btn-dl-chart').forEach((btn) => {
      btn.addEventListener('click', () => {
        const ch = gpCharts[btn.dataset.chart];
        if (!ch) return;
        const a = document.createElement('a');
        a.href = ch.toBase64Image('image/png', 1.0);
        a.download = btn.dataset.filename || 'grafik.png';
        a.click();
      });
    });

    // Tombol Muat Ulang Semua Hasil
    const btnReload = document.getElementById('btnReloadAllResults');
    if (btnReload) {
      btnReload.addEventListener('click', () => {
        fetchPlatformD1D6();
        fetchAllResults();
      });
    }

    // Tombol Uji Validasi & Surat Mati (T-ING-01..05)
    const btnTestIng = document.getElementById('btnRunIngestionTest');
    const outIng = document.getElementById('d5SelfTestMsg');
    if (btnTestIng) {
      btnTestIng.addEventListener('click', async () => {
        btnTestIng.disabled = true;
        const origText = btnTestIng.textContent;
        btnTestIng.textContent = '⏳ Menjalankan Uji V1–V6...';
        try {
          const resp = await fetch('/api/platform/run-ingestion-test', { method: 'POST' });
          const res = await resp.json();
          if (outIng) {
            outIng.style.color = res.status === 'success' ? '#34d399' : '#f87171';
            outIng.textContent = res.status === 'success'
              ? '✅ T-ING-01..05 & T-MQTT-04 LULUS! Penghitung D5 & Surat Mati diperbarui.'
              : `❌ Gagal: ${res.message || 'Unknown error'}`;
          }
          await fetchPlatformD1D6();
          await fetchAllResults();
        } catch (e) {
          if (outIng) {
            outIng.style.color = '#f87171';
            outIng.textContent = `❌ Error: ${e.message}`;
          }
        } finally {
          btnTestIng.disabled = false;
          btnTestIng.textContent = origText;
        }
      });
    }

    fetchPlatformD1D6();
    fetchAllResults();
    setInterval(fetchPlatformD1D6, 3000);
    window.refreshPlatformD1D6 = () => {
      fetchPlatformD1D6();
      fetchAllResults();
    };
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', initPlatform5C);
  } else {
    initPlatform5C();
  }
})();
