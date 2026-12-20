"""Two independent USB PD sources, dimensions in mm."""

PIN_INFO = {}
POWER_FLAGS = {"PD1_IN", "PD2_IN"}

def build(add):
    PIN_INFO["U699"] = {
        str(i): (pin, kind) for i, (pin, kind) in enumerate(zip(
            "VCCI ADDR RESET P0 P1 P2 P3 GND P4 P5 P6 P7 INT SCL SDA VCCP".split(),
            ["power_in", "input", "input"] + ["bidirectional"]*4 + ["power_in"]
            + ["bidirectional"]*4 + ["open_collector", "input", "bidirectional", "power_in"],
            strict=True), 1)
    }
    add("U699", "TCA6408APWR", "Texas Instruments", "", "TCA6408APWR",
        "Package_SO:TSSOP-16_4.4x5mm_P0.65mm", 17.4, 33, 0,
        {str(i): name for i, name in enumerate([
            "+3V3", "GND", "MCU_NRST", "PD1_VCONN1", "PD1_VCONN2", "PD2_VCONN1",
            "PD2_VCONN2", "GND", "PD1_BLEED1", "PD1_BLEED2", "PD2_BLEED1",
            "PD2_BLEED2", None, "I2C_SCL", "I2C_SDA", "+3V3"], 1)})
    for port in (1, 2):
        origin = 8.9 + 17 * (port - 1)
        prefix = f"PD{port}_"
        base = 600 + 50 * (port - 1)
        ground = "GND"
        addr = "+3V3" if port == 2 else ground

        def net(name):
            if name in (None, "+3V3", "+5V", "VIN24", "GND", "I2C_SCL", "I2C_SDA"):
                return name
            return prefix + name

        def part(letter, index, mpn, maker, code, value, fp, x, y, angle, nets):
            ref = f"{letter}{base+index}"
            add(ref, mpn, maker, code, value, fp, round(origin+x, 3), y, angle,
                {str(i): net(name) for i, name in enumerate(nets, 1)})

        def chip(i, mpn, maker, code, fp, x, y, names, types, nets):
            kinds = dict(i="input", b="bidirectional", o="output", d="open_collector",
                         v="power_in", w="power_out", p="passive")
            PIN_INFO[f"U{base+i}"] = {
                str(j): (name, kinds[t])
                for j, (name, t) in enumerate(zip(names.split(), types, strict=True), 1)
            }
            part("U", i, mpn, maker, code, mpn, fp if ":" in fp else "Custom:"+fp, x, y, 0, nets)

        chip(0, "TPS55289RYQR", "Texas Instruments", "C5942077", "RYQ0021A", 0, 40,
             "EN/UVLO MODE SCL SDA DITH/SYNC FSW VIN SW1 PGND SW2 VOUT ISP ISN FB/INT COMP CDC AGND VCC BOOT2 BOOT1 EXTVCC",
             "iiibiivpvpwiidoovwppi",
             ["EN", "VCC" if port == 1 else ground, "I2C_SCL", "I2C_SDA", ground, "FSW",
              "VIN24", "SW1", ground, "SW2", "OUT", "OUT", "IN", "FAULT_N", "COMP",
              None, ground, "VCC", "BOOT2", "BOOT1", "VCC"])
        part("L", 0, "XAL7030-472MEC", "Coilcraft", "", "4.7uH",
             "Inductor_SMD:L_Coilcraft_XAL7030-472", 0, 32, 0, ["SW1", "SW2"])

        def cap(i, value, a, b, x, y, angle=0):
            mpn, size, rating = {
                "100n": ("GRM188R71H104KA93D", "0603_1608", "50V"),
                "10u": ("GRM32ER71H106KA12L", "1210_3225", "50V"),
                "22u": ("GRM32ER61E226KE15L", "1210_3225", "25V"),
                "10uL": ("GRM21BR61A106KE19L", "0805_2012", "10V"),
                "4.7n": ("GRM155R71H472KA01D", "0402_1005", "50V"),
                "100p": ("GRM1555C1H101JA01D", "0402_1005", "50V"),
                "1n": ("GRM155R71H102KA01D", "0402_1005", "50V")
            }[value]
            part("C", i, mpn, "Murata", "", value.rstrip("L")+"F "+rating,
                 "Capacitor_SMD:C_"+size+"Metric", x, y, angle, [a,b])

        def resistor(i, value, a, b, x, y, angle=0):
            part("R", i, "RC0402FR-07"+value+"L", "Yageo", "", value+" 1%",
                 "Resistor_SMD:R_0402_1005Metric", x, y, angle, [a,b])

        def shunt(i, a, b, x, y):
            part("R", i, "WSL1206R0100FEA", "Vishay", "", "10mR 1% 0.25W",
                 "Resistor_SMD:R_1206_3216Metric", x, y, 0, [a,b])

        cap(0, "100n", "BOOT1", "SW1", -1.5, 37)
        cap(1, "100n", "SW2", "BOOT2", 1.5, 37)
        cap(2, "10uL", "VCC", ground, 5.6, 37.2)
        cap(3, "100n", "VIN24", ground, -1.6, 42.8)
        cap(4, "100n", ground, "OUT", 1.6, 42.8)
        for i in range(2):
            cap(5+i, "10u", "VIN24", ground, -5.8, 44.6+3.4*i)
        for i in range(4):
            cap(7+i, "22u", "OUT", ground, -.7+5.6*(i%2), 45.4+3.4*(i//2))
        resistor(0, "49K9", "FSW", ground, -4.5, 41.5)
        resistor(1, "27K4", "COMP", "ZERO", 4.5, 40)
        cap(11, "4.7n", "ZERO", ground, 6.8, 40)
        cap(12, "100p", "COMP", ground, 4.5, 41.4)
        resistor(2, "100K", "EN", ground, -4.5, 38.6)
        shunt(3, "OUT", "IN", -3.2, 51.4)
        chip(1, "TPS259470LRPWR", "Texas Instruments", "C3662793", "RPW0010A", 0, 54.4,
             "EN/UVLO OVLO AUXOFF FLT IN OUT DVDT GND ILM ITIMER", "iiddvwovop",
             ["SW", "OVLO", None, "FAULT_N", "IN", "FUSED", "DVDT", ground, "ILM", None])
        resistor(4, "169K", "IN", "OVLO", -5.5, 53.8)
        resistor(5, "10K", "OVLO", ground, -3.2, 53.8)
        resistor(6, "909R", "ILM", ground, 3, 54.3)
        resistor(7, "100K", "SW", ground, -3.2, 55.2)
        cap(13, "1n", "DVDT", ground, 3, 55.6)
        cap(14, "100n", "IN", ground, 1.2, 51.4)
        shunt(8, "FUSED", "VBUS", 3.7, 57.4)
        cap(15, "10u", "VBUS", ground, 5.9, 52.15)
        chip(2, "TCPP02-M18", "STMicroelectronics", "C3662929", "TCPP02_QFN18", 1.8, 61.6,
             "EN CC1 VCC_VCONN CC2 IANA GATE SRC VBUSc ISENSE GND CC2c CBIAS CC1c GND I2C_ADD SDA SCL FLGn EP",
             "ibvbooiiivbobvibbdv",
             ["VBUS_EN", "CC1", "+5V", "CC2", None, None, "FUSED", "VBUS", "FUSED", ground,
              "CC2C", "CBIAS", "CC1C", ground, addr, "I2C_SDA", "I2C_SCL", "FAULT_N", ground])
        cap(16, "100n", "CBIAS", ground, 5.8, 61.6)
        cap(17, "100n", "+5V", ground, -2.2, 61.6)
        resistor(9, "100K", "VBUS_EN", ground, -2.2, 60)
        resistor(10, "10K", "FAULT_N", "+3V3", -2.2, 58.5)
        resistor(11, "100K", "SEL", ground, -2.2, 63.2)
        resistor(12, "68K", "VBUS", "VBUS_ADC", -5.7, 58.5)
        resistor(13, "10K", "VBUS_ADC", ground, -5.7, 60)
        cap(18, "1n", "VBUS_ADC", ground, -5.7, 61.5)


        cap(19, "100n", "+3V3", ground, 6 if port == 1 else -6, 29)
        chip(3, "TPS2052BDGNR", "Texas Instruments", "",
             "Package_SO:HVSSOP-8-1EP_3x3mm_P0.65mm_EP1.57x1.89mm", -5, 58.2,
             "GND IN EN1 EN2 OC2 OUT2 OUT1 OC1 EP", "vviidwwdv",
             [ground, "+5V", "VCONN1", "VCONN2", "FAULT_N", "VC2", "VC1", "FAULT_N", ground])
        cap(20, "100n", "+5V", ground, -6.4, 55.5)
        for k in range(2):
            line = str(k+1)
            part("D", k, "PMEG4010CEJ,115", "Nexperia", "", "40V 1A",
                 "Diode_SMD:D_SOD-323F", -2.1, 58.3+2.2*k, 180,
                 ["CC"+line+"C", "VC"+line])
            resistor(14+k, "10K", "VCONN"+line, ground, -6.5, 60.8+1.4*k)
            resistor(16+k, "100K", "BLEED"+line, ground, 5.2, 57+1.5*k)
            resistor(18+k, "1K", "CC"+line+"C", "RD"+line, 5.2, 62.7+1.3*k)
            PIN_INFO[f"Q{base+k}"] = {
                "1": ("G", "input"), "2": ("S", "passive"), "3": ("D", "passive")}
            part("Q", k, "BSS138W-7-F", "Diodes Incorporated", "", "50V N-MOS",
                 "Package_TO_SOT_SMD:SOT-323_SC-70", 5.8, 56.3+3.1*k, 0,
                 ["BLEED"+line, ground, "RD"+line])
