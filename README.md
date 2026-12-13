# AWS IoT Core Over-The-Air (OTA) Firmware Update Simulation

A zero-hardware simulation of a secure, cloud-managed Over-The-Air (OTA) firmware update pipeline built on **AWS IoT Core**, **AWS S3**, and **AWS Lambda** (`ap-south-1`).

## Architecture & Workflow
1. **State Synchronization (MQTT + Named Shadow):** The Python client (`ota_client.py`) connects over TLS 1.2 (port `8883`) using X.509 device certificates, reports its current firmware (`v1.0`), and subscribes to the `$aws/things/virtual-ota-device-01/shadow/name/firmware-shadow/update/delta` topic.
2. **Pre-Signed Firmware Delivery (Lambda + S3):** Upon detecting a version delta (`v1.1`), the device queries an AWS Lambda Function URL (`ota-presigned-url-generator`), which generates a time-limited (300s) S3 pre-signed URL for the private `persevex-ota-firmware-aravind` bucket.
3. **Cryptographic Integrity Check (SHA-256):** Before installation, the client computes the local SHA-256 digest of the downloaded `.bin` payload and validates it against the expected checksum in the Device Shadow, aborting tampered or corrupted updates.
4. **Closure:** After simulated installation, the device publishes `"version": "1.1"` to the shadow's `reported` state, clearing the cloud delta.

## Setup & Execution
```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
# Place AmazonRootCA1.pem, device certificate (.crt), and private key (.key) inside certs/
python3 ota_client.py
