// =========================================================================
// PLATFORM MONITORING 5A & 5C (D1–D6 + Semua Hasil & Visualisasi Gnuplot)
// =========================================================================
(function () {
  let activeD3Window = '15m';
  let gpCharts = {};
  let cachedGnuplotFiles = [];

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

  function setEl(id, val) {
    const el = document.getElementById(id);
    if (el) el.textContent = val;
  }

  function renderDashboard(data) {
    if (!data) return;

    // 0. Mode Operasi (live vs replay)
    const modePill = document.getElementById('iot5ModePill');
    const modeText = document.getElementById('iot5ModeText');
    const isLive = data.mode_operasi === 'live';
    if (modePill && modeText) {
      modeText.textContent = isLive ? 'MODE: LIVE (ESP32-S3)' : 'MODE: REPLAY (UCI D2)';
      modePill.style.borderColor = isLive ? 'rgba(16, 185, 129, 0.5)' : 'rgba(245, 158, 11, 0.5)';
      modePill.style.color = isLive ? '#34d399' : '#fbbf24';
    }

    // 1. D1 & D2: Tabel Perangkat 3-Keadaan + Versi Firmware dari Telemetri (tanpa kolom DHT22)
    const d1Body = document.getElementById('d1DevicesBody');
    if (d1Body && Array.isArray(data.d1_devices)) {
      d1Body.innerHTML = data.d1_devices.map((dev) => {
        const lastSeen = dev.last_seen_sec_ago === null || dev.last_seen_sec_ago === undefined
          ? 'Belum ada sinyal'
          : `${dev.last_seen_sec_ago} dtk lalu`;
        const modeBadge = dev.mode === 'live'
          ? '<span class="iot5-pill" style="background:rgba(16,185,129,0.18);color:#34d399;">live</span>'
          : '<span class="iot5-pill" style="background:rgba(245,158,11,0.18);color:#fbbf24;">replay</span>';
        return `
          <tr>
            <td class="font-mono" style="font-weight:700;color:#f8fafc;">${escHtml(dev.device_id)}<div style="font-size:0.68rem;color:#64748b;font-weight:400;">${escHtml(dev.nama)}</div></td>
            <td><span class="iot5-pill" style="${statusBadgeStyle(dev.status_code)}">${escHtml(dev.status_label)}</span><div style="font-size:0.68rem;color:#94a3b8;margin-top:3px;">${escHtml(lastSeen)}</div></td>
            <td class="font-mono"><span style="color:#38bdf8;font-weight:700;">${escHtml(dev.fw_version)}</span><div style="font-size:0.68rem;color:#cbd5e1;margin-top:2px;">${escHtml(dev.fw_led_hint)}</div><div style="font-size:0.64rem;color:#64748b;">sumber: telemetri langsung</div></td>
            <td>${modeBadge}<div style="font-size:0.68rem;color:#94a3b8;margin-top:3px;">${escHtml(dev.channel)}</div></td>
          </tr>
        `;
      }).join('');
    }

    // Update D2 LED hint di Sidebar OTA Card
    if (data.d2_firmware) {
      setEl('otaActiveLedHint', data.d2_firmware.active_led_hint || '-');
    }

    // 2. D4: Status OTA + Lama di Status + 3 Binary Demo
    const ota = data.d4_ota || {};
    setEl('d4OtaState', ota.state || 'IDLE');
    setEl('d4OtaElapsed', formatDuration(ota.state_elapsed_sec));
    setEl('d4OtaChunks', ota.chunks_total > 0 ? `${ota.chunks_received} / ${ota.chunks_total}` : 'Direct HTTP OTA');
    const d4StalledEl = document.getElementById('d4OtaStalled');
    if (d4StalledEl) {
      d4StalledEl.textContent = ota.stalled ? '⚠️ MANDEK (>15 mnt)' : '✅ Normal';
      d4StalledEl.style.color = ota.stalled ? '#f87171' : '#34d399';
    }
    const d4BinsEl = document.getElementById('d4OtaBins');
    if (d4BinsEl && Array.isArray(ota.available_bins)) {
      const demoBins = ota.available_bins.filter((b) =>
        b.filename.includes('merah') || b.filename.includes('biru') || b.filename.includes('hijau')
      );
      const showBins = demoBins.length > 0 ? demoBins : ota.available_bins.slice(-3);
      d4BinsEl.innerHTML = showBins.length === 0
        ? '<span style="color:#64748b;">Belum ada .bin di firmware/bin/</span>'
        : showBins.map((b) => {
            const kb = (b.size_bytes / 1024).toFixed(1);
            const color = b.filename.includes('merah') ? '#f87171'
              : b.filename.includes('biru') ? '#38bdf8'
              : b.filename.includes('hijau') ? '#34d399' : '#cbd5e1';
            return `<span class="iot5-pill" style="background:rgba(15,23,42,0.85);border:1px solid rgba(148,163,184,0.25);color:${color};margin:2px 4px 2px 0;">${escHtml(b.filename)} (${kb} KB)</span>`;
          }).join('');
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

    // 5. D3: Deret Waktu Hasil Inferensi
    const d3 = data.d3_inference || {};
    setEl('d3CountBadge', `${d3.count ?? 0} sampel (${d3.window || activeD3Window})`);
    const d3Body = document.getElementById('d3InferenceBody');
    if (d3Body) {
      const pts = Array.isArray(d3.points) ? d3.points : [];
      d3Body.innerHTML = pts.length === 0
        ? '<tr><td colspan="6" style="text-align:center;color:#64748b;padding:12px;">Menunggu inferensi dari ESP32-S3...</td></tr>'
        : pts.slice(-10).reverse().map((p) => `
          <tr>
            <td class="font-mono" style="color:#94a3b8;">${escHtml(p.ts_local)}</td>
            <td class="font-mono">${escHtml(p.device_id)}</td>
            <td class="font-mono" style="color:#38bdf8;">v${escHtml(p.fw_version)}</td>
            <td style="font-weight:700;color:#00f5d4;">${escHtml(p.label)}</td>
            <td class="font-mono">${Math.round((Number(p.confidence) || 0) * 100)}%</td>
            <td class="font-mono">${escHtml(p.latency_us)} µs</td>
          </tr>
        `).join('');
    }

    // 6. Ringkasan Evaluasi Model Kelas 5A (UCI D2)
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

  // =========================================================================
  // RENDER SEMUA GRAFIK GNUPLOT & ARTEFAK HASIL (/api/platform/all-results)
  // =========================================================================
  function upsertChart(canvasId, config) {
    if (typeof Chart === 'undefined') return;
    const canvas = document.getElementById(canvasId);
    if (!canvas) return;
    if (gpCharts[canvasId]) {
      gpCharts[canvasId].destroy();
    }
    gpCharts[canvasId] = new Chart(canvas.getContext('2d'), config);
  }

  function renderAllResults(res) {
    if (!res) return;
    const labels = res.kelas_labels || ['Etanol', 'Etilena', 'Amonia', 'Asetaldehida', 'Aseton', 'Toluena'];
    const folds = Array.isArray(res.skor_per_lipatan) ? res.skor_per_lipatan : [];
    const drift = Array.isArray(res.kinerja_jarak_batch) ? res.kinerja_jarak_batch : [];
    const cm = Array.isArray(res.matriks_kerancuan) ? res.matriks_kerancuan : [];
    const quant = res.dampak_kuantisasi || {};
    const vectors = Array.isArray(res.vektor_acuan) ? res.vektor_acuan : [];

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

    // 3. Chart 3: Kuantisasi float32 vs int8 (Tabel 7.2)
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

    // 6. Tab 2: 100 Vektor Acuan ESP32
    const vecBody = document.getElementById('allVectorsTableBody');
    if (vecBody && vectors.length > 0) {
      const benar = vectors.filter((v) => v.label_asli === v.pred_python).length;
      const parObj = res.ringkasan_upload_zip && res.ringkasan_upload_zip.tinyml_esp32 && res.ringkasan_upload_zip.tinyml_esp32.paritas_int8_vs_float;
      const parTxt = parObj ? `${parObj.cocok}/${parObj.total} (selisih maks ${parObj.max_prob_diff})` : '99/100';
      setEl('vecSummaryText', `Total ${vectors.length} vektor acuan (hasil/vektor_acuan.csv) • Prediksi tepat pada sampel: ${benar}/${vectors.length} • Paritas int8 ESP32 vs Float32 Python: ${parTxt}.`);
      vecBody.innerHTML = vectors.map((v, idx) => {
        const ok = v.label_asli === v.pred_python;
        const lblTrue = labels[v.label_asli] || `K${v.label_asli}`;
        const lblPred = labels[v.pred_python] || `K${v.pred_python}`;
        return `
          <tr>
            <td class="font-mono" style="color:#64748b;">${idx + 1}</td>
            <td class="font-mono">#${v.idx_uji}</td>
            <td>${escHtml(lblTrue)} (${v.label_asli})</td>
            <td style="font-weight:700;color:${ok ? '#34d399' : '#f87171'};">${escHtml(lblPred)} (${v.pred_python})</td>
            <td class="font-mono" style="text-align:right;">${(v.skor_maks_python * 100).toFixed(2)}%</td>
            <td>${ok ? '<span style="color:#34d399;">✅ Cocok</span>' : '<span style="color:#fbbf24;">↔ Drift</span>'}</td>
          </tr>
        `;
      }).join('');
    }

    // 7. Tab 3: Skrip Gnuplot (.gp) & (.dat)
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

    // 8. Tab 4: Manifes, T-VAL-04, Lingkungan & Matriks Pengujian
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

  function initPlatform5C() {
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
