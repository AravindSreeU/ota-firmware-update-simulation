import glob
import hashlib
import json
import ssl
import time
import requests
import paho.mqtt.client as mqtt

ENDPOINT = "a3kimhu0ridh76-ats.iot.ap-south-1.amazonaws.com"
THING_NAME = "virtual-ota-device-01"
SHADOW_NAME = "firmware-shadow"
LAMBDA_URL = "https://ynifzvr32mt4tmcppxppyqdlze0xrxgc.lambda-url.ap-south-1.on.aws/"

TOPIC_UPDATE = f"$aws/things/{THING_NAME}/shadow/name/{SHADOW_NAME}/update"
TOPIC_DELTA = f"$aws/things/{THING_NAME}/shadow/name/{SHADOW_NAME}/update/delta"

CA_PATH = "certs/AmazonRootCA1.pem"
CERT_PATH = glob.glob("certs/*-certificate.pem.crt")[0]
KEY_PATH = glob.glob("certs/*-private.pem.key")[0]

current_version = "1.0"

def perform_ota(client, target_version, expected_sha256):
    global current_version
    print(f"[OTA] Requesting pre-signed URL for v{target_version} from Lambda...")
    res = requests.get(LAMBDA_URL, params={"version": target_version}, timeout=15)
    res.raise_for_status()
    download_url = res.json()["url"]

    print("[OTA] Downloading firmware from S3...")
    fw_data = requests.get(download_url, timeout=15).content

    if expected_sha256:
        actual_sha256 = hashlib.sha256(fw_data).hexdigest()
        print(f"[VERIFY] Expected SHA-256: {expected_sha256}")
        print(f"[VERIFY] Actual SHA-256:   {actual_sha256}")
        if actual_sha256 != expected_sha256.strip().lower():
            print("[ERROR] SHA-256 mismatch! Aborting installation to protect device.\n")
            return
        print("[VERIFY] Checksum matched! Firmware integrity verified.")

    local_file = f"installed_firmware_v{target_version}.bin"
    with open(local_file, "wb") as f:
        f.write(fw_data)

    print(f"[OTA] Installing {local_file} ({len(fw_data)} bytes)...")
    time.sleep(2)
    current_version = target_version

    reported = {"version": current_version}
    if expected_sha256:
        reported["sha256"] = expected_sha256.strip().lower()

    client.publish(TOPIC_UPDATE, json.dumps({"state": {"reported": reported}}))
    print(f"[COMPLETE] Updated Shadow reported state to v{current_version}!\n")

def on_connect(client, userdata, flags, reason_code, properties):
    print(f"[CONNECTED] Connected to AWS IoT Core (code: {reason_code})")
    client.subscribe(TOPIC_DELTA)
    payload = json.dumps({"state": {"reported": {"version": current_version, "sha256": ""}}})
    client.publish(TOPIC_UPDATE, payload)
    print(f"[REPORTED] Published initial version: v{current_version}")

def on_message(client, userdata, msg):
    data = json.loads(msg.payload.decode())
    state = data.get("state", {})
    target_version = state.get("version") or current_version
    expected_sha256 = state.get("sha256")
    if target_version != current_version or expected_sha256:
        print(f"\nUpdate detected! Target: v{target_version}.")
        perform_ota(client, target_version, expected_sha256)

client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=THING_NAME)
client.tls_set(ca_certs=CA_PATH, certfile=CERT_PATH, keyfile=KEY_PATH, tls_version=ssl.PROTOCOL_TLSv1_2)
client.on_connect = on_connect
client.on_message = on_message

client.connect(ENDPOINT, 8883, keepalive=60)
client.loop_forever()
