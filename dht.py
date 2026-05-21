import time
import RPi.GPIO as GPIO
import dht11

# Initialize GPIO
GPIO.setwarnings(False)
GPIO.setmode(GPIO.BCM)

# DHT11 is on GPIO 4
PIN_DHT = 4
dht_sensor = dht11.DHT11(pin=PIN_DHT)

print("🌡️ Starting DHT11 Test on GPIO 4...")
print("Press CTRL+C to exit.\n")

try:
    while True:
        result = dht_sensor.read()
        if result.is_valid():
            print(f"✅ Success! Temp: {result.temperature}°C | Hum: {result.humidity}%")
        else:
            # Error code 1 usually means missing data (wiring issue), 2 means CRC error (noisy wire)
            print(f"❌ Failed to read (Error Code: {result.error_code}). Retrying in 2 seconds...")
        time.sleep(2)
except KeyboardInterrupt:
    print("\nTest stopped.")
finally:
    GPIO.cleanup()
