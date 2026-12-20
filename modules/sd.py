"""GL3224 single-slot, USB bus-powered downstream function."""

PIN_INFO = {
    "U501": {
        str(n): (name, kind) for n, (name, kind) in enumerate([
            ("TXN", "output"), ("TXP", "output"), ("AVDD12", "power_in"),
            ("RXN", "input"), ("RXP", "input"), ("X1", "input"),
            ("X2", "bidirectional"), ("AVDD33", "power_in"), ("RTERM", "passive"),
            ("SPI_MISO", "input"), ("SPI_MOSI", "output"), ("SPI_CK", "output"),
            ("SPI_CS", "output"), ("LED", "output"), ("VBUS", "power_in"),
            ("DVDD33", "power_out"), ("DVDD12", "power_out"),
            ("SD_D1", "bidirectional"), ("SD_D0", "bidirectional"), ("SD_CK", "output"),
            ("SD_CM", "bidirectional"), ("SD_D3", "bidirectional"), ("SD_D2", "bidirectional"),
            ("VUHSI", "power_out"), ("DVDD33", "power_in"), ("SD_VCC", "power_out"),
            ("GND", "power_in"), ("SD_WP", "input"), ("SD_CDZ", "input"),
            ("AVDD33", "power_in"), ("DM", "bidirectional"), ("DP", "bidirectional"),
            ("EP", "power_in"),
        ], 1)
    },
    "U502": {"1": ("OUT", "power_out"), "2": ("GND", "power_in"),
             "3": ("OC_N", "open_collector"), "4": ("EN", "input"), "5": ("IN", "power_in")},
    "J501": {**{str(i): (name, "passive") for i, name in enumerate(
        "DAT3 CMD VSS1 VDD CLK VSS2 DAT0 DAT1 DAT2 CD WP".split(), 1)}, "SH": ("Shell", "passive")},
}


def build(add):
    add("U501", "GL3224-OIY04", "Genesys Logic", "C157357", "GL3224-OIY04",
        "Package_DFN_QFN:QFN-32-1EP_5x5mm_P0.5mm_EP3.1x3.1mm", 66.8, 39, 0,
        {str(i): net for i, net in enumerate([
            "GL_TX_N", "GL_TX_P", "GL_1V2", "SD_TX_N", "SD_TX_P", "GL_X1",
            "GL_X2", "GL_3V3", "GL_RTERM", None, None, None, None, None,
            "GL_VBUS", "GL_3V3", "GL_1V2", "CARD_D1", "CARD_D0", "GL_CLK",
            "CARD_CMD", "CARD_D3", "CARD_D2", "GL_VIO", "GL_3V3", "CARD_VCC",
            "GND", "CARD_WP", "CARD_CD_N", "GL_3V3", "SD_D_N", "SD_D_P", "GND",
        ], 1)})
    add("U502", "TPS2051BDBVR", "Texas Instruments", "", "TPS2051B",
        "Package_TO_SOT_SMD:SOT-23-5", 68.8, 49.5, 90,
        {"1": "GL_VBUS", "2": "GND", "3": None, "4": "SD_EN", "5": "+5V"})
    add("J501", "693063010911", "Würth Elektronik", "", "SD full size",
        "Connector_Card:SD_TE_2041021", 86.75, 43, 90,
        {"1": "CARD_D3", "2": "CARD_CMD", "3": "GND", "4": "CARD_VCC",
         "5": "CARD_CLK", "6": "GND", "7": "CARD_D0", "8": "CARD_D1",
         "9": "CARD_D2", "10": "CARD_CD_N", "11": "CARD_WP", "SH": "GND"})
    add("Y501", "ABM8-25.000MHZ-B2-T", "Abracon", "", "25MHz 18pF",
        "Crystal:Crystal_SMD_3225-4Pin_3.2x2.5mm", 64.5, 45, 0,
        {"1": "GL_X1", "2": "GND", "3": "GL_X2", "4": "GND"})

    for i, (net, x, y, angle) in enumerate([
        ("GL_1V2", 63.1, 38.3, 0), ("GL_3V3", 63.1, 41.3, 0),
        ("GL_3V3", 68.6, 42.8, 90), ("GL_1V2", 70.7, 40.9, 90),
        ("GL_VIO", 70.7, 36.6, 90), ("GL_3V3", 68.6, 35.1, 90),
        ("GL_3V3", 65.8, 35.1, 90), ("GL_VBUS", 67.5, 42.8, 90),
        ("+5V", 70.7, 52.3, 0), ("CARD_VCC", 70.7, 43.1, 90),
        ("GL_X1", 63.3, 47.6, 0), ("GL_X2", 65.6, 42.6, 0),
    ], 501):
        crystal = net.startswith("GL_X")
        add(f"C{i}", "GRM1555C1H300JA01D" if crystal else "CL05B104KO5NNNC",
            "Murata" if crystal else "Samsung Electro-Mechanics", "" if crystal else "C1525",
            "30pF" if crystal else "100nF", "Capacitor_SMD:C_0402_1005Metric",
            x, y, angle, {"1": net, "2": "GND"})

    for i, (net, x, y) in enumerate([
        ("GL_VBUS", 68.6, 45.6), ("GL_1V2", 70.6, 45.6),
        ("GL_3V3", 68.6, 32.6), ("GL_VIO", 70.6, 33.9), ("CARD_VCC", 67.0, 32.6)
    ], 513):
        add(f"C{i}", "CL10A475KO8NNNC", "Samsung Electro-Mechanics", "C19666",
            "4.7uF 16V", "Capacitor_SMD:C_0603_1608Metric", x, y, 90,
            {"1": net, "2": "GND"})
    for i, polarity in enumerate("NP", 518):
        add(f"C{i}", "CL05B104KO5NNNC", "Samsung Electro-Mechanics", "C1525",
            "100nF", "Capacitor_SMD:C_0402_1005Metric", 63.1, 36.15 + (i-518)*1.05, 0,
            {"1": "SD_RX_" + polarity, "2": "GL_TX_" + polarity})

    for i, (value, code, x, y, src, dst) in enumerate([
        ("680", "6800", 63.3, 42.55, "GL_RTERM", "GND"),
        ("22", "22R0", 70.7, 38.8, "GL_CLK", "CARD_CLK"),
        *(("47k", "4702", 63.4+i*1.35, 29.6, "GL_VIO", "CARD_" + bus)
          for i, bus in enumerate(("D0", "D1", "D2", "D3", "CMD"))),
    ], 501):
        add(f"R{i}", "0402WGF" + code + "TCE", "Uniroyal", "", value + " 1%",
            "Resistor_SMD:R_0402_1005Metric", x, y, 90 if i > 502 else 0,
            {"1": src, "2": dst})

    for i, (bus, y) in enumerate([
        ("D2", 33.625), ("D3", 36.125), ("CMD", 38.625), ("VCC", 43.625),
        ("CLK", 46.125), ("D0", 51.055), ("D1", 52.755), ("CD_N", 54.055), ("WP", 55.255)
    ], 501):
        add(f"D{i}", "ESD9L3.3ST5G", "onsemi", "", "ESD 3V3 0.5pF", "Diode_SMD:D_SOD-923",
            72.3, y, 180, {"1": "CARD_" + bus, "2": "GND"})
