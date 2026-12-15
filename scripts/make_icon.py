#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Genera app_icon.ico (multi-resolución) con la marca geométrica de CodeMie AI Hub v8."""

import math
import os
import sys

from PIL import Image, ImageDraw, ImageFilter

SS = 1024  # supersampling


def build_master():
    img = Image.new("RGBA", (SS, SS), (0, 0, 0, 0))

    # Squircle oscuro con degradado vertical sutil
    grad = Image.new("RGBA", (SS, SS))
    gd = ImageDraw.Draw(grad)
    for y in range(SS):
        k = y / SS
        c = int(26 - 14 * k)
        gd.line([(0, y), (SS, y)], fill=(c, c, c + 3, 255))
    mask = Image.new("L", (SS, SS), 0)
    ImageDraw.Draw(mask).rounded_rectangle((28, 28, SS - 28, SS - 28), radius=232, fill=255)
    img.paste(grad, (0, 0), mask)

    d = ImageDraw.Draw(img)
    # Borde interior metálico
    d.rounded_rectangle((28, 28, SS - 28, SS - 28), radius=232, outline=(70, 70, 78, 255), width=10)
    d.rounded_rectangle((44, 44, SS - 44, SS - 44), radius=216, outline=(255, 255, 255, 22), width=4)

    cx = cy = SS // 2
    R = 288
    pts = [(cx + R * math.cos(math.radians(-90 + 60 * i)), cy + R * math.sin(math.radians(-90 + 60 * i))) for i in range(6)]

    # Hexágono exterior
    d.line(pts + [pts[0]], fill=(250, 250, 250, 255), width=46, joint="curve")
    for p in pts:
        d.ellipse((p[0] - 23, p[1] - 23, p[0] + 23, p[1] + 23), fill=(250, 250, 250, 255))
    # Radios alternos hacia el centro (3 ramas = hub)
    for i in (0, 2, 4):
        d.line([(cx, cy), pts[i]], fill=(250, 250, 250, 255), width=38)
    # Nodos
    for i in (0, 2, 4):
        p = pts[i]
        d.ellipse((p[0] - 46, p[1] - 46, p[0] + 46, p[1] + 46), fill=(250, 250, 250, 255))
        d.ellipse((p[0] - 20, p[1] - 20, p[0] + 20, p[1] + 20), fill=(16, 16, 19, 255))
    # Núcleo central
    d.ellipse((cx - 74, cy - 74, cx + 74, cy + 74), fill=(250, 250, 250, 255))
    d.ellipse((cx - 32, cy - 32, cx + 32, cy + 32), fill=(16, 16, 19, 255))

    # Brillo superior suave
    glow = Image.new("RGBA", (SS, SS), (0, 0, 0, 0))
    ImageDraw.Draw(glow).ellipse((140, -260, SS - 140, 380), fill=(255, 255, 255, 16))
    glow = glow.filter(ImageFilter.GaussianBlur(40))
    out = Image.new("RGBA", (SS, SS), (0, 0, 0, 0))
    out.paste(glow, (0, 0), mask)
    out = Image.alpha_composite(img, out)
    return out


def main():
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    dst = os.path.join(root, "app_icon.ico")
    master = build_master()
    sizes = [(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]
    frames = [master.resize(s, Image.LANCZOS) for s in sizes]
    frames[-1].save(dst, format="ICO", sizes=sizes, append_images=frames[:-1])
    pass
    print("OK", dst, os.path.getsize(dst), "bytes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
