"""USB-C upstream, fixed sink/data UFP."""
TI = "Texas Instruments"
PIN_INFO = {
    "U201": {str(n): (name, kind) for n, (name, kind) in enumerate(zip(
        "CC2 CC1 CURRENT_MODE PORT VBUS_DET TXp TXn VCC33 RXp RXn DIR ENn_MUX GND RX1n RX1p TX1n TX1p RX2n RX2p TX2n TX2p ADDR INT_N VCONN_FAULT_N SDA SCL ID GND ENn_CC VDD5 EP".split(),
        ["bidirectional"]*2 + ["input"]*3 + ["bidirectional"]*2 + ["power_in"] +
        ["bidirectional"]*2 + ["open_collector","input","power_in"] + ["bidirectional"]*8 +
        ["input","open_collector","open_collector","bidirectional","bidirectional",
         "open_collector","power_in","input","power_in","power_in"]), 1)},
    "U202": {"1": ("NC","no_connect"), "2": ("A","input"), "3": ("GND","power_in"),
             "4": ("Y","output"), "5": ("VCC","power_in")},
    "U203": {str(i): (name, kind) for i, (name, kind) in enumerate(zip(
        "1A 1B 2C GND 2A 2B 1C VCC".split(), ["passive","passive","input","power_in"]*2), 1)},
    "Q201": {"1": ("G","input"), "2": ("S","passive"), "3": ("D","passive")},
}


def build(add):
    def numbered(*nets):
        return {str(i): net for i, net in enumerate(nets, 1)}

    receptacle = {"SH": "GND"}
    for side, tx, rx in [("A",1,2), ("B",2,1)]:
        for i, net in enumerate(["GND", f"UP{tx}_TX_P", f"UP{tx}_TX_N", "HOST_VBUS",
                                 f"UP_CC{tx}", "UP_D_P", "UP_D_N", None, "HOST_VBUS",
                                 f"UP{rx}_RX_N", f"UP{rx}_RX_P", "GND"], 1):
            receptacle[side+str(i)] = net
    add("J201","1054500101","MOLEX","C134092","USB-C UFP",
        "Connector_USB:USB_C_Receptacle_Molex_105450-0101",49,4.325,180,receptacle)
    add("U201","HD3SS3220RNHR",TI,"C165155","HD3SS3220",
        "Package_DFN_QFN:Texas_RNH0030A_WQFN-30-1EP_2.5x4.5mm_P0.4mm_EP1.2x3.2mm",
        49,13.7,90,numbered("UP_CC2","UP_CC1","GND","GND","UP_DET","UP_TX_P","UP_TX_N",
        "+3V3","UP_RX_P","UP_RX_N","UP_DIR","GND","GND","UP1_RX_N","UP1_RX_P",
        "UP1_TX_N","UP1_TX_P","UP2_RX_N","UP2_RX_P","UP2_TX_N","UP2_TX_P","GND",
        "UP_INT_N",None,"UP_SDA","UP_SCL",None,"GND","UP_CC_EN_N","+5V","GND"))
    add("U202","SN74LVC1G17DBVR",TI,"C7836","SN74LVC1G17",
        "Package_TO_SOT_SMD:SOT-23-5",40,12,0,numbered(None,"UP_SENSE","GND","UP_ATT","+3V3"))
    add("U203","SN74LVC2G66DCUR",TI,"C181970","SN74LVC2G66",
        "Package_SO:VSSOP-8_2.3x2mm_P0.5mm",57.5,13.4,0,
        numbered("UP_SDA","I2C_SDA","SYS_PG","GND","UP_SCL","I2C_SCL","SYS_PG","+3V3"))
    add("Q201","2N7002,215","Nexperia","","2N7002","Package_TO_SOT_SMD:SOT-23",
        58,8,180,numbered("UP_DELAY","GND","UP_CC_EN_N"))
    for ref, x, y, signals in [
        ("D201",46,10,"UP1_TX_P UP1_TX_N UP2_RX_N UP2_RX_P"),
        ("D202",52,10,"UP2_TX_P UP2_TX_N UP1_RX_N UP1_RX_P"),
        ("D203",49,10,"UP_D_P UP_D_N UP_CC1 UP_CC2")]:
        p, n, a, b = signals.split()
        add(ref,"TPD4E05U06DQAR",TI,"C138714","TPD4E05U06",
            "Package_DFN_QFN:Diodes_UDFN-10_1x2.5mm_P0.5mm",x,y,-90,
            numbered(p,n,"GND",a,b,None,None,"GND",None,None))
    add("D204","TPD1E05U06DYAR",TI,"C3702980","TPD1E05U06",
        "Diode_SMD:D_SOD-523",42,7,0,numbered("HOST_VBUS","GND"))
    for i, (value, x, y, a, b) in enumerate([
        ("750K",54,12,"HOST_VBUS","UP_DIV"), ("150K",54,13.3,"UP_DIV","UP_DET"),
        ("200K",44,14,"UP_DIR","+3V3"), ("200K",54,14.6,"UP_INT_N","+5V"),
        ("10K",39,8.8,"HOST_VBUS","UP_SENSE"), ("47K",41.5,8.8,"UP_SENSE","GND"),
        ("10K",56.2,5.4,"UP_CC_EN_N","+5V"), ("200K",61.5,7,"SYS_PG","UP_DELAY"),
        ("100K",40,15,"UP_ATT","GND")],201):
        add(f"R{i}",f"RC0402FR-07{value}L","YAGEO","",value+" 1%",
            "Resistor_SMD:R_0402_1005Metric",x,y,0,numbered(a,b))
    for i, (x, y, net) in enumerate([(46,16.3,"+3V3"),(52.5,16.3,"+5V"),
                                     (37,12,"+3V3"),(58,15.5,"+3V3"),
                                     (61.5,8.4,"UP_DELAY"),(42,5.5,"HOST_VBUS")],201):
        add(f"C{i}","CL05B104KO5NNNC","Samsung Electro-Mechanics","C1525","100nF 16V",
            "Capacitor_SMD:C_0402_1005Metric",x,y,0,numbered(net,"GND"))
