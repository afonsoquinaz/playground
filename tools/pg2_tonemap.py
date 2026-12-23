#!/usr/bin/env python3
"""
Works out scene colours from the reference picture, so that the range is not tuned by eye.

It holds a numpy copy of Unreal's default filmic tone curve (TonemapCommon.ush, default film
settings), written from memory of the published shader and checked only for plausibility
(mid grey stays near mid grey, monotonic, whites roll off). It is therefore a starting point: the real check is the
measurement unreal_scripts/pg2_look_test.py makes on the Mac, which corrects the exposure.

    python3 tools/pg2_tonemap.py        prints and writes unreal_scripts/pg2_look_params.json
"""
import json
import os

import numpy as np

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

SRGB_AP1 = np.array([[0.61309740, 0.33952315, 0.04737945],
                     [0.07019372, 0.91635388, 0.01345240],
                     [0.02061559, 0.10956977, 0.86981463]])
AP1_SRGB = np.linalg.inv(SRGB_AP1)
AP1_LUM = np.array([0.27222872, 0.67408177, 0.05368952])


def srgb_to_lin(c):
    c = np.asarray(c, float)
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def lin_to_srgb(c):
    c = np.clip(c, 0, 1)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - 0.055)


def film(x):
    """Scene linear sRGB (exposure 1) -> display linear sRGB. Last axis is RGB."""
    slope, toe, shoulder, black, white = 0.88, 0.55, 0.26, 0.0, 0.04
    c = np.maximum(np.asarray(x, float) @ SRGB_AP1.T, 1e-7)
    lum = (c @ AP1_LUM)[..., None]
    c = np.maximum(lum + (c - lum) * 0.96, 1e-7)
    toe_s, sh_s = 1 + black - toe, 1 + white - shoulder
    if toe > 0.8:
        toe_m = (1 - toe) / slope - 0.733
    else:
        bt = (0.18 + black) / toe_s - 1
        toe_m = np.log10(0.18) - 0.5 * np.log((1 + bt) / (1 - bt)) * (toe_s / slope)
    straight_m = (1 - toe) / slope - toe_m
    sh_m = shoulder / slope - straight_m
    lg = np.log10(c)
    st = slope * (lg + straight_m)
    t = -black + 2 * toe_s / (1 + np.exp(-2 * slope / toe_s * (lg - toe_m)))
    s = (1 + white) - 2 * sh_s / (1 + np.exp(2 * slope / sh_s * (lg - sh_m)))
    t = np.where(lg < toe_m, t, st)
    s = np.where(lg > sh_m, s, st)
    k = np.clip((lg - toe_m) / (sh_m - toe_m), 0, 1)
    k = 1 - k if sh_m < toe_m else k
    k = (3 - 2 * k) * k * k
    o = t + (s - t) * k
    lum = (o @ AP1_LUM)[..., None]
    o = np.maximum(lum + (o - lum) * 0.93, 0)
    return np.clip(o @ AP1_SRGB.T, 0, 1)


def scene_for(srgb255):
    """Scene linear colour that the curve shows as this 0-255 sRGB colour (fixed point search)."""
    want = srgb_to_lin(np.asarray(srgb255, float) / 255)
    x = want.copy()
    for _ in range(400):
        x = np.clip(x * ((want + 1e-4) / (film(x[None])[0] + 1e-4)) ** 0.6, 1e-5, 60)
    return x


# Colours read off docs/reference_look.webp (median of small patches, see docs/REVIEW.md).
REF = {
    "sky_top": (173, 195, 226), "sky_mid": (194, 211, 233), "sky_horizon": (214, 221, 230),
    "sky_sunside": (231, 234, 238),
    "ridge": (194, 201, 215), "ground_near": (163, 152, 145), "ground_far": (170, 164, 164),
    "ground_shadow": (62, 65, 71),
}

if __name__ == "__main__":
    out = {k: [round(float(v), 4) for v in scene_for(c)] for k, c in REF.items()}
    x = np.linspace(0.001, 8, 400)
    y = film(np.stack([x] * 3, -1))[:, 1]
    assert (np.diff(y) >= -1e-9).all(), "tone curve is not monotonic"
    print("mid grey 0.18 ->", film(np.array([[0.18] * 3]))[0].round(3))
    for k, v in out.items():
        print(f"{k:14s} display {REF[k]} -> scene {v}")

    sun_pitch = 35.0
    albedo = np.array([0.33, 0.315, 0.305])          # weathered light concrete
    lit, shade = np.array(out["ground_near"]), np.array(out["ground_shadow"])
    e_sky = shade * np.pi / albedo
    e_sun = (lit - shade) * np.pi / albedo / np.sin(np.radians(sun_pitch))
    # What the dome alone would give on flat ground (cosine-weighted mean of the gradient).
    top, mid, hor = (np.array(out[k]) for k in ("sky_top", "sky_mid", "sky_horizon"))
    s = np.linspace(0, 1, 500)                       # sin(elevation)
    grad = np.where(s[:, None] < 0.12, hor + (mid - hor) * (s[:, None] / 0.12),
                    mid + (top * 0.85 - mid) * np.clip((s[:, None] - 0.12) / 0.5, 0, 1))
    e_dome = 2 * np.pi * np.trapezoid(grad * s[:, None], s, axis=0)
    params = {
        "_note": "Made by tools/pg2_tonemap.py from the reference picture. Scene colours at exposure 1.",
        "sky_top": out["sky_top"], "sky_mid": out["sky_mid"], "sky_horizon": out["sky_horizon"],
        "sky_sunside": out["sky_sunside"], "ridge": out["ridge"], "ground_far": out["ground_far"],
        "ground_albedo": albedo.tolist(),
        "sun_pitch": -sun_pitch, "sun_yaw": 105.0,
        "sun_lux": round(float(e_sun.max()), 3),
        "sun_color": [round(float(v), 3) for v in e_sun / e_sun.max()],
        # Reference shade is far greyer than the sky above it, so the sky light carries a warm tint.
        "skylight_intensity": round(float((e_sky / e_dome).max()), 3),
        "skylight_color": [round(float(v), 3) for v in (e_sky / e_dome) / (e_sky / e_dome).max()],
        "sun_glow": 0.45, "ground_haze_max": 0.22, "ground_haze_m": 900,
        "ground_radiance": out["ground_near"],
        "exposure_bias": 0.0,
        "targets_srgb": {k: REF[k] for k in ("sky_mid", "sky_horizon", "ground_near", "ground_shadow")},
    }
    print(json.dumps(params, indent=1))
    with open(os.path.join(REPO, "unreal_scripts", "pg2_look_params.json"), "w") as f:
        json.dump(params, f, indent=1)
        f.write("\n")
