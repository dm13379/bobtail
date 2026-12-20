"""Downstream USB-C and CDP ports. TX/RX direction is referenced to the hub."""

TI = "Texas Instruments"
G = "GND"


def numbered(*items):
    return {str(i): item for i, item in enumerate(items, 1)}


MUX = numbered(*(
    (name, "power_in" if name in ("VCC", "GND", "EP") else
     "input" if name in ("SEL", "OEn") else
     "output" if name.startswith("RSVD") else "bidirectional")
    for name in "RSVD1 OEn A0p A0n GND VCC A1p A1n SEL RSVD2 GND C1n C1p C0n C0p B1n B1p B0n B0p GND EP".split()
))
SWITCH = numbered(("IN", "power_in"), ("GND", "power_in"), ("EN", "input"),
                  ("FAULT_N", "open_collector"), ("ILIM", "passive"), ("OUT", "power_out"))
ESD = numbered(("D+", "passive"), ("D-", "passive"), ("GND", "passive"))
PIN_INFO = {**{f"U{i}": MUX for i in (800, 801)},
            **{f"U{i}": SWITCH for i in (802, 803)},
            **{f"D{i}": ESD for i in range(800, 816)}}


def build(add):
    def esd(ref, pair, x, y, angle):
        add(f"D{ref}", "TPD2EUSB30DRTR", TI, "C97502", "TPD2EUSB30",
            "Package_TO_SOT_SMD:Texas_DRT-3", x, y, angle,
            numbered(pair + "_P", pair + "_N", G))

    def bypass(ref, net, x, y):
        add(f"C{ref}", "CL05B104KO5NNNC", "Samsung Electro-Mechanics", "C1525",
            "100nF 16V X7R", "Capacitor_SMD:C_0402_1005Metric", x, y, 0, numbered(net, G))

    for i, x in enumerate((15, 35)):
        c, pd = f"C{i+1}_", f"PD{i+1}_"
        v = pd + "VBUS"
        connector = {"SH": G}
        for side, tx, rx in (("A", "TX1", "RX2"), ("B", "TX2", "RX1")):
            row = numbered(G, c+tx+"_P", c+tx+"_N", v, pd+"CC"+tx[-1]+"C",
                           c+"D_P", c+"D_N", None, v, c+rx+"_N", c+rx+"_P", G)
            connector.update({side+pin: net for pin, net in row.items()})
        add(f"J{800+i}", "1054500101", "Molex", "C134092", "USB-C PD Source",
            "Connector_USB:USB_C_Receptacle_Molex_105450-0101", x, 75.675, 0, connector)
        add(f"U{800+i}", "HD3SS3212IRKSR", TI, "C544517", "HD3SS3212I",
            "Custom:TI_RKS0020A", x, 66.95, -90,
            numbered(None, G, c+"RX_P", c+"RX_N", G, "+3V3", c+"TX_P", c+"TX_N",
                     pd+"SEL", None, G, c+"TX2_N", c+"TX2_P", c+"RX2_N", c+"RX2_P",
                     c+"TX1_N", c+"TX1_P", c+"RX1_N", c+"RX1_P", G, G))
        bypass(800+i, "+3V3", x-3.85, 65.85)
        for j, (pair, angle) in enumerate((("RX1", 180), ("TX1", 0), ("D", 0), ("RX2", 180), ("TX2", 180))):
            esd(800+5*i+j, c+pair, x+(j-2)*1.95, 69.9, angle)
        add(f"D{816+i}", "PESD24VL1BA,115", "Nexperia", "C69324", "24V ESD",
            "Diode_SMD:D_SOD-323", x-6.55, 71.4, 90, numbered(v, G))

    for i, x in enumerate((59, 82)):
        a = f"A{i+1}_"
        v, en, lim = a+"VBUS", a+"EN", a+"ILIM"
        add(f"J{802+i}", "692122030100", "Würth Elektronik", "", "USB-A CDP",
            "Connector_USB:USB3_A_Receptacle_Wuerth_692122030100", x, 74, 0,
            {**numbered(v, a+"D_N", a+"D_P", G, a+"RX_N", a+"RX_P", G, a+"TX_N", a+"TX_P"), "SH": G})
        for j, (pair, angle) in enumerate((("TX", 0), ("D", 180), ("RX", 0))):
            esd(810+3*i+j, a+pair, x+(j-1)*3.75, 62.65, angle)
        add(f"U{802+i}", "TPS2553DBVR", TI, "C55266", "TPS2553",
            "Package_TO_SOT_SMD:SOT-23-6", x-10.6, 62.9, 0,
            numbered("+5V", G, en, en, lim, v))
        add(f"R{800+i}", "CR0402-FX-1542GLF", "Bourns", "C2085220", "15.4k 1%",
            "Resistor_SMD:R_0402_1005Metric", x-7.65, 63.5, 90, numbered(lim, G))
        bypass(802+i, "+5V", x-13.75, 61.95)
        add(f"C{804+i}", "6TPE150MAZB", "Panasonic", "C79110", "150uF 6.3V polymer",
            "Capacitor_Tantalum_SMD:CP_EIA-3528-21_Kemet-B", x-10.7, 67.7, -90, numbered(v, G))
        add(f"D{818+i}", "TPD1E10B06DPYR", TI, "C48260", "5.5V ESD",
            "Diode_SMD:D_0402_1005Metric", x-5.8, 62.7, 0, numbered(v, G))
