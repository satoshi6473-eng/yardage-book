#!/usr/bin/env python3
"""地理院タイルのユーティリティ: モザイク作成、座標変換、標高PNGデコード。"""
import math, os
import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TILES = os.path.join(ROOT, 'data', 'raw', 'tiles')

def lnglat_to_px(lat, lng, z):
    """世界ピクセル座標 (256px タイル基準)"""
    n = 256 * 2 ** z
    x = (lng + 180) / 360 * n
    s = math.sin(math.radians(lat))
    y = (0.5 - math.log((1 + s) / (1 - s)) / (4 * math.pi)) * n
    return x, y

def px_to_lnglat(x, y, z):
    n = 256 * 2 ** z
    lng = x / n * 360 - 180
    t = math.pi - 2 * math.pi * y / n
    lat = math.degrees(math.atan(0.5 * (math.exp(t) - math.exp(-t))))
    return lat, lng

def meters_per_px(lat, z):
    return 40075016.686 * math.cos(math.radians(lat)) / (256 * 2 ** z)

class Mosaic:
    """bbox を覆うタイルを1枚の画像に結合。pixel<->latlng 変換を持つ。"""
    def __init__(self, layer, z, bbox, ext=None, mode='RGB'):
        self.layer, self.z, self.bbox = layer, z, bbox
        ext = ext or ('jpg' if layer == 'seamlessphoto' else 'png')
        s, w, n, e = bbox
        x0, y0 = lnglat_to_px(n, w, z); x1, y1 = lnglat_to_px(s, e, z)
        self.tx0, self.ty0 = int(x0 // 256), int(y0 // 256)
        tx1, ty1 = int(x1 // 256), int(y1 // 256)
        W, H = (tx1 - self.tx0 + 1) * 256, (ty1 - self.ty0 + 1) * 256
        self.img = Image.new(mode, (W, H), (0, 0, 0) if mode == 'RGB' else (128, 0, 0))
        self.missing = 0
        for tx in range(self.tx0, tx1 + 1):
            for ty in range(self.ty0, ty1 + 1):
                f = os.path.join(TILES, layer, str(z), str(tx), f'{ty}.{ext}')
                if os.path.exists(f):
                    try:
                        self.img.paste(Image.open(f).convert(mode), ((tx - self.tx0) * 256, (ty - self.ty0) * 256))
                    except Exception:
                        self.missing += 1
                else:
                    self.missing += 1
        self.origin = (self.tx0 * 256, self.ty0 * 256)

    def to_px(self, lat, lng):
        x, y = lnglat_to_px(lat, lng, self.z)
        return x - self.origin[0], y - self.origin[1]

    def to_ll(self, px, py):
        return px_to_lnglat(px + self.origin[0], py + self.origin[1], self.z)

    def mpp(self):
        return meters_per_px((self.bbox[0] + self.bbox[2]) / 2, self.z)

def decode_dem(img):
    """地理院標高タイル(PNG) → 標高[m] (float32, 無効=nan)"""
    a = np.asarray(img.convert('RGB')).astype(np.int64)
    x = a[..., 0] * 65536 + a[..., 1] * 256 + a[..., 2]
    h = np.where(x < 2 ** 23, x, x - 2 ** 24) * 0.01
    h = h.astype(np.float32)
    h[(a[..., 0] == 128) & (a[..., 1] == 0) & (a[..., 2] == 0)] = np.nan
    return h

class DEM:
    def __init__(self, bbox, layer='dem5a_png', z=15):
        self.m = Mosaic(layer, z, bbox, ext='png')
        self.h = decode_dem(self.m.img)
        # 欠損が多ければ dem_png(z14) で補う
        if np.isnan(self.h).mean() > 0.5 and layer != 'dem_png':
            self.m = Mosaic('dem_png', 14, bbox, ext='png'); self.h = decode_dem(self.m.img)
    def at(self, lat, lng):
        x, y = self.m.to_px(lat, lng)
        xi, yi = int(round(x)), int(round(y))
        if 0 <= yi < self.h.shape[0] and 0 <= xi < self.h.shape[1]:
            v = self.h[yi, xi]
            return None if np.isnan(v) else float(v)
        return None
    def profile(self, a, b, n=50):
        return [self.at(a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n) for i in range(n + 1)]
