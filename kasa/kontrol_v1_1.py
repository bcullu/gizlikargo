"""Parca kutulari govdeyle cakisiyor mu? + onizleme gorselleri."""
import kasa_v1_1 as K, cadquery as cq, trimesh, tempfile, numpy as np, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection


def comps(d):
    """(ad, workplane, renk) — govde koordinatinda, gercek olculer."""
    c = []
    gm = cq.Workplane("XY").box(*K.GM, centered=(True, False, False)).translate((K.XA_C, d["y_gm_rear"], d["z_rail"]))
    c.append(("GM67", gm, "#d9734a"))
    pcb = cq.Workplane("XY").box(K.TD[0], K.TD[1], K.TD[2] - K.TD_PIN, centered=(True, True, False)).translate((K.XB_C, 0, d["z_pcb"]))
    c.append(("T-Display PCB+ekran", pcb, "#3aa58a"))
    for sx in (-1, 1):  # pin siralari + DuPont disi govdeleri (pin ucundan 8 mm asagi)
        x = K.XB_C + sx * (K.TD[0] / 2 - 1.3)
        c.append(("pinler", cq.Workplane("XY").box(2.6, 56, K.TD_PIN, centered=(True, True, False)).translate((x, 0, d["z_tip"])), "#2c6e5a"))
        c.append(("DuPont", cq.Workplane("XY").box(2.6, 56, 8.0, centered=(True, True, False)).translate((x, 0, d["z_tip"] - 8.0)), "#7f77dd"))
    ds = cq.Workplane("XY").box(*K.DS, centered=(True, True, False)).translate((K.XA_C, K.Y1 - K.CL - K.DS[1] / 2 - 0.5, K.F))
    c.append(("DS3231", ds, "#ba7517"))
    mot = cq.Workplane("XY").circle(K.MOTOR_D / 2).extrude(3.0).translate((K.XB_C, -18.0, K.F - 1.5))
    sw = cq.Workplane("XY").box(K.SW_W, K.SW_L - 2.0, 4.5, centered=(True, False, False)).translate((K.SW_X, K.Y0, K.F))
    c.append(("anahtar govdesi", sw, "#d4537e"))
    c.append(("kablo kanali (bilek)", cq.Workplane("XZ").circle(2.0).extrude(-12).translate((K.XA1 - 10.0, K.Y0, K.F + 5.4)), "#5f5e5a"))
    c.append(("motor", mot, "#888780"))
    return c


def tm(w):
    fn = tempfile.mktemp(suffix=".stl"); cq.exporters.export(w, fn, tolerance=0.05); return trimesh.load(fn)


def draw(ax, mesh, color):
    v, f, n = mesh.vertices, mesh.faces, mesh.face_normals
    L = np.array([0.3, -0.5, 0.8]); L /= np.linalg.norm(L)
    s = np.clip(n @ L, 0, 1) * 0.55 + 0.45
    c = np.array(matplotlib.colors.to_rgb(color))
    if not hasattr(ax, "_acc"): ax._acc = ([], [])
    ax._acc[0].append(v[f]); ax._acc[1].append(s[:, None] * c)


def flush(ax):
    polys = np.concatenate(ax._acc[0]); cols = np.concatenate(ax._acc[1])
    ax.add_collection3d(Poly3DCollection(polys, facecolors=cols, edgecolor="none", zsort="average"))


def setup(ax, meshes, elev, azim, title):
    allv = np.vstack([m.vertices for m in meshes]); mn, mx = allv.min(0), allv.max(0); c = (mn + mx) / 2; r = (mx - mn).max() / 2
    ax.set_xlim(c[0] - r, c[0] + r); ax.set_ylim(c[1] - r, c[1] + r); ax.set_zlim(c[2] - r, c[2] + r)
    ax.set_box_aspect((1, 1, 1)); ax.view_init(elev, azim); ax.set_proj_type("ortho"); ax.set_axis_off(); ax.set_title(title, fontsize=11)
    flush(ax)


if __name__ == "__main__":
    for J, tag in ((14.0, "J14"), (11.0, "J11")):
        b, d = K.body(J)
        print(f"--- {tag}: govde yuksekligi {d['H']}, GM67 pencere merkezi z={d['z_rail'] + 6.5:.1f}")
        for name, w, _ in comps(d):
            try:
                v = b.intersect(w).val().Volume()
            except Exception:
                v = 0.0
            flag = "OK" if v < 0.5 else "CAKISMA!"
            print(f"  {name:22s} cakisma hacmi {v:7.1f} mm3  {flag}")
    # gorseller (J14, v1.1)
    b, d = K.body(14.0)
    B = tm(b); P = tm(K.plate_final().translate((0, 0, -(K.KAB - K.CEP)))); L = tm(K.lid()[0].translate((0, 0, d["H"])))
    C = [(n, tm(w), col) for n, w, col in comps(d)]
    fig = plt.figure(figsize=(16, 5.4))
    views = [(90, -90, "Üstten, kapak yok: parça yerleşimi"), (35, -130, "Önden-sol: pencere, tetik deliği"), (30, -40, "Arkadan: USB-C, bilek kablosu, yan tuş")]
    for i, (e, a, t) in enumerate(views):
        ax = fig.add_subplot(1, 3, i + 1, projection="3d")
        draw(ax, B, "#9aa0a8")
        for n, m, col in C: draw(ax, m, col)
        setup(ax, [B], e, a, t)
    plt.tight_layout(); plt.savefig("v1_1_yerlesim.png", dpi=110)
    # patlatilmis montaj
    fig = plt.figure(figsize=(9, 8)); ax = fig.add_subplot(111, projection="3d")
    Pm = P.copy(); Pm.apply_translation((0, 0, -22)); Lm = L.copy(); Lm.apply_translation((0, 0, 22))
    draw(ax, Pm, "#8a8f98"); draw(ax, B, "#9aa0a8")
    for n, m, col in C: draw(ax, m, col)
    draw(ax, Lm, "#3aa58a")
    setup(ax, [Pm, B, Lm], 25, -120, "Patlatılmış montaj (J14, v1.1): plaka – gövde – kapak")
    plt.tight_layout(); plt.savefig("v1_1_patlatilmis.png", dpi=110)
    print("gorseller yazildi")
