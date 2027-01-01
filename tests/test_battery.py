import pytest

from buddyguard.battery import (
    Battery,
    Ina219Sensor,
    MockSensor,
    Reading,
    level_from_voltage,
    make_sensor,
)
from buddyguard.config import Config


class Clock:
    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now


class FakeBus:
    """Renvoie des registres INA219 fixés à l'avance."""

    def __init__(self, registers):
        self.registers = registers
        self.written = []

    def read_i2c_block_data(self, address, register, length):
        value = self.registers[register]
        return [value >> 8, value & 0xFF]

    def write_i2c_block_data(self, address, register, data):
        self.written.append((register, data))

    def close(self):
        pass


class Broken:
    def read(self):
        raise OSError("bus muet")

    def close(self):
        pass


def test_level_from_voltage():
    assert level_from_voltage(9.0) == 0.0
    assert level_from_voltage(15.0) == 1.0
    assert level_from_voltage(13.05) == pytest.approx(0.50)
    assert level_from_voltage(12.4) == pytest.approx(0.15)


def test_ina219_decodes_registers():
    # 12,8 V : 3200 pas de 4 mV, décalés de trois bits. 6 mV sur 10 mohms : 0,6 A.
    sensor = Ina219Sensor(FakeBus({0x02: 3200 << 3, 0x01: 600}), 0x40, 0.01)
    reading = sensor.read()
    assert reading.volts == pytest.approx(12.8)
    assert reading.amps == pytest.approx(0.6)


def test_ina219_negative_current_and_invert():
    registers = {0x02: 3500 << 3, 0x01: 0x10000 - 2000}  # -20 mV : 2 A entrants
    assert Ina219Sensor(FakeBus(registers), 0x40, 0.01).read().amps == pytest.approx(-2.0)
    assert Ina219Sensor(FakeBus(registers), 0x40, 0.01, invert=True).read().amps == pytest.approx(2.0)


def test_level_follows_current():
    clock, sensor = Clock(), MockSensor(volts=13.05, amps=1.0)
    battery = Battery(sensor, capacity_ah=4.0, clock=clock)
    battery.poll()
    assert battery.snapshot()["percent"] == 50
    for _ in range(3600):  # une heure à 1 A sur 4 Ah : un quart de la capacité
        clock.now += 1
        battery.poll()
    snapshot = battery.snapshot()
    assert snapshot["percent"] == 25
    assert snapshot["charging"] is False
    assert snapshot["minutesLeft"] == 60


def test_charging_then_full():
    clock, sensor = Clock(), MockSensor(volts=13.0, amps=-2.0)
    battery = Battery(sensor, capacity_ah=4.0, clock=clock)
    battery.poll()
    clock.now += 5
    battery.poll()
    snapshot = battery.snapshot()
    assert snapshot["charging"] is True and snapshot["low"] is False
    assert snapshot["minutesLeft"] is None
    sensor.volts, sensor.amps = 14.4, -0.1  # tension haute, courant retombé
    clock.now += 5
    battery.poll()
    assert battery.snapshot()["percent"] == 100


def test_low_and_critical():
    battery = Battery(MockSensor(volts=12.4, amps=0.5), capacity_ah=4.0, clock=Clock())
    battery.poll()
    snapshot = battery.snapshot()
    assert snapshot["low"] is True and snapshot["critical"] is False
    battery = Battery(MockSensor(volts=10.5, amps=0.5), capacity_ah=4.0, clock=Clock())
    battery.poll()
    assert battery.snapshot()["critical"] is True


def test_long_gap_is_not_counted():
    clock, sensor = Clock(), MockSensor(volts=13.05, amps=2.0)
    battery = Battery(sensor, capacity_ah=4.0, clock=clock)
    battery.poll()
    clock.now += 3600
    battery.poll()
    assert battery.snapshot()["percent"] == 50


def test_nothing_shown_without_reliable_reading():
    assert Battery(Broken(), 4.0).snapshot() is None

    class Flaky(MockSensor):
        fail = False

        def read(self):
            if self.fail:
                raise OSError("bus muet")
            return super().read()

    sensor = Flaky()
    battery = Battery(sensor, 4.0, clock=Clock())
    battery.poll()
    assert battery.snapshot() is not None
    sensor.fail = True
    battery.poll()
    battery.poll()
    assert battery.snapshot() is not None  # deux ratés : on garde la dernière mesure
    battery.poll()
    assert battery.snapshot() is None
    sensor.fail = False
    battery.poll()
    assert battery.snapshot() is not None


def test_make_sensor():
    assert make_sensor(Config(battery="none")) is None
    assert isinstance(make_sensor(Config(battery="mock")), MockSensor)
    assert make_sensor(Config(battery="auto", battery_bus=99)) is None  # pas de bus ici
    with pytest.raises(ValueError):
        make_sensor(Config(battery="autre"))
    with pytest.raises(Exception):
        make_sensor(Config(battery="ina219", battery_bus=99))


def test_open_finds_the_module_address(monkeypatch):
    import sys
    import types

    class Bus(FakeBus):
        def __init__(self, number):
            super().__init__({0x02: 3200 << 3, 0x01: 0})

        def _check(self, address):
            if address != 0x45:
                raise OSError("personne à cette adresse")

        def read_i2c_block_data(self, address, register, length):
            self._check(address)
            return super().read_i2c_block_data(address, register, length)

        def write_i2c_block_data(self, address, register, data):
            self._check(address)

    monkeypatch.setitem(sys.modules, "smbus2", types.SimpleNamespace(SMBus=Bus))
    sensor = Ina219Sensor.open(Config())
    assert sensor._address == 0x45
    assert sensor.read().volts == pytest.approx(12.8)
    with pytest.raises(OSError):
        Ina219Sensor.open(Config(battery_address=0x40))
