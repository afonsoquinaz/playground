"""
Makes the source art for the second look of the range. Runs in Blender, no Unreal needed:

    blender -b --python tools/pg2_make_range_assets.py -- <folder for downloads>

Writes to assets_src/range2/ (committed):
  SM_PG2_VaultBlock.glb, SM_PG2_VaultWall.glb   cast concrete with a worn, chipped 45 degree edge
  T_PG2_VaultBlock_D/_N.jpg, T_PG2_VaultWall_D/_N.jpg   stains, bug holes, damp foot (DirectX normals)
  SM_PG2_Horizon.glb     sky dome and two lines of low hills, drawn as silhouettes
  T_PG2_Ground_D/_N.jpg  4 m tile;  T_PG2_Macro.jpg  40 m tile (R tone, G damp and dirt, B wear)

Grain comes from two Poly Haven scans (CC0, https://polyhaven.com/license); everything else is
generated here with fixed seeds, so a second run gives the same files.
"""
import os
import subprocess
import sys

import bmesh
import bpy
import numpy as np

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(REPO, "assets_src", "range2")
RAW = sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv else os.path.join(REPO, "third_party", "polyhaven")
URL = "https://dl.polyhaven.org/file/ph-assets/Textures/jpg/2k/{0}/{0}_diff_2k.jpg"
LUM = np.array([0.2126, 0.7152, 0.0722])


# ------------------------------------------------------------------ images
def load_lum(ph_id):
    """Linear luminance of a scan divided by its own large-scale tone: grain with mean 1, still tiling."""
    path = os.path.join(RAW, f"{ph_id}_diff_2k.jpg")
    if not os.path.exists(path):
        os.makedirs(RAW, exist_ok=True)
        subprocess.run(["curl", "-fsSL", "--retry", "3", "-o", path, URL.format(ph_id)], check=True)
    img = bpy.data.images.load(path)
    w, h = img.size
    px = np.empty(w * h * 4, np.float32)
    img.pixels.foreach_get(px)
    bpy.data.images.remove(img)
    s = px.reshape(h, w, 4)[..., :3]
    lum = np.where(s <= 0.04045, s / 12.92, ((s + 0.055) / 1.055) ** 2.4) @ LUM
    return np.clip(lum / blur(lum, 60), 0.62, 1.6)      # drop the scan's few big holes: they give the tile away


def blur(a, sigma):
    """Gaussian blur that wraps round, so tiles stay tiles."""
    fy, fx = np.fft.fftfreq(a.shape[0])[:, None], np.fft.rfftfreq(a.shape[1])[None]
    return np.fft.irfft2(np.fft.rfft2(a) * np.exp(-2 * (np.pi * sigma) ** 2 * (fx ** 2 + fy ** 2)), a.shape)


def noise(shape, period_px, seed, stretch=(1.0, 1.0), power=1.6):
    """Tiling cloud noise, 0..1 (rank-free, clipped at 2 sigma). stretch > 1 lengthens it on that axis (y, x)."""
    rng = np.random.default_rng(seed)
    fy = np.fft.fftfreq(shape[0])[:, None] * stretch[0]
    fx = np.fft.rfftfreq(shape[1])[None] * stretch[1]
    f = np.sqrt(fx ** 2 + fy ** 2)
    amp = 1 / np.maximum(f, 1 / period_px) ** power
    amp[0, 0] = 0
    n = np.fft.irfft2(np.fft.rfft2(rng.standard_normal(shape)) * amp, shape)
    return np.clip(n / n.std() / 4 + 0.5, 0, 1)


def smooth(a, lo, hi):
    t = np.clip((a - lo) / (hi - lo), 0, 1)
    return t * t * (3 - 2 * t)


def save(name, rgb, quality=92):
    """rgb: display-ready 0..1, row 0 at the TOP."""
    h, w, _ = rgb.shape
    img = bpy.data.images.new(name, w, h, alpha=False)
    img.colorspace_settings.name = "Non-Color"
    px = np.ones((h, w, 4), np.float32)
    px[..., :3] = np.clip(rgb[::-1], 0, 1)
    img.pixels.foreach_set(px.ravel())
    scene = bpy.context.scene
    scene.view_settings.view_transform = "Raw"
    scene.render.image_settings.file_format = "JPEG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.image_settings.quality = quality
    path = os.path.join(OUT, name + ".jpg")
    img.save_render(path, scene=scene)
    print("wrote", path, os.path.getsize(path) // 1024, "KB")


def srgb(lin):
    lin = np.clip(lin, 0, 1)
    return np.where(lin <= 0.0031308, lin * 12.92, 1.055 * lin ** (1 / 2.4) - 0.055)


def normal_dx(height_cm, cm_per_px, wrap=True):
    """DirectX normal map (green down) from a height field in cm; row 0 is the top."""
    if wrap:
        dx = (np.roll(height_cm, -1, 1) - np.roll(height_cm, 1, 1)) / (2 * cm_per_px)
        dy = (np.roll(height_cm, -1, 0) - np.roll(height_cm, 1, 0)) / (2 * cm_per_px)
    else:
        dy, dx = np.gradient(height_cm, cm_per_px)
    n = np.stack([-dx, -dy, np.ones_like(dx)], -1)
    return n / np.linalg.norm(n, axis=-1, keepdims=True) * 0.5 + 0.5


def pits(shape, cm_per_px, count, r_cm, seed, wrap):
    """Bug holes left by air in the cast: depth mask 0..1."""
    rng = np.random.default_rng(seed)
    out = np.zeros(shape)
    for _ in range(count):
        r = (r_cm[0] + (r_cm[1] - r_cm[0]) * rng.random() ** 4) / cm_per_px
        cy, cx = rng.random() * shape[0], rng.random() * shape[1]
        k = int(np.ceil(r * 1.6)) + 1
        ys, xs = np.arange(int(cy) - k, int(cy) + k + 1), np.arange(int(cx) - k, int(cx) + k + 1)
        squash = 0.7 + 0.6 * rng.random()
        d = np.hypot((ys[:, None] - cy) * squash, xs[None] - cx) / r
        v = smooth(1 - d, 0.0, 0.45)
        if wrap:
            iy, ix = ys % shape[0], xs % shape[1]
        else:
            oky, okx = (ys >= 0) & (ys < shape[0]), (xs >= 0) & (xs < shape[1])
            iy, ix, v = ys[oky], xs[okx], v[oky][:, okx]
        g = np.ix_(iy, ix)
        out[g] = np.maximum(out[g], v)
    return out


def ground_textures(grain_a, grain_b):
    n = 2048
    px = 400.0 / n                                   # cm per pixel on the 4 m tile
    # Two scans at their real size (2 m each: twice across), offset so their repeats differ.
    half = lambda a: np.tile(a[::2, ::2], (2, 2))
    g = half(grain_a) ** 0.9 * np.roll(half(grain_b), (333, 777), (0, 1)) ** 0.5
    mottled = noise((n, n), 260, 11)
    fine = noise((n, n), 14, 12, power=0.8)
    p = pits((n, n), px, 900, (0.12, 0.9), 13, True)
    tone = g * (0.86 + 0.28 * mottled) * (0.93 + 0.14 * fine) * (1 - 0.55 * p)
    tone /= tone.mean()
    # Worn high spots show pale cement, hollows hold warmer dust.
    warm = noise((n, n), 420, 14)[..., None]
    tint = np.array([1.0, 0.985, 0.965]) * (1 - warm) + np.array([1.0, 0.955, 0.90]) * warm
    alb = np.array([0.33, 0.315, 0.305]) * tone[..., None] * tint / tint.mean((0, 1))
    save("T_PG2_Ground_D", srgb(alb))
    h = 0.10 * (blur(g, 0.8) - 1) + 0.09 * fine + 0.22 * noise((n, n), 90, 15) - 0.28 * p
    save("T_PG2_Ground_N", normal_dx(h, px))
    m = 1024
    tone40 = noise((m, m), 500, 21, (1.0, 1.7))      # long lazy patches, as in the reference
    damp = smooth(noise((m, m), 160, 22), 0.62, 0.86)
    wear = noise((m, m), 60, 23, power=1.2)
    save("T_PG2_Macro", np.stack([tone40, damp, wear], -1), 90)


# ------------------------------------------------------------------ cast blocks
def face_regions(dx, dy, dz):
    """Atlas in cm: side pairs stacked, top beside them. face -> (u0, v0, axis for u, sign, axis for v)."""
    w = max(dy, dx)
    return {
        "-x": (0, 0, 1, 1, 2), "+x": (0, dz, 1, -1, 2),
        "+z": (0, 2 * dz, 1, 1, 0),
        "-y": (w, 0, 0, -1, 2), "+y": (w, dz, 0, 1, 2),
        "-z": (w, 2 * dz, 0, 1, 1),
    }, (w + dx, 2 * dz + max(dx, 1))


def axis_steps(size, fine=0.9, edge=7.0, coarse=1.6):
    half = size / 2
    edge = min(edge, half)
    e = np.arange(0, edge, fine)
    inner = np.linspace(-half + edge, half - edge, max(2, int(np.ceil((size - 2 * edge) / coarse)) + 1)) \
        if half > edge else np.array([0.0])
    return np.unique(np.round(np.concatenate([-half + e, inner, half - e]), 4))


def cast_block(name, size, grain_a, grain_b, seed):
    dims = np.array(size, float)                     # cm: x depth, y length, z height
    half = dims / 2
    regions, (aw, ah) = face_regions(*dims)
    atlas = max(aw, ah)
    steps = [axis_steps(d, coarse=(3.2 if i != 1 else 2.2)) for i, d in enumerate(dims)]
    rng = np.random.default_rng(seed)

    # Chamfer width along each of the 12 edges: a 2.2 cm fillet strip, uneven wear and a few chips.
    def edge_profile(length):
        t = np.linspace(0, 1, 512)
        c = 2.4 + 0.22 * np.interp(t, np.linspace(0, 1, 40), rng.standard_normal(40)) \
            + 0.10 * np.interp(t, np.linspace(0, 1, 200), rng.standard_normal(200))
        for _ in range(max(1, int(length / 60))):
            pos, w, d = rng.random(), (1.2 + 4.5 * rng.random() ** 2) / length, 0.5 + 2.4 * rng.random() ** 3
            c += d * np.clip(1 - ((t - pos) / w) ** 2, 0, 1) ** 0.7
        return np.clip(c, 1.0, 6.5)

    edges = []
    for a, b in ((0, 1), (0, 2), (1, 2)):
        along = 3 - a - b
        for sa in (-1, 1):
            for sb in (-1, 1):
                foot = (b == 2 and sb == -1)          # the edge on the ground stays sharp
                edges.append((a, sa, b, sb, along, None if foot else edge_profile(dims[along])))

    def wear(p):
        """Push points outside the worn edges back in, symmetrically."""
        p = p.copy()
        for _ in range(2):
            for a, sa, b, sb, along, prof in edges:
                if prof is None:
                    continue
                c = np.interp(p[:, along] / dims[along] + 0.5, np.linspace(0, 1, 512), prof)
                d = (p[:, a] * sa - half[a]) + (p[:, b] * sb - half[b]) + c
                push = np.maximum(d, 0) / 2
                p[:, a] -= sa * push
                p[:, b] -= sb * push
        return p

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    for face, (u0, v0, ua, us, va) in regions.items():
        fa, fs = "xyz".index(face[1]), -1 if face[0] == "-" else 1
        us_, vs_ = steps[ua], steps[va]
        if face == "-z":
            us_, vs_ = np.array([-half[ua], half[ua]]), np.array([-half[va], half[va]])
        uu, vv = np.meshgrid(us_, vs_, indexing="ij")
        p = np.zeros((uu.size, 3))
        p[:, ua], p[:, va], p[:, fa] = uu.ravel(), vv.ravel(), fs * half[fa]
        q = wear(p) if face != "-z" else p
        q[:, 2] += half[2]                            # pivot on the ground
        verts = [bm.verts.new(v) for v in q]
        U = (u0 + p[:, ua] * us + half[ua]) / atlas
        V = 1 - (v0 + (half[va] - p[:, va])) / atlas  # v grows upwards in Blender
        nu, nv = uu.shape
        want = np.zeros(3)
        want[fa] = fs
        e1, e2 = np.eye(3)[ua], np.eye(3)[va]
        flip = np.dot(np.cross(e1, e2), want) < 0
        for i in range(nu - 1):
            for j in range(nv - 1):
                idx = [i * nv + j, (i + 1) * nv + j, (i + 1) * nv + j + 1, i * nv + j + 1]
                idx = idx[::-1] if flip else idx
                f = bm.faces.new([verts[k] for k in idx])
                f.smooth = True
                for loop, k in zip(f.loops, idx):
                    loop[uv_layer].uv = (U[k], V[k])
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.02)
    bmesh.ops.dissolve_degenerate(bm, dist=0.005, edges=bm.edges)
    me = bpy.data.meshes.new(name)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    me.transform(__import__("mathutils").Matrix.Scale(0.01, 4))  # metres
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    print(name, len(me.polygons), "triangles")

    # Paint the atlas, region by region, at real scale.
    n = 2048
    cpp = atlas / n
    alb, hgt = np.full((n, n, 3), 0.3), np.zeros((n, n))
    for k, (face, (u0, v0, ua, us, va)) in enumerate(regions.items()):
        w, h = dims[ua], dims[va]
        x0, y0 = int(u0 / cpp), int(v0 / cpp)
        rw, rh = min(int(np.ceil(w / cpp)), n - x0), min(int(np.ceil(h / cpp)), n - y0)
        if rw <= 0 or rh <= 0 or face == "-z":
            continue
        yy, xx = np.mgrid[0:rh, 0:rw] * cpp           # cm from the top left of the face
        s = seed * 100 + k
        scan = lambda a, o: a[((yy / 200 * 2048 + o) % 2048).astype(int), ((xx / 200 * 2048 + 2 * o) % 2048).astype(int)]
        grain = scan(grain_a, 311 * k) ** 0.7 * scan(grain_b, 97 * k + 500) ** 0.5
        cloud = noise((rh, rw), 60 / cpp, s + 1)
        hole = pits((rh, rw), cpp, int(w * h / 38), (0.12, 0.85), s + 2, False)
        tone = grain * (0.80 + 0.40 * cloud) * (1 - 0.72 * hole)
        col = np.broadcast_to(np.array([0.345, 0.325, 0.292]), (rh, rw, 3)).copy()
        if face != "+z":
            # Rain runs: wide soft streaks from the top edge that thin out on the way down.
            streak = noise((1, rw), 26 / cpp, s + 3)[0] * 0.65 + noise((1, rw), 6 / cpp, s + 4)[0] * 0.35
            wob = noise((rh, rw), 40 / cpp, s + 5, (5.0, 1.0))
            run = smooth(streak[None] * 0.7 + wob * 0.3, 0.46, 0.74) * np.clip(1.15 - yy / h, 0.15, 1)
            tone *= 1 - 0.42 * run
            lift = noise((rh, rw), 90 / cpp, s + 6, (0.4, 1.4))   # lines between pours
            tone *= 0.93 + 0.14 * lift
            foot = np.clip(1 - (h - yy) / (9 + 14 * cloud), 0, 1) ** 1.3
            col = col * (1 - 0.62 * foot[..., None]) + np.array([0.060, 0.062, 0.036]) * 0.62 * foot[..., None]
            tone *= 1 - 0.25 * foot
        else:
            tone *= 1.14
        edge = np.minimum.reduce([xx, w - xx, yy, np.where(np.full_like(yy, face == "+z"), h - yy, 99)])
        rub = np.clip(1 - edge / (2.4 + 2.5 * cloud), 0, 1)
        tone = tone * (1 + 0.32 * rub)
        alb[y0:y0 + rh, x0:x0 + rw] = col * tone[..., None]
        hgt[y0:y0 + rh, x0:x0 + rw] = 0.07 * (blur(grain, 1) - 1) + 0.16 * noise((rh, rw), 9 / cpp, s + 7) - 0.32 * hole
    save(f"T_{name[3:]}_D", srgb(alb))
    save(f"T_{name[3:]}_N", normal_dx(hgt, cpp, wrap=False))
    return ob


# ------------------------------------------------------------------ horizon
def horizon():
    """One mesh, three material slots: 0 dome, 1 near hills, 2 far hills. Unlit in Unreal."""
    bm = bmesh.new()
    n = 720
    ang = np.linspace(0, 2 * np.pi, n, endpoint=False)

    def ridge(radius, base, amp, seed, slot):
        rng = np.random.default_rng(seed)
        h = np.zeros(n)
        for k in range(2, 90):                       # periodic, so the ring closes
            h += rng.standard_normal() / k ** 1.25 * np.cos(k * ang + rng.random() * 2 * np.pi)
        h = (h - h.min()) / (h.max() - h.min())
        h = base + amp * h ** 1.4
        top = [bm.verts.new((radius * np.cos(a), radius * np.sin(a), z)) for a, z in zip(ang, h)]
        low = [bm.verts.new((radius * np.cos(a), radius * np.sin(a), -60)) for a in ang]
        for i in range(n):
            j = (i + 1) % n
            f = bm.faces.new((low[j], low[i], top[i], top[j]))   # faces the middle
            f.material_index = slot

    ridge(9300, 25, 135, 5, 1)
    ridge(9700, 60, 235, 9, 2)
    rows = [bm.verts.new((0, 0, 11000))]
    prev = None
    for el in np.radians([75, 60, 45, 32, 22, 14, 8, 4, 1.5, 0, -2]):
        ring = [bm.verts.new((11000 * np.cos(el) * np.cos(a), 11000 * np.cos(el) * np.sin(a), 11000 * np.sin(el)))
                for a in ang[::8]]
        m = len(ring)
        for i in range(m):
            j = (i + 1) % m
            bm.faces.new((ring[i], ring[j], rows[0]) if prev is None else (ring[i], ring[j], prev[j], prev[i]))
        prev = ring
    # Dome faces must look inwards.
    for f in bm.faces:
        if f.material_index == 0:
            f.smooth = True
            f.normal_update()
            if f.normal.dot(f.calc_center_median()) > 0:
                f.normal_flip()
    me = bpy.data.meshes.new("SM_PG2_Horizon")
    bm.to_mesh(me)
    bm.free()
    for m in ("Sky", "HillsNear", "HillsFar"):
        me.materials.append(bpy.data.materials.new(m))
    ob = bpy.data.objects.new("SM_PG2_Horizon", me)
    bpy.context.collection.objects.link(ob)
    print("horizon", len(me.polygons), "faces")
    return ob


def export(ob):
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    path = os.path.join(OUT, ob.name + ".glb")
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True, export_yup=True,
                              export_materials="EXPORT", export_normals=True, export_tangents=False)
    print("wrote", path, os.path.getsize(path) // 1024, "KB")


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    a, b = load_lum("concrete_floor_worn_02"), load_lum("garage_floor")
    ground_textures(a, b)
    export(cast_block("SM_PG2_VaultBlock", (120, 250, 100), a, b, 3))
    export(cast_block("SM_PG2_VaultWall", (35, 300, 90), a, b, 4))
    export(horizon())
