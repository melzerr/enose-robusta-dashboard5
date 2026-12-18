# ==============================================================================
# MULTI-STAGE DOCKERFILE FOR AZURE CLOUD DEPLOYMENT
# Target: Azure Container Apps / Azure App Service (Linux)
# ==============================================================================

# Stage 1: Build binary menggunakan Rust compiler resmi
FROM rust:1.80-slim as builder
WORKDIR /app

# Salin manifest dan kode sumber
COPY Cargo.toml ./
COPY src ./src

# Compile binary release yang dioptimasi
RUN cargo build --release

# Stage 2: Minimal runtime image (Ukuran sangat kecil ~25 MB, hemat biaya Azure)
FROM debian:bookworm-slim
WORKDIR /app

# Pasang sertifikat SSL untuk koneksi HTTPS & TLS MQTT ke Azure
RUN apt-get update && apt-get install -y --no-install-recommends \
    ca-certificates \
    && rm -rf /var/lib/apt/lists/*

# Salin binary yang sudah jadi dari builder
COPY --from=builder /app/target/release/enose-backend /app/enose-backend

# Expose port server
EXPOSE 3000

# Jalankan server Rust
CMD ["/app/enose-backend"]
