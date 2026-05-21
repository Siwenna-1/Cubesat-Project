import time
import RPi.GPIO as GPIO

# Use BCM pin numbering mapping
GPIO.setmode(GPIO.BCM)
GPIO.setwarnings(False)

# Your satellite is wired to GPIO 27 for the PIR sensor
PIN_PIR = 27
GPIO.setup(PIN_PIR, GPIO.IN)

print("=======================================================")
print(" 👁️  PIR MOTION SENSOR UNIT TEST")
print("=======================================================")
print(f" Monitoring GPIO pin {PIN_PIR} for digital voltage changes.")
print(" Wave your hand in front of the sensor to test it.")
print(" Press CTRL+C to stop the test.\n")

try:
    # Small buffer to prevent duplicate log spamming
    last_state = -1
    
    while True:
        # Read the direct digital state of the pin
        current_state = GPIO.input(PIN_PIR)
        
        if current_state != last_state:
            if current_state == GPIO.HIGH:
                print(f"[{time.strftime('%H:%M:%S')}] 🚨 MOTION DETECTED! (Pin state: HIGH / 1)")
            else:
                print(f"[{time.strftime('%H:%M:%S')}] ✅ AREA CLEAR       (Pin state: LOW / 0)")
            
            # Update history state tracker
            last_state = current_state
            
        # Poll at 10Hz to catch rapid hardware updates
        time.sleep(0.1)

except KeyboardInterrupt:
    print("\n[SYSTEM] PIR unit test terminated by operator.")
finally:
    # Clean up the GPIO pins so they are ready for the main script again
    GPIO.cleanup()
    print(" [CLEANUP] GPIO pins reset to defaults.")
