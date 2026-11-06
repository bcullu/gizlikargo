"""GizliKargo el ustu okuyucu — kasa v1.1 (sag el).
Eksenler (takiliyken): X = el genisligi (-X basparmak tarafi), Y = parmak yonu (+Y ileri/pencere), Z = yukari.
Tum olculer mm. Parametreleri degistirip yeniden calistirin:  python3 kasa_v1.py
"""
import cadquery as cq
import os, sys

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "stl_v1_1")
os.makedirs(OUT, exist_ok=True)

# ---------------- Parametreler ----------------
INSERT_D = 4.0          # M3 isil gomme somun icin delik (M2 ise 3.2)
INSERT_DEPTH = 6.0
SCREW_D = 3.4           # M3 vida gecis deligi
T = 2.0                 # duvar
F = 2.5                 # taban
CL = 0.5                # parca cevresi bosluk (tek taraf)

GM = (28.0, 50.0, 13.0)     # GM67: W, L, H  (pencere dar on yuzde)
TD = (26.0, 62.0, 15.0)     # T-Display-S3: W, L, H (pin ucundan ekran ustune)
TD_PIN = 8.5                # pin ucu -> PCB alti
TD_USB_Z = 10.0             # pin ucu -> USB-C merkezi
TD_SCREEN_L = 56.0
DS = (22.0, 44.0, 10.0)     # DS3231
MOTOR_D = 10.0

# --- v1.1 degisiklikleri ---
RAIL_DROP = 1.3             # GM67 raylari 1.3 mm alcaldi (kapak havada kaliyordu)
LID_RELIEF = 0.8            # kapak altinda kart bolmesi uzerinde rahatlama cebi
INSERT_CHAMFER = 0.6        # insert agzinda tasan plastik icin havsa
SCREEN_WIN_L = 45.0         # kapak ekran penceresi uzunlugu
SCREEN_MARGIN_USB = 6.0     # kart USB ucundan ekran camina mesafe (62-56)
# acma/kapama surgulu anahtar: arka duvar, sol bolme
SW_X = -22.0                # anahtar merkezi X
SW_W = 6.0                  # anahtar govde genisligi (duvar boyunca)
SW_L = 11.5                 # surgu + govde + lehim uclari (duvara dik)
SW_SLOT = (5.0, 3.6)        # surgu acikligi (X genislik, Z yukseklik) — surgu boyutu DOGRULANMADI
SW_SLOT_Z = 2.4             # surgu merkezi, taban ustunden

# bay yerlesimi
BAY_A_W = GM[0] + 2 * CL            # 29  (basparmak tarafi, GM67)
BAY_B_W = TD[0] + 2 * CL            # 27  (kart)
P = 2.0                             # ara duvar
L_IN = TD[1] + 0.6                  # 62.6
IN_W = BAY_A_W + P + BAY_B_W        # 58
XA0, XA1 = -IN_W / 2, -IN_W / 2 + BAY_A_W      # -29 .. 0
XB0, XB1 = XA1 + P, IN_W / 2                   # 2 .. 29
XA_C = (XA0 + XA1) / 2                         # -14.5
XB_C = (XB0 + XB1) / 2                         # 15.5
Y0, Y1 = -L_IN / 2, L_IN / 2                   # ±31.3
OUT_W, OUT_L = IN_W + 2 * T, L_IN + 2 * T      # 62 x 66.6
POST_R = 4.0
POSTS = [(sx * (OUT_W / 2 + 1.5), sy * (OUT_L / 2 + 1.5)) for sx in (-1, 1) for sy in (-1, 1)]

# plaka
R_EL = 90.0            # el sirti kavis yaricapi (ic yuzey)
KAB = 3.0              # kabuk kalinligi
PL_W, PL_L = 84.0, 80.0
PAD_W, PAD_L = 77.0, 78.0
CEP = 0.6              # govde oturma cebi derinligi
CIRT = 25.0

LID_T = 2.2


def outline(h, off=0.0):
    """Govde dis hatti: yuvarlatilmis dikdortgen + 4 kose direk."""
    s = cq.Workplane("XY").rect(OUT_W + 2 * off, OUT_L + 2 * off).extrude(h)
    try:
        s = s.edges("|Z").fillet(3.0)
    except Exception:
        pass
    for (px, py) in POSTS:
        s = s.union(cq.Workplane("XY").circle(POST_R + off).extrude(h).translate((px, py, 0)))
    return s


def tri_rail_x(x_wall, inward, z_top, y0, y1, w=2.0, d=2.0):
    """X duvarina yaslanan ucgen kesitli raf (45° alt pah, destek gerektirmez)."""
    pts = [(x_wall, z_top), (x_wall + inward * w, z_top), (x_wall, z_top - d)]
    return cq.Workplane("XZ").polyline(pts).close().extrude(-(y1 - y0)).translate((0, y0, 0))


def tri_rail_y(y_wall, inward, z_top, x0, x1, w=2.0, d=2.0):
    """Y duvarina yaslanan ucgen kesitli raf."""
    pts = [(y_wall, z_top), (y_wall + inward * w, z_top), (y_wall, z_top - d)]
    return cq.Workplane("YZ").polyline(pts).close().extrude(x1 - x0).translate((x0, 0, 0))


def body(J):
    """J = pin ucu altinda kablo payi (DuPont disi jumper: 14, 90° disi header/direkt lehim: 9)."""
    z_tip = F + J
    z_pcb = z_tip + TD_PIN
    z_top = z_tip + TD[2]
    H = z_top + 0.3                       # ic tavan = govde ust kenari
    z_rail = H - GM[2] - 0.5 - RAIL_DROP  # GM67 alt yuzu
    assert z_rail >= F + DS[2] + 0.5, "DS3231 GM67 altina sigmiyor; J'yi artirin"

    b = outline(H)
    # baylar
    b = b.cut(cq.Workplane("XY").box(BAY_A_W, L_IN, H, centered=(True, True, False)).translate((XA_C, 0, F)))
    b = b.cut(cq.Workplane("XY").box(BAY_B_W, L_IN, H, centered=(True, True, False)).translate((XB_C, 0, F)))

    # --- Bay A: GM67 raylari + arka stop kolonlari ---
    y_gm_rear = Y1 - CL - GM[1]           # GM67 arka yuzu
    y_rail_end = y_gm_rear - 0.5
    b = b.union(tri_rail_x(XA0, +1, z_rail, y_rail_end, Y1))
    b = b.union(tri_rail_x(XA1, -1, z_rail, y_rail_end, Y1))
    for xs in (XA0, XA1 - 2.0):
        b = b.union(cq.Workplane("XY").box(2.0, 2.0, z_rail + 3.0 - F, centered=(False, False, False))
                    .translate((xs, y_rail_end - 2.0, F)))
    # on pencere (ic 26 x 11.5, dista 45° genisleyen agiz)
    zc = z_rail + GM[2] / 2
    b = b.cut(cq.Workplane("XY").box(26.0, 6.0, 11.5).translate((XA_C, Y1 + T / 2, zc)))
    agiz = (cq.Workplane("XZ", origin=(XA_C, Y1 + T + 0.2, zc)).rect(30.5, 15.5)
            .workplane(offset=1.2).rect(26.0, 11.5).loft(combine=True))
    b = b.cut(agiz)
    # titresim motoru cebi: kart bolmesinin tabani, pin siralari arasinda (anahtara yer acmak icin tasindi)
    b = b.cut(cq.Workplane("XY").circle(MOTOR_D / 2 + 0.3).extrude(1.5).translate((XB_C, -18.0, F - 1.5)))
    # acma/kapama anahtari: arka duvarda surgu acikligi + distan 1 mm cukur (surgu disari uzansin) + iki kilavuz kaburga
    zs = F + SW_SLOT_Z
    b = b.cut(cq.Workplane("XY").box(SW_SLOT[0], T + 2, SW_SLOT[1]).translate((SW_X, Y0 - T / 2, zs)))
    b = b.cut(cq.Workplane("XY").box(SW_W + 3.0, 2.0, SW_SLOT[1] + 3.0).translate((SW_X, Y0 - T - 0.0, zs)))
    for sx in (-1, 1):
        b = b.union(cq.Workplane("XY").box(1.2, SW_L - 1.5, 5.0, centered=(True, False, False))
                    .translate((SW_X + sx * (SW_W / 2 + 0.2 + 0.6), Y0, F)))
    # bilek kablosu: arka duvar deligi + kablo bagi koprusu
    xk = XA1 - 10.0
    b = b.cut(cq.Workplane("XZ").circle(2.25).extrude(-(T + 2)).translate((xk, Y0 - T - 1, F + 5.4)))
    for dx in (-3.5, 3.5):
        b = b.union(cq.Workplane("XY").box(1.5, 1.5, 2.2, centered=(True, True, False)).translate((xk + dx, Y0 + 4.5, F)))
    b = b.union(cq.Workplane("XY").box(8.5, 1.5, 1.2, centered=(True, True, False)).translate((xk, Y0 + 4.5, F + 2.2)))
    # tetik kablosu: -X duvari, onde, alcak
    b = b.cut(cq.Workplane("YZ").circle(1.6).extrude(T + 2).translate((XA0 - T - 1, 16.0, F + 4.0)))
    # ara duvar alt gecidi (Bay B -> Bay A arka bolge)
    b = b.cut(cq.Workplane("XY").box(P + 1.0, 12.0, 7.0, centered=(True, True, False)).translate((XA1 + P / 2, -22.0, F)))

    # --- Bay B: kart uc raflari ---
    b = b.union(tri_rail_y(Y1, -1, z_pcb, XB0, XB1))
    usb_w = 13.0
    b = b.union(tri_rail_y(Y0, +1, z_pcb, XB0, XB_C - usb_w / 2))
    b = b.union(tri_rail_y(Y0, +1, z_pcb, XB_C + usb_w / 2, XB1))
    # USB-C acikligi (arka duvar)
    b = b.cut(cq.Workplane("XY").box(usb_w, T + 2, 9.0).translate((XB_C, Y0 - T / 2, z_tip + TD_USB_Z)))

    # --- Direkler: ustten kapak, alttan plaka insert delikleri ---
    for (px, py) in POSTS:
        b = b.cut(cq.Workplane("XY").circle(INSERT_D / 2).extrude(INSERT_DEPTH + 1).translate((px, py, H - INSERT_DEPTH)))
        b = b.cut(cq.Workplane("XY").circle(INSERT_D / 2).workplane(offset=INSERT_CHAMFER + 0.01)
                  .circle(INSERT_D / 2 + INSERT_CHAMFER).loft().translate((px, py, H - INSERT_CHAMFER)))
        b = b.cut(cq.Workplane("XY").circle(INSERT_D / 2).extrude(INSERT_DEPTH + 1).translate((px, py, -1)))
    dims = dict(H=H, z_tip=z_tip, z_pcb=z_pcb, z_top=z_top, z_rail=z_rail, y_gm_rear=y_gm_rear)
    return b, dims


def lid():
    k = outline(LID_T)
    y_board_rear = Y0 + 0.3
    # ekran camin ortasina hizali 45 mm pencere
    screen_c = y_board_rear + SCREEN_MARGIN_USB + TD_SCREEN_L / 2
    k = k.cut(cq.Workplane("XY").box(23.5, SCREEN_WIN_L, 10).translate((XB_C, screen_c, 0)))
    # alt yuzde kart bolmesi uzerinde rahatlama cebi
    k = k.cut(cq.Workplane("XY").box(BAY_B_W, L_IN, LID_RELIEF, centered=(True, True, False)).translate((XB_C, 0, 0)))
    for (px, py) in POSTS:
        k = k.cut(cq.Workplane("XY").circle(SCREW_D / 2).extrude(10).translate((px, py, -1)))
    return k, screen_c


def plate():
    # ic yuzey: R_EL silindir (ekseni Y, z=-R_EL) -> tepe z=0; dis kabuk tepe z=KAB
    ic = cq.Workplane("XZ").circle(R_EL).extrude(PL_L / 2 + 5, both=True).translate((0, 0, -R_EL))
    dis = cq.Workplane("XZ").circle(R_EL + KAB).extrude(PL_L / 2, both=True).translate((0, 0, -R_EL))
    kutu = cq.Workplane("XY").box(PL_W, PL_L, 40).translate((0, 0, KAB - 20))
    kabuk = dis.intersect(kutu).cut(ic)
    pad = cq.Workplane("XY").box(PAD_W, PAD_L, 30).translate((0, 0, KAB - 15)).cut(ic)
    p = kabuk.union(pad)
    # govde oturma cebi
    cep = outline(CEP + 1, off=0.3).translate((0, 0, KAB - CEP))
    p = p.cut(cep)
    # kayis yariklari (pad icinden gecer)
    for sx in (-1, 1):
        p = p.cut(cq.Workplane("XY").slot2D(CIRT + 2.0, 4.0, angle=90).extrude(60).translate((sx * (OUT_W / 2 + 4.5), 0, -30)))
    return p


def plate_final():
    p = plate()
    # alttan vida delikleri (direklere): gecis deligi + ustte 3 mm malzeme birakan havsa
    for (px, py) in POSTS:
        p = p.cut(cq.Workplane("XY").circle(SCREW_D / 2).extrude(60).translate((px, py, -30)))
        p = p.cut(cq.Workplane("XY").circle(3.3).extrude(40).translate((px, py, KAB - 3.0 - 40)))
    # arka kenar: bilek manseti TPU serit delikleri
    for sx in (-1, 1):
        p = p.cut(cq.Workplane("XY").circle(1.6).extrude(60).translate((sx * 15.0, -PL_L / 2 + 3.5, -30)))
    return p


def export(w, name, rot=None):
    if rot:
        w = w.rotate((0, 0, 0), rot[0], rot[1])
    bb = w.val().BoundingBox()
    w = w.translate((0, 0, -bb.zmin))
    fn = os.path.join(OUT, name)
    cq.exporters.export(w, fn, tolerance=0.02, angularTolerance=0.1)
    bb = w.val().BoundingBox()
    print(f"{name:34s} {bb.xlen:6.1f} x {bb.ylen:6.1f} x {bb.zlen:5.1f} mm")
    return w


if __name__ == "__main__":
    pl = plate_final()
    export(pl, "1_plaka.stl", rot=((1, 0, 0), 90))          # arka kenar tablada, dik baski
    ld, sc = lid()
    print("ekran penceresi Y:", round(sc - SCREEN_WIN_L / 2, 1), "..", round(sc + SCREEN_WIN_L / 2, 1))
    export(ld, "3_kapak.stl", rot=((1, 0, 0), 180))      # ust yuzu tablada, rahatlama cebi yukari
    for J, tag in ((14.0, "J14_dupont"), (11.0, "J11_dusuk")):
        b, d = body(J)
        export(b, f"2_govde_{tag}.stl")
        print("   ", {k: round(v, 1) for k, v in d.items()})
        if J == 14.0:
            montaj = pl.union(b.translate((0, 0, KAB - CEP))).union(ld.translate((0, 0, KAB - CEP + d["H"])))
            export(montaj, "onizleme_montaj_J14.stl")
