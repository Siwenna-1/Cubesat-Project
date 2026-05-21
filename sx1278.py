"""
sx1278.py – High-Speed V3 Wrapper
=================================
"""
from LoRaRF import SX127x
import time

class SX1278:
    def __init__(self, freq=433.0, bw=125_000, sf=10, cr=5, preamble=8, power=17,
                 reset_pin=25, spi_bus=0, spi_cs=0):
        self._freq = int(freq * 1_000_000)
        self._bw = bw
        self._sf = sf
        self._cr = cr
        self._preamble = preamble
        self._power = power
        self._lora = SX127x()
        self.last_rssi = None
        self.last_snr = None
        self._reset = reset_pin
        self._spi_bus = spi_bus
        self._spi_cs = spi_cs

    def begin(self):
        if not self._lora.begin(self._spi_bus, self._spi_cs, self._reset, -1):
            raise RuntimeError("SX1278 begin() failed. Check SPI & Pins.")
        self._lora.setFrequency(self._freq)
        self._lora.setSpreadingFactor(self._sf)
        self._lora.setBandwidth(self._bw)
        self._lora.setCodeRate(self._cr)
        self._lora.setPreambleLength(self._preamble)
        self._lora.setTxPower(self._power, self._lora.TX_POWER_PA_BOOST)
        self._lora.setCrcEnable(True)

    def send(self, data: bytes) -> bool:
        try:
            self._lora.beginPacket()
            self._lora.write(list(data), len(data))
            self._lora.endPacket()
            self._lora.wait(1000)
            return True
        except Exception as e:
            print(f"[LoRa] TX error: {e}")
            return False

    def recv(self, timeout: int = 300) -> bytes | None:
        self.last_rssi = None
        self.last_snr = None
        try:
            self._lora.request()
            if not self._lora.wait(timeout):
                return None
            length = self._lora.available()
            if length <= 0:
                return None
            data = bytes([self._lora.read() for _ in range(length)])
            for attr, field in (("packetRssi", "last_rssi"), ("packetSnr", "last_snr")):
                if hasattr(self._lora, attr):
                    try:
                        setattr(self, field, float(getattr(self._lora, attr)()))
                    except Exception:
                        pass
            return data
        except Exception:
            return None
