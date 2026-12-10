#!/usr/bin/env python3
"""
Nano Banana 3 Skeleton-Guided Sprite Pipeline for Pepper (drose.io).

Implements the two-pass skeleton-guided technique popularized for Nano Banana 3:
  1. Render deterministic, color-coded 2D quadruped skeleton sheets (4x2 grids,
     identical ground baseline & center of mass across every cell -> 0px drift).
     Each movable limb has a distinct color so Nano Banana 3 preserves true 2.5D
     perspective occlusion (near legs vs far legs) across all frames.
  2. Feed Pepper's canonical model sheet + each color-coded skeleton grid into
     `gemini-nano-banana-3` via the Interactions API with native RGBA alpha
     transparency (`background="transparent"`).
  3. Generate style-matched transparent Pass-2 swappable accessory layers
     (builder hard hat, research glasses, courier bandana, letter envelope, treat)
     that attach dynamically to per-frame skeleton anchor coordinates.
  4. Slice, verify ground-line alignment, normalize to retina frame size (160x144),
     and pack `pepper_spritesheet_v3.webp`, `pepper_accessories_v3.webp`, and
     `pepper_spritesheet_v3.json` (with per-frame head/eyes/neck/mouth anchors).
"""

from __future__ import annotations

import argparse
import base64
import json
import math
import os
import sys
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
SCRATCH = Path(os.environ.get("PEPPER_NB3_DIR", ROOT / ".cache/pepper-nb3"))
PUBLIC_IMAGES = ROOT / "public/assets/images"

# Grid layout: 4 columns x 2 rows = 8 square cells on 16:9-ish or 2:1 canvas
# Using 16:9 aspect ratio (Nano Banana 3 2K outputs 2720x1530, or 680x765 per cell).
# We draw skeletons at exact 2048x1152 (16:9) -> cell size 512x576!
GRID_COLS = 4
GRID_ROWS = 2
CELL_W = 512
CELL_H = 576
SHEET_W = CELL_W * GRID_COLS  # 2048
SHEET_H = CELL_H * GRID_ROWS  # 1152
GROUND_Y = 475  # consistent ground line inside each 512x576 cell

# Color-coded limb legend (distinct bright neon hues on dark charcoal #151520)
BG_COLOR = (21, 21, 32, 255)
GRID_LINE = (42, 44, 64, 255)
GROUND_COLOR = (74, 78, 108, 255)

COL_HEAD = (0, 229, 255, 255)       # Cyan: head + snout
COL_EAR = (0, 140, 210, 255)        # Deep cyan-blue: floppy ears
COL_TORSO = (255, 255, 255, 255)    # White: spine + ribcage + pelvis
COL_LEG_NF = (255, 122, 0, 255)     # Bright orange: near-side front leg (right)
COL_LEG_FF = (255, 215, 0, 255)     # Gold yellow: far-side front leg (left)
COL_LEG_NB = (68, 255, 90, 255)     # Vivid lime: near-side hind leg (right)
COL_LEG_FB = (188, 86, 255, 255)    # Bright violet: far-side hind leg (left)
COL_TAIL = (255, 46, 147, 255)      # Hot magenta: curled plume tail
COL_PROP = (255, 196, 120, 255)     # Warm peach: paw prop / ground plank marker


def line(draw: ImageDraw.ImageDraw, p1, p2, color, width=14):
    draw.line([p1, p2], fill=color, width=width)
    r = width // 2
    for x, y in (p1, p2):
        draw.ellipse([x - r, y - r, x + r, y + r], fill=color)


def joint(draw: ImageDraw.ImageDraw, p, r, color):
    x, y = p
    draw.ellipse([x - r, y - r, x + r, y + r], fill=color)


def draw_leg(draw, hip, knee, paw, color, w=13):
    line(draw, hip, knee, color, w)
    line(draw, knee, paw, color, max(9, w - 2))
    # Paw pad horizontal tick pointing right
    line(draw, paw, (paw[0] + 14, paw[1]), color, max(9, w - 2))


def draw_curled_tail(draw, base, sway=0.0, lift=0.0, stream=False):
    """Draw Pepper's signature fluffy curled plume tail in hot magenta."""
    bx, by = base
    pts = []
    if stream:
        # Streaming back during run
        for i in range(6):
            t = i / 5.0
            x = bx - 18 - t * 88
            y = by - 14 - math.sin(t * math.pi * 0.85) * (36 + lift) + sway * t * 18
            pts.append((x, y))
    else:
        # Classic Pomeranian/Maltipom plume curled up & forward over back
        for i in range(7):
            t = i / 6.0
            ang = math.radians(215 - t * 175 + sway * 24)
            rad = 42 + t * 14 + lift * 0.4
            cx = bx - 22
            cy = by - 44 - lift * 0.3
            x = cx + math.cos(ang) * rad
            y = cy + math.sin(ang) * rad
            pts.append((x, y))
        pts.insert(0, (bx, by))
    for i in range(len(pts) - 1):
        line(draw, pts[i], pts[i + 1], COL_TAIL, 14 if i < 3 else 18)


def draw_head(draw, neck, angle_deg=0.0, ear_lift=0.0, mouth_open=False, facing_34=False, sleeping=False):
    """Draw cyan head, snout direction wedge, and blue floppy ears. Returns anchors."""
    rad = math.radians(angle_deg)
    hx = neck[0] + math.cos(rad) * 34
    hy = neck[1] - 32 + math.sin(rad) * 20
    hr = 40

    # Cranium circle (thick ring)
    draw.ellipse([hx - hr, hy - hr, hx + hr, hy + hr], outline=COL_HEAD, width=10)
    # Snout protrusion pointing right (or slightly 3/4 right)
    sx = hx + (34 if facing_34 else 46) * math.cos(rad)
    sy = hy + 6 + 26 * math.sin(rad)
    line(draw, (hx + 16, hy + 4), (sx, sy), COL_HEAD, 18)
    joint(draw, (sx + 6, sy - 2), 9, (255, 255, 255, 255))  # nose tip dot

    # Mouth open indicator (for happy / panting)
    if mouth_open:
        line(draw, (hx + 22, hy + 20), (sx - 2, sy + 18), (255, 110, 160, 255), 11)

    # Floppy ears (distinct deep cyan-blue)
    if facing_34:
        # Both ears visible on 3/4 view
        e_l = (hx - 28, hy - 14 - ear_lift * 10)
        e_l_tip = (hx - 48 - ear_lift * 12, hy + 26 - ear_lift * 20)
        line(draw, e_l, e_l_tip, COL_EAR, 14)
        e_r = (hx + 22, hy - 18 - ear_lift * 10)
        e_r_tip = (hx + 38 + ear_lift * 8, hy + 18 - ear_lift * 18)
        line(draw, e_r, e_r_tip, COL_EAR, 12)
    else:
        # Side profile ear
        e_base = (hx - 14, hy - 18 - ear_lift * 8)
        e_tip = (hx - 36 - ear_lift * 22, hy + 24 - ear_lift * 28)
        line(draw, e_base, e_tip, COL_EAR, 16)

    if sleeping:
        # Closed eye arc marker
        draw.arc([hx + 4, hy - 6, hx + 26, hy + 10], 0, 180, fill=(255, 255, 255, 255), width=5)

    return {
        "head": (round(hx, 1), round(hy - hr * 0.72, 1)),
        "eyes": (round(hx + (16 if facing_34 else 22), 1), round(hy - 4, 1)),
        "mouth": (round(sx + 4, 1), round(sy + 8, 1)),
        "neck": (round(neck[0], 1), round(neck[1] + 8, 1)),
        "rot": round(angle_deg, 1),
    }


def make_cell_canvas(ox, oy, draw):
    """Draw cell guide borders and identical ground baseline."""
    draw.rectangle([ox, oy, ox + CELL_W - 1, oy + CELL_H - 1], outline=GRID_LINE, width=2)
    draw.line([(ox + 36, oy + GROUND_Y), (ox + CELL_W - 36, oy + GROUND_Y)], fill=GROUND_COLOR, width=3)


def pose_walk(frame: int, total: int = 8):
    """8-frame authentic quadruped walk/trot cycle facing right."""
    phase = (frame / total) * 2 * math.pi
    bob = -abs(math.sin(phase)) * 12
    cx = 256
    shoulder = (cx + 58, GROUND_Y - 118 + bob)
    pelvis = (cx - 64, GROUND_Y - 112 + bob * 0.7)
    neck = (shoulder[0] + 18, shoulder[1] - 26)

    def step_leg(anchor, ph, stride=62, lift=36, is_hind=False):
        s = math.sin(ph)
        c = math.cos(ph)
        px = anchor[0] + s * stride
        py = GROUND_Y - max(0.0, c) * lift
        # Knee bends forward on front legs, backward on hind legs (anatomically true!)
        kx = (anchor[0] + px) * 0.5 + (-14 if is_hind else 10) + s * 8
        ky = (anchor[1] + py) * 0.5 - max(0.0, c) * 14
        return (kx, ky), (px, py)

    # Diagonal gait (trot-walk): near-front & far-back move together; far-front & near-back opposite
    nf_k, nf_p = step_leg(shoulder, phase, 56, 32, False)
    ff_k, ff_p = step_leg((shoulder[0] + 8, shoulder[1] + 4), phase + math.pi, 54, 30, False)
    nb_k, nb_p = step_leg(pelvis, phase + math.pi + 0.35, 56, 32, True)
    fb_k, fb_p = step_leg((pelvis[0] + 8, pelvis[1] + 4), phase + 0.35, 54, 30, True)

    return {
        "shoulder": shoulder, "pelvis": pelvis, "neck": neck,
        "legs": [
            (COL_LEG_FF, (shoulder[0] + 8, shoulder[1] + 4), ff_k, ff_p),
            (COL_LEG_FB, (pelvis[0] + 8, pelvis[1] + 4), fb_k, fb_p),
            (COL_LEG_NF, shoulder, nf_k, nf_p),
            (COL_LEG_NB, pelvis, nb_k, nb_p),
        ],
        "tail_sway": math.sin(phase) * 0.9,
        "tail_lift": -bob * 0.5,
        "head_angle": math.sin(phase) * 5,
        "ear_lift": max(0.0, math.sin(phase + 0.8)) * 0.45,
        "mouth_open": (frame % 4) in (1, 2),
        "facing_34": False,
    }


def pose_run(frame: int, total: int = 8):
    """8-frame joyful bounding gallop facing right (suspension + gather)."""
    phase = (frame / total) * 2 * math.pi
    air = math.sin(phase)  # >0 extended/airborne, <0 gathered
    bob = -22 - air * 26
    pitch = math.cos(phase) * 14  # torso rocks up/down during gallop
    cx = 256
    shoulder = (cx + 68 + air * 14, GROUND_Y - 120 + bob - pitch)
    pelvis = (cx - 70 - air * 14, GROUND_Y - 114 + bob + pitch)
    neck = (shoulder[0] + 22, shoulder[1] - 20)

    def gallop_leg(anchor, ph, reach=84, lift=54, is_hind=False):
        s = math.sin(ph)
        c = math.cos(ph)
        px = anchor[0] + s * reach
        py = min(GROUND_Y, anchor[1] + 112 - max(-0.2, c) * lift)
        kx = (anchor[0] + px) * 0.5 + (-22 if is_hind else 18)
        ky = (anchor[1] + py) * 0.5 - 12
        return (kx, ky), (px, py)

    nf_k, nf_p = gallop_leg(shoulder, phase + 0.2, 82, 56, False)
    ff_k, ff_p = gallop_leg((shoulder[0] + 8, shoulder[1] + 4), phase - 0.35, 78, 52, False)
    nb_k, nb_p = gallop_leg(pelvis, phase + math.pi + 0.25, 86, 56, True)
    fb_k, fb_p = gallop_leg((pelvis[0] + 8, pelvis[1] + 4), phase + math.pi - 0.3, 82, 52, True)

    return {
        "shoulder": shoulder, "pelvis": pelvis, "neck": neck,
        "legs": [
            (COL_LEG_FF, (shoulder[0] + 8, shoulder[1] + 4), ff_k, ff_p),
            (COL_LEG_FB, (pelvis[0] + 8, pelvis[1] + 4), fb_k, fb_p),
            (COL_LEG_NF, shoulder, nf_k, nf_p),
            (COL_LEG_NB, pelvis, nb_k, nb_p),
        ],
        "tail_sway": math.sin(phase) * 0.8,
        "tail_lift": 12 + air * 10,
        "tail_stream": True,
        "head_angle": -4 + pitch * 0.4,
        "ear_lift": 0.75 + air * 0.25,
        "mouth_open": True,
        "facing_34": False,
    }


def pose_idle(frame: int, total: int = 4):
    """4-frame standing idle 3/4-right with gentle breathing & tail wag."""
    ph = (frame / total) * 2 * math.pi
    breath = math.sin(ph) * 6
    cx = 256
    shoulder = (cx + 46, GROUND_Y - 122 + breath)
    pelvis = (cx - 56, GROUND_Y - 116 + breath * 0.5)
    neck = (shoulder[0] + 12, shoulder[1] - 28)
    return {
        "shoulder": shoulder, "pelvis": pelvis, "neck": neck,
        "legs": [
            (COL_LEG_FF, (shoulder[0] + 20, shoulder[1] + 6), (shoulder[0] + 24, GROUND_Y - 56), (shoulder[0] + 26, GROUND_Y)),
            (COL_LEG_FB, (pelvis[0] + 18, pelvis[1] + 6), (pelvis[0] + 10, GROUND_Y - 54), (pelvis[0] + 18, GROUND_Y)),
            (COL_LEG_NF, shoulder, (shoulder[0] - 4, GROUND_Y - 58), (shoulder[0] - 2, GROUND_Y)),
            (COL_LEG_NB, pelvis, (pelvis[0] - 14, GROUND_Y - 56), (pelvis[0] - 8, GROUND_Y)),
        ],
        "tail_sway": math.sin(ph) * 1.1,
        "tail_lift": math.cos(ph) * 6,
        "head_angle": math.sin(ph) * 4,
        "ear_lift": 0.15 + max(0, math.sin(ph)) * 0.2,
        "mouth_open": frame in (1, 2),
        "facing_34": True,
    }


def pose_sit(frame: int, total: int = 4):
    """4-frame attentive sitting 3/4-right with gentle head tilt & tail sweep."""
    ph = (frame / total) * 2 * math.pi
    breath = math.sin(ph) * 5
    cx = 256
    shoulder = (cx + 26, GROUND_Y - 146 + breath)
    pelvis = (cx - 38, GROUND_Y - 46)
    neck = (shoulder[0] + 6, shoulder[1] - 26)
    return {
        "shoulder": shoulder, "pelvis": pelvis, "neck": neck,
        "legs": [
            (COL_LEG_FF, (shoulder[0] + 20, shoulder[1] + 8), (shoulder[0] + 24, GROUND_Y - 68), (shoulder[0] + 28, GROUND_Y)),
            (COL_LEG_FB, (pelvis[0] + 16, pelvis[1] + 2), (pelvis[0] + 34, GROUND_Y - 22), (pelvis[0] + 44, GROUND_Y)),
            (COL_LEG_NF, (shoulder[0] - 6, shoulder[1] + 8), (shoulder[0] - 8, GROUND_Y - 66), (shoulder[0] - 6, GROUND_Y)),
            (COL_LEG_NB, pelvis, (pelvis[0] - 18, GROUND_Y - 24), (pelvis[0] + 16, GROUND_Y)),
        ],
        "tail_sway": math.sin(ph) * 1.3,
        "tail_lift": 4,
        "head_angle": [-6, 4, 8, -2][frame % 4],
        "ear_lift": 0.2 + abs(math.sin(ph)) * 0.2,
        "mouth_open": frame in (0, 2),
        "facing_34": True,
    }


def pose_happy(frame: int, total: int = 4):
    """4-frame joyful bounce / excited wiggle with pink tongue out."""
    ph = (frame / total) * 2 * math.pi
    hop = max(0.0, math.sin(ph)) * 28
    cx = 256
    shoulder = (cx + 44, GROUND_Y - 126 - hop)
    pelvis = (cx - 52, GROUND_Y - 114 - hop * 0.65)
    neck = (shoulder[0] + 14, shoulder[1] - 28)
    f_lift = hop * 1.25
    return {
        "shoulder": shoulder, "pelvis": pelvis, "neck": neck,
        "legs": [
            (COL_LEG_FF, (shoulder[0] + 20, shoulder[1] + 6), (shoulder[0] + 36, GROUND_Y - 64 - f_lift), (shoulder[0] + 48, GROUND_Y - f_lift)),
            (COL_LEG_FB, (pelvis[0] + 16, pelvis[1] + 6), (pelvis[0] + 8, GROUND_Y - 52 - hop * 0.5), (pelvis[0] + 18, GROUND_Y - hop * 0.4)),
            (COL_LEG_NF, shoulder, (shoulder[0] + 10, GROUND_Y - 66 - f_lift * 0.8), (shoulder[0] + 22, GROUND_Y - f_lift * 0.9)),
            (COL_LEG_NB, pelvis, (pelvis[0] - 14, GROUND_Y - 54 - hop * 0.5), (pelvis[0] - 6, GROUND_Y - hop * 0.4)),
        ],
        "tail_sway": math.sin(ph * 2) * 1.5,
        "tail_lift": 18 + hop * 0.4,
        "head_angle": -10 + math.sin(ph) * 8,
        "ear_lift": 0.55 + max(0.0, math.sin(ph)) * 0.4,
        "mouth_open": True,
        "facing_34": True,
    }


def pose_alert(frame: int, total: int = 4):
    """4-frame perked-ears attentive/investigating pose."""
    ph = (frame / total) * 2 * math.pi
    lean = math.sin(ph) * 5
    cx = 256
    shoulder = (cx + 52 + lean, GROUND_Y - 130)
    pelvis = (cx - 54, GROUND_Y - 116)
    neck = (shoulder[0] + 14, shoulder[1] - 34)
    return {
        "shoulder": shoulder, "pelvis": pelvis, "neck": neck,
        "legs": [
            (COL_LEG_FF, (shoulder[0] + 18, shoulder[1] + 6), (shoulder[0] + 26, GROUND_Y - 60), (shoulder[0] + 30, GROUND_Y)),
            (COL_LEG_FB, (pelvis[0] + 16, pelvis[1] + 6), (pelvis[0] + 8, GROUND_Y - 54), (pelvis[0] + 14, GROUND_Y)),
            (COL_LEG_NF, shoulder, (shoulder[0] + 2, GROUND_Y - 62), (shoulder[0] + 6, GROUND_Y)),
            (COL_LEG_NB, pelvis, (pelvis[0] - 14, GROUND_Y - 56), (pelvis[0] - 8, GROUND_Y)),
        ],
        "tail_sway": math.sin(ph) * 0.35,
        "tail_lift": 14,
        "head_angle": -8 + [-5, 0, 5, 0][frame % 4],
        "ear_lift": 0.9,
        "mouth_open": False,
        "facing_34": True,
    }


def pose_nap(frame: int, total: int = 4):
    """4-frame curled-up sleeping pose with slow rhythmic chest rise/fall."""
    ph = (frame / total) * 2 * math.pi
    breath = math.sin(ph) * 7
    cx = 256
    shoulder = (cx + 32, GROUND_Y - 62 - breath)
    pelvis = (cx - 54, GROUND_Y - 56 - breath * 0.6)
    neck = (shoulder[0] + 18, GROUND_Y - 46 - breath * 0.4)
    return {
        "shoulder": shoulder, "pelvis": pelvis, "neck": neck,
        "legs": [
            (COL_LEG_FF, (shoulder[0] + 14, GROUND_Y - 38), (shoulder[0] + 46, GROUND_Y - 14), (shoulder[0] + 74, GROUND_Y - 4)),
            (COL_LEG_FB, (pelvis[0] + 12, GROUND_Y - 34), (pelvis[0] + 34, GROUND_Y - 12), (pelvis[0] + 54, GROUND_Y - 4)),
            (COL_LEG_NF, (shoulder[0] + 4, GROUND_Y - 36), (shoulder[0] + 34, GROUND_Y - 12), (shoulder[0] + 64, GROUND_Y - 2)),
            (COL_LEG_NB, (pelvis[0] - 6, GROUND_Y - 32), (pelvis[0] - 28, GROUND_Y - 12), (pelvis[0] + 10, GROUND_Y - 2)),
        ],
        "tail_sway": math.sin(ph) * 0.2,
        "tail_lift": -24,
        "head_angle": 18,
        "ear_lift": 0.05 + (0.25 if frame == 2 else 0.0),
        "mouth_open": False,
        "facing_34": True,
        "sleeping": True,
    }


def pose_work(frame: int, total: int = 4):
    """4-frame building/tinkering pose: seated facing right, paw tapping/hammering."""
    ph = (frame / total) * 2 * math.pi
    tap = max(0.0, math.sin(ph))  # 0 = paw down tapping, 1 = paw raised
    cx = 248
    shoulder = (cx + 32, GROUND_Y - 134 - tap * 8)
    pelvis = (cx - 44, GROUND_Y - 48)
    neck = (shoulder[0] + 12, shoulder[1] - 24)
    paw_y = GROUND_Y - 12 - tap * 56
    paw_x = shoulder[0] + 68 - tap * 12
    return {
        "shoulder": shoulder, "pelvis": pelvis, "neck": neck,
        "legs": [
            (COL_LEG_FF, (shoulder[0] + 16, shoulder[1] + 6), (shoulder[0] + 22, GROUND_Y - 62), (shoulder[0] + 26, GROUND_Y)),
            (COL_LEG_FB, (pelvis[0] + 16, pelvis[1] + 2), (pelvis[0] + 32, GROUND_Y - 22), (pelvis[0] + 42, GROUND_Y)),
            (COL_LEG_NF, shoulder, (shoulder[0] + 38, shoulder[1] + 20 - tap * 28), (paw_x, paw_y)),
            (COL_LEG_NB, pelvis, (pelvis[0] - 18, GROUND_Y - 24), (pelvis[0] + 14, GROUND_Y)),
        ],
        "tail_sway": math.sin(ph) * 1.0,
        "tail_lift": 8,
        "head_angle": 8 - tap * 10,
        "ear_lift": 0.35 + tap * 0.25,
        "mouth_open": False,
        "facing_34": False,
    }


def render_pose(draw: ImageDraw.ImageDraw, ox: int, oy: int, pose: dict[str, Any]):
    """Render one color-coded dog skeleton into cell (ox, oy) and return normalized anchors."""
    make_cell_canvas(ox, oy, draw)
    shift = lambda p: (ox + p[0], oy + p[1])

    shoulder = shift(pose["shoulder"])
    pelvis = shift(pose["pelvis"])
    neck = shift(pose["neck"])

    # Far legs first (for clean occlusion hint)
    for col, hip, knee, paw in pose["legs"][:2]:
        draw_leg(draw, shift(hip), shift(knee), shift(paw), col, w=12)

    # Tail
    draw_curled_tail(
        draw, pelvis,
        sway=pose.get("tail_sway", 0.0),
        lift=pose.get("tail_lift", 0.0),
        stream=pose.get("tail_stream", False),
    )

    # White spine + ribcage oval
    mx = (shoulder[0] + pelvis[0]) * 0.5
    my = (shoulder[1] + pelvis[1]) * 0.5
    draw.ellipse([mx - 58, my - 32, mx + 58, my + 32], outline=COL_TORSO, width=8)
    line(draw, pelvis, shoulder, COL_TORSO, 14)
    line(draw, shoulder, neck, COL_TORSO, 13)

    # Near legs on top
    for col, hip, knee, paw in pose["legs"][2:]:
        draw_leg(draw, shift(hip), shift(knee), shift(paw), col, w=14)

    # Head on top
    anchors_abs = draw_head(
        draw, neck,
        angle_deg=pose.get("head_angle", 0.0),
        ear_lift=pose.get("ear_lift", 0.0),
        mouth_open=pose.get("mouth_open", False),
        facing_34=pose.get("facing_34", False),
        sleeping=pose.get("sleeping", False),
    )

    # Convert anchors to cell-normalized [0..1] coordinates
    return {
        "head": [round((anchors_abs["head"][0] - ox) / CELL_W, 4), round((anchors_abs["head"][1] - oy) / CELL_H, 4)],
        "eyes": [round((anchors_abs["eyes"][0] - ox) / CELL_W, 4), round((anchors_abs["eyes"][1] - oy) / CELL_H, 4)],
        "mouth": [round((anchors_abs["mouth"][0] - ox) / CELL_W, 4), round((anchors_abs["mouth"][1] - oy) / CELL_H, 4)],
        "neck": [round((anchors_abs["neck"][0] - ox) / CELL_W, 4), round((anchors_abs["neck"][1] - oy) / CELL_H, 4)],
        "rot": anchors_abs["rot"],
    }


SHEETS = {
    "walk": {
        "rows": [("walk", pose_walk, 8)],
        "desc": (
            "8-frame smooth quadruped WALK/TROT animation cycle facing RIGHT (4 columns x 2 rows). "
            "Frames 1-8 form a seamless looping walk cycle: steady cheerful trot, alternating near and far paws "
            "stepping crisply along the exact horizontal ground line, gentle head bob, soft ear bounce, "
            "and his feathery curled plume tail swaying slightly above his back."
        ),
    },
    "run": {
        "rows": [("run", pose_run, 8)],
        "desc": (
            "8-frame energetic joyful bounding GALLOP/RUN animation cycle facing RIGHT (4 columns x 2 rows). "
            "Frames 1-8 form a seamless looping gallop: full airborne stretch and tucked gather, silky floppy ears "
            "streaming backward in the breeze, happy open smile with pink tongue showing, fluffy plume tail streaming behind."
        ),
    },
    "idle_sit": {
        "rows": [("idle", pose_idle, 4), ("sit", pose_sit, 4)],
        "desc": (
            "Two 4-frame animation rows (4 columns x 2 rows), 3/4 view facing slightly RIGHT: "
            "Row 1 (frames 1-4): STANDING IDLE breathing loop — Pepper stands alert and cozy on all four paws, gentle chest breath, subtle plume tail wag, soft friendly blink on frame 3. "
            "Row 2 (frames 5-8): SITTING ATTENTIVE loop — Pepper sits neatly on his hind legs facing 3/4 right, cute curious head tilt variations, gentle tail sweep, warm smile."
        ),
    },
    "happy_alert": {
        "rows": [("happy", pose_happy, 4), ("alert", pose_alert, 4)],
        "desc": (
            "Two 4-frame animation rows (4 columns x 2 rows), 3/4 view facing slightly RIGHT: "
            "Row 1 (frames 1-4): HAPPY EXCITED BOUNCE loop — Pepper hops joyfully with front paws lifting, big grin with pink tongue out, floppy ears bouncing, plume tail wagging rapidly. "
            "Row 2 (frames 5-8): ALERT / CURIOUS INVESTIGATING loop — Pepper stands upright leaning slightly forward, ears perked high, bright focused eyes watching closely, tiny inquisitive head tilts."
        ),
    },
    "nap_work": {
        "rows": [("nap", pose_nap, 4), ("work", pose_work, 4)],
        "desc": (
            "Two 4-frame animation rows (4 columns x 2 rows): "
            "Row 1 (frames 1-4): COZY NAPPING loop — Pepper is curled into a comfy fluffy ball lying on the ground facing right, eyes peacefully shut, front paws tucked under his chin, gentle rhythmic sleeping breath rise and fall, tiny ear twitch on frame 3. "
            "Row 2 (frames 5-8): BUILDING / TINKERING loop — Pepper sits in side profile facing RIGHT, actively raising and tapping his near-front white paw up and down as if patting/hammering wood while building his dog house, focused proud expression."
        ),
    },
}


def generate_skeletons():
    """Generate all 5 color-coded 2D skeleton sheets + normalized anchor metadata."""
    skel_dir = SCRATCH / "skeletons"
    skel_dir.mkdir(parents=True, exist_ok=True)
    all_anchors: dict[str, list[dict[str, Any]]] = {}

    for sheet_name, spec in SHEETS.items():
        img = Image.new("RGBA", (SHEET_W, SHEET_H), BG_COLOR)
        draw = ImageDraw.Draw(img)
        cell_idx = 0
        for anim_name, pose_fn, count in spec["rows"]:
            anchors_list = []
            for f in range(count):
                col = cell_idx % GRID_COLS
                row = cell_idx // GRID_COLS
                ox = col * CELL_W
                oy = row * CELL_H
                pose = pose_fn(f, count)
                anchors = render_pose(draw, ox, oy, pose)
                anchors_list.append(anchors)
                cell_idx += 1
            all_anchors[anim_name] = anchors_list
        out = skel_dir / f"skel_{sheet_name}.png"
        img.save(out)
        print(f"Generated skeleton: {out} ({img.size})")

    anchors_path = skel_dir / "anchors.json"
    anchors_path.write_text(json.dumps(all_anchors, indent=2))
    print(f"Saved anchors: {anchors_path}")


def get_client():
    from google import genai

    key = os.environ.get("GEMINI_API_KEY")
    if not key:
        raise RuntimeError("Set GEMINI_API_KEY in the environment to render with Nano Banana 3.")
    return genai.Client(api_key=key, http_options={"api_version": "v1beta"})


def img_to_content(path: Path):
    from google.genai import interactions

    mime = "image/png" if path.suffix.lower() == ".png" else "image/jpeg"
    return interactions.ImageContent(
        data=base64.b64encode(path.read_bytes()).decode("ascii"),
        mime_type=mime,
    )


def generate_nb3_sprites(only: list[str] | None = None):
    """Run Nano Banana 3 skeleton-guided rendering for all sprite sheets + accessories."""
    from google.genai import interactions

    client = get_client()
    model_sheet = SCRATCH / "pepper_model_sheet.png"
    skel_dir = SCRATCH / "skeletons"
    raw_dir = SCRATCH / "rendered"
    raw_dir.mkdir(parents=True, exist_ok=True)

    targets = only if only else [*SHEETS.keys(), "accessories"]

    for name in targets:
        if name == "accessories":
            prompt = """Create a clean 2D game accessory & prop sprite sheet matching the exact 2.5D studio-illustrated painted art style, outline weight, and subtle moonlight rim-lighting of the dog in the reference sheet.
Arrange 6 isolated items cleanly in a 3 columns x 2 rows grid with generous spacing, zero overlap, zero text, zero borders, pure transparent background:
Row 1:
(1) Tiny cute yellow construction HARD HAT tilted slightly to fit on a small dog's head (warm yellow #facc15 with dark charcoal rim and subtle highlight).
(2) Cute round hipster/research GLASSES with thin dark frames and a subtle glowing indigo/cyan tint on the lenses (angled slightly 3/4 right).
(3) Stylish courier NECK BANDANA in deep neon-indigo (#6366f1) with tiny cyan trim, shaped to sit around a small fluffy dog's neck facing right.
Row 2:
(4) Crisp cream-white sealed LETTER ENVELOPE with a glowing indigo-cyan wax seal, angled neatly to be held in a dog's mouth.
(5) Cute hand-painted cream DOG BONE TREAT with soft shading.
(6) Tiny wooden MINI HAMMER with steel head, cute game prop style.

Consistent crisp dark ink-tinted outer outlines and painted shading matching the reference dog. Pure transparent RGBA background. No text, no labels, no borders, no drop shadows."""
            print("Generating Pass-2 swappable accessories via Nano Banana 3...")
            interaction = client.interactions.create(
                model="gemini-nano-banana-3",
                input=[img_to_content(model_sheet), interactions.TextContent(text=prompt)],
                response_format=[
                    interactions.ImageResponseFormat(
                        background="transparent",
                        aspect_ratio="16:9",
                        image_size="2K",
                        mime_type="image/png",
                    )
                ],
            )
            out = raw_dir / "nb3_accessories.png"
            out.write_bytes(base64.b64decode(interaction.output_image.data))
            im = Image.open(out)
            print(f"Saved {out}: {im.size} {im.mode}")
            continue

        spec = SHEETS[name]
        skel_path = skel_dir / f"skel_{name}.png"
        prompt = f"""Using the first image as the exact character design and art style reference (Pepper, the small fluffy black-and-white / salt-and-pepper Maltese-Pomeranian dog), and the second image as the EXACT 4-column x 2-row color-coded 2D skeleton pose guide, render Pepper into every one of the 8 grid cells.

SKELETON COLOR LEGEND (match every limb's exact position, angle, and depth occlusion with 0px drift):
- Cyan circle + snout = Head & face direction (white nose dot shows snout tip)
- Blue lines = Floppy dark silky ears (follow their exact perk/flop/stream angle)
- White spine + oval = Fluffy torso/chest (charcoal-and-silver dappled body, creamy white chest ruff)
- Bright ORANGE leg = Near-side front leg (in front of body, white sock/paw)
- Gold YELLOW leg = Far-side front leg (partially occluded behind near leg/chest, white paw)
- Vivid LIME leg = Near-side hind leg (in front, charcoal with pale paw)
- Bright VIOLET leg = Far-side hind leg (partially occluded behind near hind leg)
- Hot MAGENTA curve = Feathered charcoal-and-silver curled plume tail
- Horizontal grey line in each cell = EXACT ground baseline where planted paws rest.

ANIMATION SPECIFICATION:
{spec['desc']}

CRITICAL REQUIREMENTS:
1. STRICT 4 columns x 2 rows grid matching the skeleton image's exact cell positions and scale — DO NOT shift, shrink, grow, or crop any frame; zero drift across frames.
2. DO NOT draw any skeleton lines, grid lines, ground lines, boxes, text, or labels in the output.
3. Preserve Pepper's EXACT identity and markings from the character sheet (silky dark floppy ears, silver-charcoal dappled fur, white muzzle & chest ruff, white front paws, feathered curled plume tail, warm dark glossy eyes).
4. Same crisp 2.5D studio-illustrated game-mascot art style with clean dark ink-tinted outer silhouette edges and subtle cool moonlight rim-light.
5. Pure transparent RGBA background (alpha 0 everywhere outside the dog)."""

        print(f"Generating skeleton-guided sheet '{name}' via Nano Banana 3...")
        interaction = client.interactions.create(
            model="gemini-nano-banana-3",
            input=[
                img_to_content(model_sheet),
                img_to_content(skel_path),
                interactions.TextContent(text=prompt),
            ],
            response_format=[
                interactions.ImageResponseFormat(
                    background="transparent",
                    aspect_ratio="16:9",
                    image_size="2K",
                    mime_type="image/png",
                )
            ],
        )
        out = raw_dir / f"nb3_{name}.png"
        out.write_bytes(base64.b64decode(interaction.output_image.data))
        im = Image.open(out)
        print(f"Saved {out}: {im.size} {im.mode}")


def clean_alpha_cell(cell: Image.Image) -> Image.Image:
    """Remove any stray low-alpha dust pixels (<16) while preserving smooth anti-aliased fur."""
    cell = cell.convert("RGBA")
    r, g, b, a = cell.split()
    a = a.point(lambda p: 0 if p < 16 else p)
    return Image.merge("RGBA", (r, g, b, a))


def pack_sprites():
    """Slice rendered Nano Banana 3 sheets into retina WebP atlas + JSON metadata with anchors."""
    raw_dir = SCRATCH / "rendered"
    skel_anchors = json.loads((SCRATCH / "skeletons" / "anchors.json").read_text())

    # Target retina frame dimensions (rendered at ~0.5x CSS scale -> crisp 2x HiDPI!)
    FRAME_W = 160
    FRAME_H = 144

    # First pass: inspect all frames and measure ground-aligned bounding boxes
    anim_order = ["idle", "walk", "run", "sit", "nap", "happy", "alert", "work"]
    sheet_lookup = {}
    for sheet_name, spec in SHEETS.items():
        idx = 0
        for anim_name, _, count in spec["rows"]:
            sheet_lookup[anim_name] = (sheet_name, idx, count)
            idx += count

    # Extract raw frames and compute per-animation consistent scale so Pepper stays same physical size!
    raw_anims: dict[str, list[tuple[Image.Image, dict[str, Any]]]] = {}
    for anim_name in anim_order:
        sheet_name, start_idx, count = sheet_lookup[anim_name]
        sheet_img = Image.open(raw_dir / f"nb3_{sheet_name}.png").convert("RGBA")
        sw, sh = sheet_img.size
        cw = sw / GRID_COLS
        ch = sh / GRID_ROWS

        frames = []
        for f in range(count):
            ci = start_idx + f
            col = ci % GRID_COLS
            row = ci // GRID_COLS
            x0, y0 = int(round(col * cw)), int(round(row * ch))
            x1, y1 = int(round((col + 1) * cw)), int(round((row + 1) * ch))
            cell = clean_alpha_cell(sheet_img.crop((x0, y0, x1, y1)))
            frames.append((cell, skel_anchors[anim_name][f]))
        raw_anims[anim_name] = frames

    # Measure consistent global scale from the 'walk' row's median bounding-box height
    # so Pepper doesn't randomly shrink or balloon between walk/run/sit/idle/nap!
    def cell_bbox(im: Image.Image):
        return im.getbbox() or (0, 0, im.width, im.height)

    walk_heights = [cell_bbox(im)[3] - cell_bbox(im)[1] for im, _ in raw_anims["walk"]]
    ref_cell_w = raw_anims["walk"][0][0].width
    ref_cell_h = raw_anims["walk"][0][0].height
    med_walk_h = sorted(walk_heights)[len(walk_heights) // 2]
    # In a 160x144 frame, a standing/walking dog should be ~104px tall (leaving headroom for hat + jump!)
    global_scale = 104.0 / max(1, med_walk_h)
    print(f"Global scale: {global_scale:.4f} (median walk height in raw cell: {med_walk_h}px)")

    # Fine-tune per-animation scale gently only if an animation's raw cell drew wildly larger/smaller
    # (Preserves intentional height differences like nap being lower!)
    EXPECTED_HEIGHT_RATIO = {
        "walk": 1.00,
        "run": 1.02,
        "idle": 1.04,
        "sit": 1.06,
        "happy": 1.12,
        "alert": 1.08,
        "nap": 0.64,
        "work": 1.04,
    }

    rows_data = []
    max_cols = max(len(raw_anims[a]) for a in anim_order)
    atlas_w = FRAME_W * max_cols
    atlas_h = FRAME_H * len(anim_order)
    atlas = Image.new("RGBA", (atlas_w, atlas_h), (0, 0, 0, 0))
    meta: dict[str, Any] = {
        "version": 3,
        "sheetWidth": atlas_w,
        "sheetHeight": atlas_h,
        "frameWidth": FRAME_W,
        "frameHeight": FRAME_H,
        "animations": {},
    }

    for row_idx, anim_name in enumerate(anim_order):
        items = raw_anims[anim_name]
        bboxes = [cell_bbox(im) for im, _ in items]
        med_h = sorted(b[3] - b[1] for b in bboxes)[len(bboxes) // 2]
        med_w = sorted(b[2] - b[0] for b in bboxes)[len(bboxes) // 2]
        target_h = 104.0 * EXPECTED_HEIGHT_RATIO[anim_name]
        # Clamp scale so width never exceeds FRAME_W - 10
        scale = min(target_h / max(1, med_h), (FRAME_W - 10) / max(1, med_w))
        # Use shared ground baseline within the animation for run/happy (so airborne frames actually jump!)
        # and bottom-align planted animations (walk/idle/sit/nap/alert/work) to ground y = FRAME_H - 4!
        preserve_jump = anim_name in ("run", "happy")
        ground_ref_y = max(b[3] for b in bboxes)  # lowest paw across the cycle

        frame_meta = []
        y_off = row_idx * FRAME_H
        for fi, ((cell, skel_a), bbox) in enumerate(zip(items, bboxes)):
            bx0, by0, bx1, by1 = bbox
            bw, bh = bx1 - bx0, by1 - by0
            crop = cell.crop(bbox)
            nw = max(1, int(round(bw * scale)))
            nh = max(1, int(round(bh * scale)))
            if nw > FRAME_W - 4:
                s2 = (FRAME_W - 4) / nw
                nw = int(round(nw * s2))
                nh = int(round(nh * s2))
                eff_scale = scale * s2
            else:
                eff_scale = scale
            resized = crop.resize((nw, nh), Image.Resampling.LANCZOS)

            canvas = Image.new("RGBA", (FRAME_W, FRAME_H), (0, 0, 0, 0))
            dx = (FRAME_W - nw) // 2
            if preserve_jump:
                lift_px = int(round((ground_ref_y - by1) * eff_scale))
                dy = FRAME_H - 4 - nh - lift_px
            else:
                dy = FRAME_H - 4 - nh
            dy = max(2, min(FRAME_H - nh, dy))
            canvas.paste(resized, (dx, dy), resized)
            atlas.paste(canvas, (fi * FRAME_W, y_off), canvas)

            # Map skeleton anchor (in raw cell coords) -> exact pixel in the 160x144 frame!
            def map_pt(pt_norm):
                rx = pt_norm[0] * cell.width
                ry = pt_norm[1] * cell.height
                fx = dx + (rx - bx0) * eff_scale
                fy = dy + (ry - by0) * eff_scale
                return [round(max(4, min(FRAME_W - 4, fx)), 1), round(max(4, min(FRAME_H - 4, fy)), 1)]

            frame_meta.append({
                "x": fi * FRAME_W,
                "y": y_off,
                "w": FRAME_W,
                "h": FRAME_H,
                "head": map_pt(skel_a["head"]),
                "eyes": map_pt(skel_a["eyes"]),
                "mouth": map_pt(skel_a["mouth"]),
                "neck": map_pt(skel_a["neck"]),
                "rot": skel_a["rot"],
            })

        meta["animations"][anim_name] = {
            "y": y_off,
            "h": FRAME_H,
            "w": FRAME_W,
            "n": len(items),
            "frames": frame_meta,
        }
        print(f"Packed {anim_name:6s}: {len(items)} frames, scale={scale:.3f}, y={y_off}")

    # Save main sprite atlas (WebP + PNG preview)
    webp_out = PUBLIC_IMAGES / "pepper_spritesheet_v3.webp"
    png_preview = SCRATCH / "pepper_spritesheet_v3_preview.png"
    atlas.save(webp_out, quality=92, method=6)
    atlas.save(png_preview)
    print(f"Saved {webp_out} ({webp_out.stat().st_size / 1024:.1f} KB)")

    # Pack accessories atlas (6 items -> 6x1 horizontal strip of 96x96 cells)
    acc_path = raw_dir / "nb3_accessories.png"
    if acc_path.exists():
        acc_img = Image.open(acc_path).convert("RGBA")
        aw, ah = acc_img.size
        acw, ach = aw / 3.0, ah / 2.0
        ACC_SIZE = 96
        acc_names = ["hardhat", "glasses", "bandana", "letter", "bone", "hammer"]
        flip_acc = {"hardhat", "glasses", "bandana"}
        acc_strip = Image.new("RGBA", (ACC_SIZE * len(acc_names), ACC_SIZE), (0, 0, 0, 0))
        acc_meta = {"width": ACC_SIZE * len(acc_names), "height": ACC_SIZE, "cellSize": ACC_SIZE, "items": {}}
        for idx, aname in enumerate(acc_names):
            col, row = idx % 3, idx // 3
            cell = clean_alpha_cell(
                acc_img.crop((int(col * acw), int(row * ach), int((col + 1) * acw), int((row + 1) * ach)))
            )
            if aname in flip_acc:
                cell = cell.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
            bb = cell.getbbox()
            if bb:
                crop = cell.crop(bb)
                s = min((ACC_SIZE - 8) / crop.width, (ACC_SIZE - 8) / crop.height)
                nw, nh = max(1, int(round(crop.width * s))), max(1, int(round(crop.height * s)))
                res = crop.resize((nw, nh), Image.Resampling.LANCZOS)
                dx, dy = (ACC_SIZE - nw) // 2, (ACC_SIZE - nh) // 2
                acc_strip.paste(res, (idx * ACC_SIZE + dx, dy), res)
            acc_meta["items"][aname] = {"index": idx, "x": idx * ACC_SIZE, "y": 0, "size": ACC_SIZE}
        acc_webp = PUBLIC_IMAGES / "pepper_accessories_v3.webp"
        acc_strip.save(acc_webp, quality=92, method=6)
        acc_strip.save(SCRATCH / "pepper_accessories_v3_preview.png")
        meta["accessories"] = acc_meta
        print(f"Saved {acc_webp} ({acc_webp.stat().st_size / 1024:.1f} KB)")

    json_out = PUBLIC_IMAGES / "pepper_spritesheet_v3.json"
    json_out.write_text(json.dumps(meta, indent=2))
    print(f"Saved {json_out}")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("step", choices=["skeletons", "render", "pack", "all"])
    p.add_argument("--only", nargs="*", help="Subset of sheets to render")
    args = p.parse_args()
    if args.step in ("skeletons", "all"):
        generate_skeletons()
    if args.step in ("render", "all"):
        generate_nb3_sprites(args.only)
    if args.step in ("pack", "all"):
        pack_sprites()


if __name__ == "__main__":
    main()
