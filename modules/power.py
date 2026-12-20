"""24 V input protection and sequenced supplies."""
POWER_FLAGS = {"GND", "DC_IN", "DC_PROT", "VIN24", "+5V", "+1V2", "+3V3"}
PIN_INFO = {
    "J100": {"1": ("Center", "passive"), "2": ("Sleeve", "passive"), "MP": ("Shield", "passive")},
    "U100": {"1": ("VIN", "power_in"), "2": ("UV", "input"), "3": ("OV", "input"),
             "4": ("GND", "power_in"), "5": ("SHDN_N", "input"), "6": ("FAULT_N", "open_collector"),
             "7": ("VOUT", "input"), "8": ("GATE", "output")},
    "U101": {**{str(i): ("SW", "passive") for i in range(1, 4)},
             "4": ("BOOT", "passive"), "5": ("PG", "open_collector"), "6": ("RT", "input"),
             "7": ("FB", "input"), "8": ("AGND", "power_in"), "9": ("EN", "input"),
             **{str(i): ("VIN", "power_in") for i in range(10, 13)}, "13": ("PGND", "power_in")},
    "U102": {"1": ("GND", "power_in"), "2": ("SW", "output"), "3": ("VIN", "power_in"),
             "4": ("FB", "input"), "5": ("EN", "input"), "6": ("CB", "passive")},
    "U103": {"1": ("EN", "input"), "2": ("GND", "power_in"), "3": ("SW", "output"),
             "4": ("VIN", "power_in"), "5": ("PG", "open_collector"), "6": ("FB", "input")},
    "Q100": {"1": ("S", "passive"), "2": ("S", "passive"), "3": ("S", "passive"),
             "4": ("G", "input"), "5": ("D", "passive")},
}
PIN_INFO["Q101"] = PIN_INFO["Q100"]


def build(add):
    def part(ref, mpn, maker, value, fp, x, y, angle, *nets, code=""):
        add(ref, mpn, maker, code, value, fp, x, y, angle,
            {str(i): net for i, net in enumerate(nets, 1)})

    def resistor(n, val, x, y, a, b, angle=0):
        part("R" + str(n), "RT0603BRD07" + val + "L", "Yageo", val + " 0.1%",
             "Resistor_SMD:R_0603_1608Metric", x, y, angle, a, b)

    def cap(n, val, x, y, net, angle=0, b="GND"):
        mpn, size = {
            "100n 50V": ("GRM188R71H104KA93D", "0603_1608"),
            "10n 50V": ("GRM188R71H103KA01D", "0603_1608"),
            "10u 50V": ("GRM31CR71H106KA12L", "1206_3216"),
            "22u 16V": ("GRM31CR61C226KE15L", "1206_3216"),
            "22u 10V": ("GRM21BR61A226ME44L", "0805_2012"),
            "10u 10V": ("GRM21BR71A106KE51L", "0805_2012"),
        }[val]
        part("C" + str(n), mpn, "Murata", val, "Capacitor_SMD:C_" + size + "Metric", x, y, angle, net, b)

    def coil(n, series, value, label, x, y, sw, output):
        part("L" + str(n), series + "-" + value + "MEC", "Coilcraft", label,
             "Inductor_SMD:L_Coilcraft_" + series + "-XXX", x, y, 180, sw, output)

    ti = "Texas Instruments"
    sot = "Package_TO_SOT_SMD:TSOT-23-6"
    add("J100", "PJ-063AH", "Same Sky", "", "24V 8A 5.5x2.1",
        "Connector_BarrelJack:BarrelJack_CUI_PJ-063AH_Horizontal", 14, 11, 180,
        {"1": "DC_IN", "2": "GND", "MP": "GND"})
    part("F100", "1206SFF800F/32-2", "Littelfuse", "8A 32V",
         "Fuse:Fuse_1206_3216Metric", 13, 14, 180, "DC_IN", "DC_PROT")
    part("D100", "SMBJ26CA", "Littelfuse", "26V bidir", "Diode_SMD:D_SMB",
         4, 11, 0, "DC_PROT", "GND")
    for ref, x, angle, drain in [("Q100", 10, 180, "DC_PROT"), ("Q101", 17.4, 0, "VIN24")]:
        part(ref, "SIR4608LDP-T1-GE3", "Vishay", "60V N-MOS", "Package_SO:PowerPAK_SO-8_Single",
             x, 18.3, angle, "DC_SRC", "DC_SRC", "DC_SRC", "DC_GATE", drain)
    part("U100", "LTC4365ITS8#TRMPBF", "Analog Devices", "LTC4365",
         "Package_TO_SOT_SMD:TSOT-23-8", 13.8, 23.7, 0, "DC_PROT", "DC_UV", "DC_OV",
         "GND", "DC_RUN", None, "VIN24", "DC_GATE")
    resistor(100, "392K", 10, 22.2, "DC_PROT", "DC_UV")
    resistor(101, "2K49", 10, 23.8, "DC_UV", "DC_OV")
    resistor(102, "7K5", 10, 25.4, "DC_OV", "GND")
    resistor(103, "100K", 17.6, 25.4, "DC_PROT", "DC_RUN")
    resistor(104, "100R", 17.6, 22.2, "DC_GATE", "DC_RAMP")
    cap(100, "10n 50V", 17.6, 23.8, "DC_RAMP")
    cap(101, "100n 50V", 5, 15, "DC_PROT", 90)

    part("U101", "LMR51450SDRRR", ti, "LMR51450 5A", "Custom:DRR0012G", 29.8, 5, 0,
         "SW5", "SW5", "SW5", "BOOT5", "SYS_PG", None, "FB5", "GND", "VIN24",
         "VIN24", "VIN24", "VIN24", "GND", code="C6890985")
    coil(101, "XAL6060", "472", "4.7uH", 24.15, 4.4, "SW5", "+5V")
    cap(102, "100n 50V", 29.8, 2.4, "VIN24")
    cap(103, "10u 50V", 33.25, 3.2, "VIN24", 90)
    cap(104, "10u 50V", 33.25, 8, "VIN24", 90)
    cap(105, "100n 50V", 29.65, 7.6, "SW5", 0, "BOOT5")
    for i, x in enumerate([21.8, 24.2, 26.6]):
        cap(106+i, "22u 16V", x, 10.85, "+5V", 90)
    resistor(105, "54K2", 29.8, 9.3, "+5V", "FB5")
    resistor(106, "10K", 29.8, 10.9, "FB5", "GND")
    resistor(107, "10K", 29.8, 12.5, "+3V3", "SYS_PG")

    part("U102", "LMR51420XDDCR", ti, "LMR51420 2A", sot, 29.7, 16.65, 0,
         "GND", "SW33", "VIN24", "FB33", "PG12", "BOOT33", code="C5246146")
    coil(102, "XAL5050", "103", "10uH", 24.35, 16.65, "SW33", "+3V3")
    cap(109, "100n 50V", 29.7, 14.2, "SW33", 0, "BOOT33")
    cap(110, "10u 50V", 29.7, 19.5, "VIN24")
    cap(111, "22u 10V", 22.8, 20.85, "+3V3")
    cap(112, "22u 10V", 26.4, 20.85, "+3V3")
    resistor(108, "45K3", 32.65, 16.8, "+3V3", "FB33", 90)
    resistor(109, "10K", 34.15, 16.8, "FB33", "GND", 90)
    resistor(110, "100K", 33.45, 19.4, "PG12", "+5V")

    part("U103", "TLV62569PDDCR", ti, "TLV62569P 2A", sot, 29.7, 23.6, 0,
         "+5V", "GND", "SW12", "+5V", "PG12", "FB12")
    coil(103, "XAL4020", "222", "2.2uH", 24.75, 24.3, "SW12", "+1V2")
    cap(113, "10u 10V", 29.7, 26, "+5V")
    cap(114, "10u 10V", 21.05, 24.3, "+1V2", 90)
    resistor(111, "100K", 33.45, 22.65, "+1V2", "FB12")
    resistor(112, "100K", 33.45, 24.3, "FB12", "GND")
