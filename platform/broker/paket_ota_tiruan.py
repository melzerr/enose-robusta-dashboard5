#!/usr/bin/env python3
"""
platform/broker/paket_ota_tiruan.py — Pembangkit Paket OTA Tiruan (Milestone M2)
Menghasilkan biner dummy deterministik 8 KB + manifes contoh sesuai Lampiran B.1
agar Kelas 5A dapat menguji klien OTA sebelum server penuh siap.
"""

import argparse
import hashlib
import json
import math
from datetime import datetime, timezone
from pathlib import Path


def buat_paket_tiruan(out_dir: Path, size_bytes: int = 8192, chunk_size: int = 1024) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    # Pola biner deterministik (identik setiap kali dijalankan)
    raw = bytes((i * 37 + 13) % 256 for i in range(size_bytes))
    bin_path = out_dir / "firmware_tiruan_v1.0.1.bin"
    bin_path.write_bytes(raw)

    digest = hashlib.sha256(raw).hexdigest()
    (out_dir / "firmware_tiruan_v1.0.1.bin.sha256").write_text(
        f"{digest}  {bin_path.name}\n", encoding="utf-8"
    )

    manifest = {
        "schema_version": "1.0",
        "campaign_id": "ota-tiruan-m2-01",
        "device_id": "g01-b01",
        "ts": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "fw_version": "1.0.1-tiruan",
        "fw_version_code": 101,
        "fw_sha256": digest,
        "fw_size_byte": len(raw),
        "chunk_size_byte": chunk_size,
        "chunk_count": math.ceil(len(raw) / chunk_size),
        "chunk_encoding": "base64",
        "min_fw_version_code": 100,
        "allow_downgrade": False,
        "timeout_unduh_s": 120,
        "timeout_self_test_s": 45,
        "catatan": "Paket OTA tiruan deterministik 8 KB untuk uji klien OTA Milestone M2 (sintetis).",
    }
    m_path = out_dir / "manifes_ota_tiruan.json"
    m_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"[OTA TIRUAN M2] Dibangkitkan: {bin_path} ({len(raw)} B, SHA-256={digest[:16]}...) & {m_path}")
    return manifest


def main():
    p = argparse.ArgumentParser(description="Bangkitkan paket OTA tiruan deterministik 8 KB (M2)")
    p.add_argument("--out-dir", default="platform/broker/ota_tiruan")
    args = p.parse_args()
    buat_paket_tiruan(Path(args.out_dir))


if __name__ == "__main__":
    main()
