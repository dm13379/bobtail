"""USB5744 pin numbers follow DS00001855L, table 3-1."""
PIN_INFO = {}


def build(add):
    for stage, x, y, upstream, downstream, controls in (
        (1, 46, 28, "UP", ("C1", "C2", "CAS", "MCU"), (None, None, "CAS_EN", "MCU_USB_EN")),
        (2, 51, 49, "CAS", ("A1", "A2", "SD", None), ("A1_EN", "A2_EN", "SD_EN", None)),
    ):
        ref = f"U{400+stage}"
        pin_info = PIN_INFO[ref] = {}
        pins = {}
        h = f"H{stage}_"
        c = 400 + (stage-1)*30
        r = 400 + (stage-1)*10

        def pin(n, name, kind, net):
            pin_info[str(n)] = (name, kind)
            pins[str(n)] = net

        def resistor(code, value, a, b, dx, dy, rot=0):
            nonlocal r
            r += 1
            add(f"R{r}", f"0402WGF{code}TCE", "UNI-ROYAL", "C25744" if code=="1002" else "",
                value+" 1%", "Resistor_SMD:R_0402_1005Metric", x+dx, y+dy, rot, {"1":a, "2":b})

        def cap(net, dx, dy, rot=0, other="GND", load=False):
            nonlocal c
            c += 1
            add(f"C{c}", "GRM1555C1H200JA01D" if load else "CL05B104KO5NNNC",
                "Murata" if load else "Samsung Electro-Mechanics", "" if load else "C1525",
                "20pF 50V C0G" if load else "100nF 16V X7R", "Capacitor_SMD:C_0402_1005Metric",
                x+dx, y+dy, rot, {"1":net, "2":other})

        for n, dx, dy, rot in (
            (5,-5.6,-0.25,0), (12,-5.6,3.35,0), (15,-4.1,5.55,90),
            (21,0.55,5.55,90), (28,3.35,5.55,90), (33,5.6,1,0), (43,3.75,-5.5,90),
            (49,1.35,-5.5,90), (16,-3,5.55,90), (31,5.6,2.2,0), (44,2.55,-5.5,90),
            (55,-3.35,-5.5,90),
        ):
            core = n not in (16,31,44,55)
            rail = "+1V2" if core else "+3V3"
            pin(n, "VDD12" if core else "VDD33", "power_in", rail)
            cap(rail, dx, dy, rot)
        pin(57, "VSS", "power_in", "GND")
        pin(52, "ATEST", "input", "GND")
        pin(56, "RBIAS", "passive", h+"RBIAS")
        resistor("1202", "12k", h+"RBIAS", "GND", -4.55,-5.5,90)
        pin(53, "XTALO", "output", h+"XO")
        pin(54, "XTALI", "input", h+"XI")
        add(f"Y{400+stage}", "TSX-3225 25.0000MF10Z-W6", "EPSON", "C7366839", "25MHz 12pF",
            "Crystal:Crystal_SMD_SeikoEpson_TSX3225-4Pin_3.2x2.5mm", x-2.3, y-8.25, 0,
            {"1":h+"XI", "2":"GND", "3":h+"XO", "4":"GND"})
        cap(h+"XI",-5.65,-8.25,load=True)
        cap(h+"XO",1.1,-8.25,load=True)
        pin(42,"RESET_N","input","HUB_RST_N")
        if stage == 1:
            resistor("1002","10k","SYS_PG","HUB_RST_N",7.1,-4.8)
            add("C429", "CL10A106KP8NNNC", "Samsung Electro-Mechanics", "C19702", "10uF 10V X5R",
                "Capacitor_SMD:C_0603_1608Metric", x+7.1,y-6.6,0,{"1":"HUB_RST_N","2":"GND"})
        pin(41,"SPI_CE_N/CFG_NON_REM","bidirectional",h+"NR")
        pin(40,"SPI_DI/CFG_BC_EN","input",h+"BC")
        resistor("2003","200k",h+"NR","GND",5.6,-2.55)
        if stage == 1:
            resistor("2003","200k",h+"BC","GND",5.6,-1.35)
        else:
            resistor("1002","10k",h+"BC","GND",5.6,-1.35)
        pin(39,"SPI_DO/SMDAT","bidirectional",None)
        pin(38,"SPI_CLK/SMCLK","bidirectional",None)
        pin(37,"VBUS_DET","input","UP_ATT" if stage == 1 else "CAS_EN")

        for i, (port, ctl) in enumerate(zip(downstream, controls), 1):
            pin((36,35,34,32)[i-1], f"PRT_CTL{i}" + ("/GANG_PWR" if i==4 else ""), "bidirectional", ctl)
            base = (1,8,17,24)[i-1]
            for j, (suffix, polarity) in enumerate((("P","P"),("N","M"))):
                pin(base+j, f"USB2DN_D{polarity}{i}", "bidirectional", port+"_D_"+suffix if port else "+3V3")
                tx = rx = None
                if port and port != "MCU":
                    tx = port+"_AC_TX_"+suffix
                    rx = port+"_RX_"+suffix
                    dx,dy,rot = ((-5.6,-2.55+j*1.15,180),(-5.6,0.95+j*1.15,180),
                                 (-1.9+j*1.15,5.55,-90))[i-1]
                    cap(tx,dx,dy,rot,port+"_TX_"+suffix)
                pin(base+2+j, f"USB3DN_TXD{polarity}{i}", "output", tx)
                pin(base+5+j, f"USB3DN_RXD{polarity}{i}", "input", rx)

        for j, (suffix,polarity) in enumerate((("P","P"),("N","M"))):
            pin(45+j,"USB2UP_D"+polarity,"bidirectional",upstream+"_D_"+suffix)
            tx = upstream+("_TX_" if stage==1 else "_RX_")+suffix
            rx = upstream+("_RX_" if stage==1 else "_TX_")+suffix
            pin(47+j,"USB3UP_TXD"+polarity,"output",h+"AC_TX_"+suffix)
            pin(50+j,"USB3UP_RXD"+polarity,"input",rx)
            cap(h+"AC_TX_"+suffix,0.15-1.15*j,-5.5,90,tx)
        add(ref,"USB5744-I/2G","Microchip","C633621","USB5744-I/2G","Custom:USB5744_VQFN56",x,y,0,pins)
