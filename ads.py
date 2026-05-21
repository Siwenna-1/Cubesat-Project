import time
import board
import busio
import adafruit_ads1x15.ads1115 as ADS
from adafruit_ads1x15.analog_in import AnalogIn

print("⚡ Starting ADS1115 I2C Test...")

try:
    # Initialize the I2C bus and ADS object
    i2c = busio.I2C(board.SCL, board.SDA)
    ads = ADS.ADS1115(i2c)

    # Define the 4 analog channels
    chan0 = AnalogIn(ads, 0) # MQ2
    chan1 = AnalogIn(ads, 1) # MQ4
    chan2 = AnalogIn(ads, 2) # MQ135
    chan3 = AnalogIn(ads, 3) # Battery

    print("✅ ADS1115 Found! Reading voltages...\n")
    print("Press CTRL+C to exit.")

    while True:
        print(f"A0 (MQ2)  : {chan0.voltage:>5.2f} V | Raw Val: {chan0.value}")
        print(f"A1 (MQ4)  : {chan1.voltage:>5.2f} V | Raw Val: {chan1.value}")
        print(f"A2 (MQ135): {chan2.voltage:>5.2f} V | Raw Val: {chan2.value}")
        print(f"A3 (BATT) : {chan3.voltage:>5.2f} V | Raw Val: {chan3.value}")
        print("-" * 40)
        time.sleep(1.5)

except Exception as e:
    print(f"\n❌ Hardware Error: {e}")
    print("Check your 3.3V, GND, SDA, and SCL wiring.")
except KeyboardInterrupt:
    print("\nTest stopped.")
