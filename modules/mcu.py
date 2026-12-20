"""STM32G0B1CBT6, Cortex SWD and front-panel indicators."""

PINS = [
    ("PC13", "SYS_PG"), ("PC14", "UP_ATT"), ("PC15", "MCU_USB_EN"),
    ("VBAT", "+3V3"), ("VREF+", "+3V3"), ("VDD/VDDA", "+3V3"),
    ("VSS/VSSA", "GND"), ("PF0", "A1_EN"), ("PF1", "A2_EN"),
    ("PF2/NRST", "MCU_NRST"),
    ("PA0", "PD1_VBUS_ADC"), ("PA1", "PD2_VBUS_ADC"),
    ("PA2", None), ("PA3", None),
    ("PA4", "PD1_VBUS_EN"), ("PA5", "PD2_VBUS_EN"),
    ("PA6", "LED_UP_N"), ("PA7", None),
    ("PB0", "PD1_SEL"), ("PB1", "PD2_SEL"),
    ("PB2", "PD1_FAULT_N"), ("PB10", "PD2_FAULT_N"),
    ("PB11", "LED_C1_N"), ("PB12", "LED_PD1_N"),
    ("PB13", "LED_C2_N"), ("PB14", "LED_PD2_N"),
    ("PB15/UCPD1_CC2", "PD1_CC2"), ("PA8/UCPD1_CC1", "PD1_CC1"),
    ("PA9/UCPD1_DBCC1", "DB1_CC1"), ("PC6", "LED_A1_N"),
    ("PC7", "LED_A2_N"), ("PA10/UCPD1_DBCC2", "DB1_CC2"),
    ("PA11", "MCU_D_N"), ("PA12", "MCU_D_P"), ("PA13", "SWDIO"), ("PA14/BOOT0", "SWCLK"),
    ("PA15", "PD1_SW"), ("PD0/UCPD2_CC1", "PD2_CC1"),
    ("PD1/UCPD2_DBCC1", "DB2_CC1"), ("PD2/UCPD2_CC2", "PD2_CC2"),
    ("PD3/UCPD2_DBCC2", "DB2_CC2"), ("PB3", "LED_POWER_N"),
    ("PB4", "LED_FAULT_N"), ("PB5", "PD2_SW"),
    ("PB6", "I2C_SCL"), ("PB7", "I2C_SDA"),
    ("PB8", "PD1_EN"), ("PB9", "PD2_EN"),
]

PIN_INFO = {
    "U301": {str(n): (name, "power_in" if 4 <= n <= 7 else "bidirectional")
             for n, (name, _) in enumerate(PINS, 1)},
    "J301": {str(n): (name, "passive") for n, name in enumerate(
        "VTref SWDIO GND SWCLK GND SWO KEY NC GNDDetect NRST".split(), 1)},
}

GREEN = ("KT-0603G", "Hubei KENTO Elec", "C12624", "Green")
RED = ("19-217/R6C-AL1M2VY/3T", "Everlight", "C72044", "Red")
BLUE = ("19-217/BHC-ZL1M2RY/3T", "Everlight", "C72041", "Blue")
INDICATORS = [
    ("POWER", GREEN, 73, 3), ("FAULT", RED, 77, 3),
    ("UP", GREEN, 40, 3), ("C1", GREEN, 8.5, 78),
    ("PD1", BLUE, 23, 78), ("C2", GREEN, 27, 78),
    ("PD2", BLUE, 43, 78), ("A1", GREEN, 49, 78), ("A2", GREEN, 72, 78),
]
RES = "Resistor_SMD:R_0402_1005Metric"


def build(add):
    add("U301", "STM32G0B1CBT6", "STMicroelectronics", "C2847904",
        "STM32G0B1CBT6", "Package_QFP:LQFP-48_7x7mm_P0.5mm", 81, 14, 0,
        {str(n): net for n, (_, net) in enumerate(PINS, 1)})
    add("J301", "FTSH-105-01-L-D", "Samtec", "", "SWD",
        "Connector_PinHeader_1.27mm:PinHeader_2x05_P1.27mm_Vertical", 94, 12, 0,
        {"1": "+3V3", "2": "SWDIO", "3": "GND", "4": "SWCLK", "5": "GND",
         "6": None, "7": None, "8": None, "9": "GND", "10": "MCU_NRST"})
    for n, y, net in [(301, 12.3, "+3V3"), (302, 13.6, "+3V3"),
                      (303, 14.9, "+3V3"), (304, 16.3, "MCU_NRST")]:
        add(f"C{n}", "CL05B104KO5NNNC", "Samsung Electro-Mechanics", "C1525",
            "100nF 16V X7R", "Capacitor_SMD:C_0402_1005Metric", 74.6, y, 0,
            {"1": "GND", "2": net})
    for n, y in [(305, 12.6), (306, 14.8)]:
        add(f"C{n}", "CL10A475KO8NNNC", "Samsung Electro-Mechanics", "C19666",
            "4.7uF 16V X5R", "Capacitor_SMD:C_0603_1608Metric", 71.8, y, 0,
            {"1": "GND", "2": "+3V3"})
    for n, net in [(301, "I2C_SCL"), (302, "I2C_SDA")]:
        add(f"R{n}", "0402WGF2201TCE", "UNI-ROYAL", "C25879", "2.2k 1%",
            RES, 80 if n == 301 else 78.5, 7.6, 90, {"1": net, "2": "+3V3"})
    add("R303", "0402WGF1002TCE", "UNI-ROYAL", "C25744", "10k 1%",
        RES, 74.6, 17.7, 0, {"1": "+3V3", "2": "MCU_NRST"})
    for n, net, x, y, angle in [(304, "DB1_CC1", 87.6, 14.8, 0),
                                (305, "DB1_CC2", 87.6, 13.3, 0),
                                (306, "DB2_CC1", 82.4, 7.6, 90),
                                (307, "DB2_CC2", 83.9, 7.6, 90)]:
        add(f"R{n}", "0402WGF1002TCE", "UNI-ROYAL", "C25744", "10k 1%",
            RES, x, y, angle, {"1": net, "2": "GND"})
    for n, (name, part, x, y) in enumerate(INDICATORS, 301):
        add(f"D{n}", *part, "LED_SMD:LED_0603_1608Metric", x, y, 0,
            {"1": f"LED_{name}_N", "2": f"LED_{name}_A"})
        add(f"R{n+10}", "CQ02WGF4700TCE", "UNI-ROYAL", "C966780", "470R 1%",
            RES, x, 5 if y == 3 else 76.3, 0,
            {"1": "+3V3", "2": f"LED_{name}_A"})
