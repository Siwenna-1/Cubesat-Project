import RPi.GPIO as GPIO
import time

# Hardware Pin Configuration
PIN_TRIG = 23
PIN_ECHO = 24

print("--- RAW ULTRASONIC HARDWARE DIAGNOSTIC ---")
print("Initializing GPIO pins...")

# Set up the GPIO board
GPIO.setmode(GPIO.BCM)
GPIO.setwarnings(False)
GPIO.setup(PIN_TRIG, GPIO.OUT)
GPIO.setup(PIN_ECHO, GPIO.IN)

# Ensure trigger is low to start
GPIO.output(PIN_TRIG, False)
print("Allowing sensor capacitor to settle (2 seconds)...")
time.sleep(2)

print("Starting rapid-fire ping (Press CTRL+C to stop)...")

try:
    while True:
        # 1. Fire the 10-microsecond trigger pulse
        GPIO.output(PIN_TRIG, True)
        time.sleep(0.00001)
        GPIO.output(PIN_TRIG, False)

        pulse_start = time.time()
        timeout_start = time.time()

        # 2. Wait for the ECHO pin to go HIGH (Start of the ping)
        while GPIO.input(PIN_ECHO) == 0:
            pulse_start = time.time()
            # If it takes more than 0.1s to go high, the wiring is dead
            if pulse_start - timeout_start > 0.1:
                break 

        pulse_end = time.time()
        timeout_end = time.time()

        # 3. Wait for the ECHO pin to go LOW (End of the ping)
        while GPIO.input(PIN_ECHO) == 1:
            pulse_end = time.time()
            # If it stays high for more than 0.1s, the sensor missed the return bounce
            if pulse_end - timeout_end > 0.1:
                break 

        # 4. Calculate the distance
        pulse_duration = pulse_end - pulse_start
        distance_cm = (pulse_duration * 34300) / 2

        # 5. Output the results
        if pulse_duration >= 0.1:
            print("[!] TIMEOUT: Hardware failed to return an echo.")
        elif distance_cm > 400 or distance_cm < 2:
            print(f"[?] OUT OF BOUNDS: {distance_cm:.1f} cm (Ghost echo or sensor fault)")
        else:
            print(f"[OK] Distance: {distance_cm:.1f} cm")

        # Wait 100ms before firing the next ping (10Hz)
        time.sleep(0.1)

except KeyboardInterrupt:
    print("\nDiagnostic stopped by user.")
finally:
    GPIO.cleanup()
