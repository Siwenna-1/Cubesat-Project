import time
from gpiozero import Servo
from gpiozero.pins.pigpio import PiGPIOFactory

# Your satellite uses GPIO 18 for the servo motor
PIN_SERVO = 18

print("=======================================================")
print(" ⚙️  SERVO MOTOR MECHANICAL RANGE TEST")
print("=======================================================")
print(f" Initializing PWM signal via pigpio on GPIO {PIN_SERVO}...")

try:
    # Use pigpio factory for hardware-timed, jitter-free PWM signals
    factory = PiGPIOFactory()
    servo = Servo(PIN_SERVO, pin_factory=factory)
    
    print(" ✅ Initialization successful!")
    print(" Running continuous sweep loop.")
    print(" Press CTRL+C to stop the test and center the motor.\n")

    while True:
        print(f"[{time.strftime('%H:%M:%S')}] ⏪ Moving to MINIMUM position (0° / value: -1.0)")
        servo.min()
        time.sleep(1.5)

        print(f"[{time.strftime('%H:%M:%S')}] ⏺️  Moving to MID-POINT position (90° / value: 0.0)")
        servo.mid()
        time.sleep(1.5)

        print(f"[{time.strftime('%H:%M:%S')}] ⏩ Moving to MAXIMUM position (180° / value: 1.0)")
        servo.max()
        time.sleep(1.5)

        print(f"[{time.strftime('%H:%M:%S')}] ⏺️  Returning to MID-POINT position (90° / value: 0.0)")
        servo.mid()
        time.sleep(1.5)
        
        print("-" * 55)

except KeyboardInterrupt:
    print("\n[SYSTEM] Test stopped by operator.")
except Exception as e:
    print(f"\n❌ Execution Error: {e}")
    print("Ensure the pigpio daemon is running by executing: sudo pigpiod")
finally:
    # Center the servo safely before closing the program
    try:
        print(" [CLEANUP] Centering servo axis to home position...")
        servo.value = 0
        time.sleep(0.5)
        servo.close()
    except:
        pass
    print(" [CLEANUP] PWM hardware channels released.")
