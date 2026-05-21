import os
import time
import json
import sqlite3
import subprocess
import warnings
import base64
import numpy as np
import board
import busio
import dht11
import RPi.GPIO as GPIO
from gpiozero import Servo, DistanceSensor
from gpiozero.pins.pigpio import PiGPIOFactory
import adafruit_ads1x15.ads1115 as ADS
from adafruit_ads1x15.analog_in import AnalogIn
from PIL import Image
import tensorflow as tf
from sx1278 import SX1278

warnings.filterwarnings("ignore", message="no echo received")
warnings.filterwarnings("ignore", category=UserWarning, module="tensorflow")

# --- CONFIGURATION ---
BASE_DIR = "/opt/cubelite"
PIN_DHT = 4
PIN_IR = 17       
PIN_GAS_DO = 22   
PIN_PIR = 27
PIN_SERVO = 18
PIN_US_TRIG = 23
PIN_US_ECHO = 24

CNN_MODEL_PATH = os.path.join(BASE_DIR, "sky_cnn.tflite")
LSTM_MODEL_PATH = os.path.join(BASE_DIR, "weather_lstm.tflite")
DB_PATH = os.path.join(BASE_DIR, "satellite_onboard.db")
IMG_PATH = os.path.join(BASE_DIR, "latest_capture.jpg")

CNN_LABELS = ["Clear", "Partly Cloudy", "Cloudy", "Overcast", "Rainy"] 
LSTM_LABELS = ["Clear", "Partly Cloudy", "Cloudy", "Overcast", "Rainy"]

# --- GLOBAL SYSTEM SENSOR STATES ---
ACTIVE_SENSORS = {
    "DHT": True, "GAS": True, "PIR": True, 
    "RADAR": True, "LORA": True, "CAMERA": True
}

# --- HARDWARE INIT ---
print("\n[SYSTEM] Initializing CDHS Hardware Core...", flush=True)
GPIO.setmode(GPIO.BCM)
GPIO.setwarnings(False)
GPIO.setup(PIN_PIR, GPIO.IN)
GPIO.setup(PIN_IR, GPIO.IN)      
GPIO.setup(PIN_GAS_DO, GPIO.IN)  

dht = dht11.DHT11(pin=PIN_DHT)
factory = PiGPIOFactory()
servo = Servo(PIN_SERVO, pin_factory=factory)
us = DistanceSensor(echo=PIN_US_ECHO, trigger=PIN_US_TRIG, max_distance=4, pin_factory=factory)

i2c = busio.I2C(board.SCL, board.SDA)
ads = ADS.ADS1115(i2c)
mq2 = AnalogIn(ads, 0)
mq4 = AnalogIn(ads, 1)
mq135 = AnalogIn(ads, 2)
batt = AnalogIn(ads, 3)

lora = SX1278(sf=7, bw=500_000)
lora.begin()

conn = sqlite3.connect(DB_PATH)
conn.execute("""
    CREATE TABLE IF NOT EXISTS local_telemetry (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
        temperature REAL, humidity REAL, mq2 REAL, ch4 REAL, co2 REAL,
        battery REAL, pir INTEGER, ir INTEGER, gas_do INTEGER, radar REAL
    )
""")
conn.commit()

# --- AI INFERENCE CORE ---
print("[SYSTEM] Engaging AI Inference Engines...", flush=True)
try:
    cnn_interpreter = tf.lite.Interpreter(model_path=CNN_MODEL_PATH)
    cnn_interpreter.allocate_tensors()
    cnn_input = cnn_interpreter.get_input_details()
    cnn_output = cnn_interpreter.get_output_details()
    print("  --> [OK] CNN Visual Engine Online", flush=True)
except Exception as e:
    print(f"  --> [FAIL] CNN Init: {e}", flush=True)
    cnn_interpreter = None

try:
    lstm_interpreter = tf.lite.Interpreter(model_path=LSTM_MODEL_PATH)
    lstm_interpreter.allocate_tensors()
    lstm_input = lstm_interpreter.get_input_details()
    lstm_output = lstm_interpreter.get_output_details()
    print("  --> [OK] LSTM Telemetry Engine Online", flush=True)
except Exception as e:
    print(f"  --> [FAIL] LSTM Init: {e}", flush=True)
    lstm_interpreter = None

def sweep_radar():
    if not ACTIVE_SENSORS["RADAR"]:
        return 0.0
    closest = 400.0
    for angle in [0, 90, 180]:
        servo.value = (angle / 180.0) * 2.0 - 1.0
        time.sleep(0.2)
        dist = us.distance
        if dist is not None and (dist * 100) < closest: 
            closest = dist * 100
    servo.value = 0
    return round(closest, 1)

def run_multi_modal_ai():
    cnn_label, cnn_conf = "CNN Muted/Error", 0.0
    if cnn_interpreter and ACTIVE_SENSORS["CAMERA"]:
        try:
            subprocess.run(["fswebcam", "-r", "128x128", "--no-banner", IMG_PATH], capture_output=True)
            img = Image.open(IMG_PATH).convert('RGB').resize((128, 128))
            
            # MobileNetV2 requires float scale normalization within native [-1, 1] bounds
            input_data_cnn = (np.array(img, dtype=np.float32) / 127.5) - 1.0
            input_data_cnn = np.expand_dims(input_data_cnn, axis=0)
            
            cnn_interpreter.set_tensor(cnn_input[0]['index'], input_data_cnn)
            cnn_interpreter.invoke()
            cnn_out = cnn_interpreter.get_tensor(cnn_output[0]['index'])[0]
            cnn_best = np.argmax(cnn_out)
            cnn_label = CNN_LABELS[cnn_best] if cnn_best < len(CNN_LABELS) else "Unknown"
            cnn_conf = round(float(cnn_out[cnn_best]), 2)
        except Exception as e: 
            print(f"[!] CNN Inference Error: {e}", flush=True)
    
    lstm_label, lstm_conf = "LSTM Unsupported", 0.0
    if lstm_interpreter:
        try:
            cursor = conn.cursor()
            cursor.execute("SELECT temperature, humidity, co2, ch4, mq2, co2 FROM local_telemetry ORDER BY id DESC LIMIT 12")
            rows = cursor.fetchall()
            
            if len(rows) < 12: 
                lstm_label = "Insufficient Data"
            else:
                sequence = np.array(rows[::-1], dtype=np.float32)
                m = sequence.mean(0)
                s = sequence.std(0) + 1e-8
                sequence = (sequence - m) / s
                
                input_data_lstm = np.expand_dims(sequence, axis=0)
                lstm_interpreter.set_tensor(lstm_input[0]['index'], input_data_lstm)
                lstm_interpreter.invoke()
                lstm_out = lstm_interpreter.get_tensor(lstm_output[0]['index'])[0]
                lstm_best = np.argmax(lstm_out)
                lstm_label = LSTM_LABELS[lstm_best] if lstm_best < len(LSTM_LABELS) else "Unknown"
                lstm_conf = round(float(lstm_out[lstm_best]), 2)
        except Exception as e: 
            print(f"[!] LSTM Inference Error: {e}", flush=True)

    return cnn_label, cnn_conf, lstm_label, lstm_conf

print("[SYSTEM] Acquiring Real DHT11 Baseline...", flush=True)
last_good_temp, last_good_hum = 24.0, 45.0
while True:
    res = dht.read()
    if res.is_valid():
        last_good_temp, last_good_hum = res.temperature, res.humidity
        print(f"  --> [OK] Baseline Locked: {last_good_temp}°C | {last_good_hum}% Hum", flush=True)
        break
    time.sleep(0.5) 

print("\n=======================================================")
print(" 🛰️  CUBESAT CDHS ACTIVE & TRANSMITTING")
print("=======================================================\n", flush=True)

last_tx_time = time.time()

while True:
    try:
        # Check for uplink commands from Ground Control (with errors='ignore' for static)
        raw_cmd = lora.recv(timeout=100)
        if raw_cmd:
            try:
                cmd_data = json.loads(raw_cmd.decode('utf-8', errors='ignore').strip('\x00'))
                target_cmd = cmd_data.get("cmd", "")
                
                if target_cmd == "REQUEST_AI_PREDICTION":
                    print("\n[>>] CMD RECV: Run Model Suite", flush=True)
                    cnn_lbl, cnn_cf, lstm_lbl, lstm_cf = run_multi_modal_ai()
                    pred_payload = {"type": "PRED", "cnn_lbl": cnn_lbl, "cnn_cf": cnn_cf, "lstm_lbl": lstm_lbl, "lstm_cf": lstm_cf}
                    lora.send(json.dumps(pred_payload).encode('utf-8'))
                    continue

                elif target_cmd == "CAPTURE_IMAGE":
                    print("\n[>>] CMD RECV: Capturing Payload Image & Splitting Stream...", flush=True)
                    if ACTIVE_SENSORS["CAMERA"]:
                        subprocess.run(["fswebcam", "-r", "320x240", "--no-banner", IMG_PATH], capture_output=True)
                        if os.path.exists(IMG_PATH):
                            with open(IMG_PATH, "rb") as f:
                                b64_string = base64.b64encode(f.read()).decode('utf-8')
                            
                            # Stay well under the 255-byte MTU limit
                            chunk_size = 130  
                            packet_chunks = [b64_string[i:i+chunk_size] for i in range(0, len(b64_string), chunk_size)]
                            total = len(packet_chunks)
                            session_id = str(int(time.time()))
                            
                            for index, chunk in enumerate(packet_chunks):
                                img_pkt = {"type": "IMG_PKT", "id": session_id, "nr": index, "tot": total, "pay": chunk}
                                lora.send(json.dumps(img_pkt).encode('utf-8'))
                                time.sleep(0.12)
                            print(f"[<<] Downlink Finished: Sent {total} data fragments.", flush=True)
                            
                            # Let the radio cool down and clear airwaves to prevent collisions
                            time.sleep(2.0)
                    continue

                # --- SENSOR DEPLOYMENT MASKS ---
                elif target_cmd == "SENSORS_ON":
                    for k in ACTIVE_SENSORS: ACTIVE_SENSORS[k] = True
                elif target_cmd == "SENSORS_OFF":
                    for k in ACTIVE_SENSORS: ACTIVE_SENSORS[k] = False
                elif target_cmd.startswith("SENSOR_ON_"):
                    s_name = target_cmd.replace("SENSOR_ON_", "")
                    if s_name in ACTIVE_SENSORS: ACTIVE_SENSORS[s_name] = True
                elif target_cmd.startswith("SENSOR_OFF_"):
                    s_name = target_cmd.replace("SENSOR_OFF_", "")
                    if s_name in ACTIVE_SENSORS: ACTIVE_SENSORS[s_name] = False
                    
            except Exception as e:
                pass # Ignore JSON decode errors from stray radio static

        # Periodic Telemetry Downlink Loop
        if time.time() - last_tx_time >= 4:
            battery_v = round(batt.voltage * 2.0, 2)
            
            # --- POWER MANAGEMENT AUTOMATION LOGIC ---
            if battery_v < 6.8:  # Critical voltage for a 2S LiPo system
                ACTIVE_SENSORS["CAMERA"] = False
                ACTIVE_SENSORS["RADAR"] = False
                print(f"[POWER ALERT] Voltage at {battery_v}V - High loads shed automatically.", flush=True)

            temp, hum = last_good_temp, last_good_hum
            if ACTIVE_SENSORS["DHT"]:
                res = dht.read()
                if res.is_valid():
                    temp, hum = res.temperature, res.humidity
                    last_good_temp, last_good_hum = temp, hum

            mq2_ppm, ch4_ppm, co2_ppm = 0.0, 0.0, 0.0
            if ACTIVE_SENSORS["GAS"]:
                mq2_ppm = round((max(mq2.voltage, 0) / 3.3) * 1000, 1)
                ch4_ppm = round((max(mq4.voltage, 0) / 3.3) * 1000, 1)
                co2_ppm = round((max(mq135.voltage, 0) / 3.3) * 1000, 1)

            motion = int(bool(GPIO.input(PIN_PIR))) if ACTIVE_SENSORS["PIR"] else 0
            ir_detect = (1 if GPIO.input(PIN_IR) == GPIO.LOW else 0) if ACTIVE_SENSORS["PIR"] else 0
            gas_detect = (1 if GPIO.input(PIN_GAS_DO) == GPIO.HIGH else 0) if ACTIVE_SENSORS["GAS"] else 0
            radar_dist = sweep_radar() if (motion and ACTIVE_SENSORS["RADAR"]) else 0.0

            conn.execute("""INSERT INTO local_telemetry (temperature, humidity, mq2, ch4, co2, battery, pir, ir, gas_do, radar) 
                            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""", 
                            (temp, hum, mq2_ppm, ch4_ppm, co2_ppm, battery_v, motion, ir_detect, gas_detect, radar_dist))
            conn.execute("DELETE FROM local_telemetry WHERE id NOT IN (SELECT id FROM local_telemetry ORDER BY id DESC LIMIT 50)")
            conn.commit()

            payload = {
                "type": "TEL", "tmp": temp, "hum": hum, 
                "mq2": mq2_ppm, "ch4": ch4_ppm, "co2": co2_ppm, 
                "bat": battery_v, "pir": motion, "ir": ir_detect, 
                "gdo": gas_detect, "rad": radar_dist
            }
            lora.send(json.dumps(payload).encode('utf-8'))
            
            print(f"[{time.strftime('%H:%M:%S')}] TX DOWNLINK SUCCESS")
            print(f" ├─ ENV: {temp}°C | {hum}% Hum")
            print(f" ├─ GAS: MQ2: {mq2_ppm} | CH4: {ch4_ppm} | CO2: {co2_ppm}")
            print(f" └─ SYS: Bat: {battery_v}V | PIR: {motion} | IR: {ir_detect} | RAD: {radar_dist}cm\n", flush=True)
            
            last_tx_time = time.time()

    except Exception as e:
        print(f"[!] System Warning: {e}", flush=True)
        time.sleep(1)
