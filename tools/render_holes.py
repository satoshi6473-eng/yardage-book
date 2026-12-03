#!/usr/bin/env python3
"""ホールごとの空中写真カードを自動生成する。
入力: data/derived/holes.json (ホール線: tee/green 座標, ref, name 等) + data/derived/features.geojson (抽出地物) + 標高タイル
出力: data/derived/holes/<id>.png とメタ情報 data/derived/holes_meta.json"""
import json, math, os, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gsi import Mosaic, DEM, meters_per_px

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DER = os.path.join(ROOT, 'data', 'derived')
YD = 0.9144

def haversine(a, b):
    R = 6371008.8; p = math.pi / 180
    dlat = (b[0] - a[0]) * p; dlng = (b[1] - a[1]) * p
    s = math.sin(dlat / 2) ** 2 + math.cos(a[0] * p) * math.cos(b[0] * p) * math.sin(dlng / 2) ** 2
    return 2 * R * math.asin(math.sqrt(s))

def font(size):
    for f in ['/usr/share/fonts/opentype/unifont/unifont_jp.otf', '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf']:
        if os.path.exists(f):
            try: return ImageFont.truetype(f, size)
            except Exception: pass
    return ImageFont.load_default()

class HoleRenderer:
    def __init__(self, bbox, z=18, out_w=900):
        self.m = Mosaic('seamlessphoto', z, bbox)
        self.mpp = self.m.mpp(); self.out_w = out_w
        try: self.dem = DEM(bbox)
        except Exception: self.dem = None
        self.feats = json.load(open(os.path.join(DER, 'features.geojson')))['features'] if os.path.exists(os.path.join(DER, 'features.geojson')) else []

    def render(self, hole, out_path):
        """hole: {'tee':[lat,lng], 'green':[lat,lng], 'line':[[lat,lng],...]?, 'ref':..}"""
        tee, green = hole['tee'], hole['green']
        pts = hole.get('line') or [tee, green]
        length_m = sum(haversine(pts[i], pts[i + 1]) for i in range(len(pts) - 1))
        straight = haversine(tee, green)
        # 回転角: ティー→グリーン(直線)が上向きになるように
        tx, ty = self.m.to_px(*tee); gx, gy = self.m.to_px(*green)
        ang = math.degrees(math.atan2(gy - ty, gx - tx))   # 画像座標(y下向き)での角度
        rot = -(ang + 90)                                   # 上向き(-90°)へ
        cx, cy = (tx + gx) / 2, (ty + gy) / 2
        # 切り出しサイズ(m): 幅 = max(150, 0.55*長さ), 高さ = 長さ + 90
        w_m = max(160, 0.55 * straight + 60); h_m = straight + 100
        half = int(math.hypot(w_m, h_m) / self.mpp / 2) + 4
        box = (int(cx - half), int(cy - half), int(cx + half), int(cy + half))
        crop = self.m.img.crop(box)
        rotated = crop.rotate(-rot, resample=Image.BICUBIC, expand=False)   # PIL は反時計回りが正
        W, H = int(w_m / self.mpp), int(h_m / self.mpp)
        ox, oy = rotated.width / 2, rotated.height / 2
        card = rotated.crop((int(ox - W / 2), int(oy - H / 2), int(ox + W / 2), int(oy + H / 2))).convert('RGB')

        def to_card(lat, lng):
            px, py = self.m.to_px(lat, lng)
            dx, dy = px - cx, py - cy
            t = math.radians(rot)
            rx = dx * math.cos(t) - dy * math.sin(t); ry = dx * math.sin(t) + dy * math.cos(t)
            return W / 2 + rx, H / 2 + ry

        d = ImageDraw.Draw(card, 'RGBA')
        # 抽出地物
        col = {'sand': ((255, 225, 0, 90), (255, 210, 0, 255)), 'water': ((0, 110, 255, 90), (0, 90, 255, 255)), 'green': ((0, 255, 90, 70), (0, 255, 60, 255))}
        n_feat = {'sand': 0, 'water': 0, 'green': 0}
        for f in self.feats:
            c = f['properties']['class']
            if c not in col: continue
            ring = [to_card(p[1], p[0]) for p in f['geometry']['coordinates'][0]]
            if not any(0 <= x <= W and 0 <= y <= H for x, y in ring): continue
            d.polygon(ring, fill=col[c][0], outline=col[c][1]); n_feat[c] += 1
        # 距離目盛(グリーン中央から50yごとの弧)
        gxc, gyc = to_card(*green)
        f_small = font(max(14, int(W / 40)))
        for yd in range(50, int(straight / YD) + 1, 50):
            r = yd * YD / self.mpp
            d.ellipse((gxc - r, gyc - r, gxc + r, gyc + r), outline=(255, 255, 255, 170), width=2)
            d.text((gxc + r * 0.72, gyc + r * 0.72), f'{yd}', fill=(255, 255, 255, 230), font=f_small, stroke_width=2, stroke_fill=(0, 0, 0, 200))
        # センターライン
        line_px = [to_card(*p) for p in pts]
        d.line(line_px, fill=(255, 255, 255, 160), width=3)
        # ティー・グリーン
        txc, tyc = to_card(*tee)
        d.ellipse((txc - 9, tyc - 9, txc + 9, tyc + 9), fill=(255, 255, 255, 255), outline=(0, 0, 0, 255), width=2)
        d.ellipse((gxc - 8, gyc - 8, gxc + 8, gyc + 8), fill=(230, 40, 50, 255), outline=(255, 255, 255, 255), width=2)
        # 標高
        elev = None
        if self.dem:
            et, eg = self.dem.at(*tee), self.dem.at(*green)
            if et is not None and eg is not None:
                elev = {'tee': round(et, 1), 'green': round(eg, 1), 'diff': round(eg - et, 1)}
                prof = self.dem.profile(tee, green, 40)
                elev['profile'] = [None if v is None else round(v, 1) for v in prof]
        if self.out_w and W > self.out_w:
            card = card.resize((self.out_w, int(H * self.out_w / W)), Image.LANCZOS)
        card.save(out_path, quality=88)
        return {'length_m': round(length_m), 'straight_m': round(straight), 'length_yd': round(length_m / YD), 'straight_yd': round(straight / YD),
                'rot_deg': round(rot, 1), 'features_in_view': n_feat, 'elev': elev, 'img': os.path.relpath(out_path, ROOT), 'card_m': [round(w_m), round(h_m)]}

def main():
    holes = json.load(open(os.path.join(DER, 'holes.json')))
    man = json.load(open(os.path.join(ROOT, 'data', 'raw', 'manifest.json')))
    r = HoleRenderer(man['bbox'])
    os.makedirs(os.path.join(DER, 'holes'), exist_ok=True)
    meta = []
    for h in holes:
        out = os.path.join(DER, 'holes', f"{h['id']}.jpg")
        m = r.render(h, out); m.update({k: h.get(k) for k in ('id', 'ref', 'name', 'par', 'course')})
        meta.append(m); print(m['id'], m['straight_yd'], 'yd', m['elev'] and m['elev']['diff'])
    json.dump(meta, open(os.path.join(DER, 'holes_meta.json'), 'w'), ensure_ascii=False, indent=1)

if __name__ == '__main__':
    main()
