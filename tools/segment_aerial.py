#!/usr/bin/env python3
"""空中写真(地理院シームレス)から ゴルフ場地物を教師なしで抽出する実験。
 クラス: sand(バンカー候補) / water(池) / green(グリーン候補: 明るく滑らかな芝の小さな塊) / fairway(滑らかな芝の大きな領域) / tree
 出力: data/derived/seg_overlay.png, seg_mask.png, features.geojson, seg_report.json
使い方: python3 tools/segment_aerial.py [--z 18]"""
import argparse, json, os, math, sys
import numpy as np
from PIL import Image, ImageDraw
from skimage import color, morphology, measure, filters
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gsi import Mosaic

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'data', 'derived'); os.makedirs(OUT, exist_ok=True)

def load_bbox():
    man = json.load(open(os.path.join(ROOT, 'data', 'raw', 'manifest.json')))
    return man['bbox']

def regions_to_features(mask, cls, mosaic, min_area_m2, max_area_m2, max_ecc=1.0, min_solidity=0.0):
    mpp = mosaic.mpp(); px_area = mpp * mpp
    lab = measure.label(mask, connectivity=2)
    feats = []
    for r in measure.regionprops(lab):
        a = r.area * px_area
        if a < min_area_m2 or a > max_area_m2: continue
        if r.eccentricity > max_ecc or r.solidity < min_solidity: continue
        # 輪郭
        sub = (lab[r.slice] == r.label)
        cs = measure.find_contours(np.pad(sub, 1).astype(float), 0.5)
        if not cs: continue
        c = max(cs, key=len)
        c = measure.approximate_polygon(c, tolerance=1.5)
        y0, x0 = r.slice[0].start - 1, r.slice[1].start - 1
        ring = [list(mosaic.to_ll(x0 + p[1], y0 + p[0]))[::-1] for p in c]  # [lng,lat]
        if ring[0] != ring[-1]: ring.append(ring[0])
        cy, cx = r.centroid
        lat, lng = mosaic.to_ll(cx, cy)
        feats.append({'type': 'Feature', 'properties': {'class': cls, 'area_m2': round(a), 'ecc': round(float(r.eccentricity), 3), 'solidity': round(float(r.solidity), 3), 'lat': lat, 'lng': lng},
                      'geometry': {'type': 'Polygon', 'coordinates': [ring]}, '_px': (cx, cy), '_label': r.label})
    return feats, lab

def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--z', type=int, default=18); ap.add_argument('--bbox', type=float, nargs=4)
    a = ap.parse_args()
    bbox = a.bbox or load_bbox()
    m = Mosaic('seamlessphoto', a.z, bbox)
    if m.missing > 0: print('missing tiles:', m.missing)
    rgb = np.asarray(m.img).astype(np.float32) / 255
    H, W = rgb.shape[:2]; mpp = m.mpp(); print('mosaic', W, H, 'm/px', round(mpp, 3))
    hsv = color.rgb2hsv(rgb); hue, sat, val = hsv[..., 0] * 360, hsv[..., 1], hsv[..., 2]
    R, G, B = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    exg = 2 * G - R - B                         # 緑指標
    # 滑らかさ(局所標準偏差): グリーン/フェアウェイは小さく、樹木は大きい
    k = max(3, int(round(2.5 / mpp)) | 1)        # 約2.5m窓
    mean = filters.uniform_filter(val, k) if hasattr(filters, 'uniform_filter') else None
    from scipy.ndimage import uniform_filter
    mu = uniform_filter(val, k); mu2 = uniform_filter(val * val, k)
    std = np.sqrt(np.clip(mu2 - mu * mu, 0, None))

    grass = (exg > 0.08) & (val > 0.25)
    tree = grass & ((std > 0.075) | (val < 0.38))
    smooth_grass = grass & ~tree & (std < 0.055)
    sand = (val > 0.62) & (sat < 0.30) & (exg < 0.06) & (std < 0.09) & ((hue < 70) | (hue > 300))
    water = (((hue > 170) & (hue < 260) & (sat > 0.12)) | ((B > G) & (B > R) & (val < 0.6))) & (exg < 0.05)

    px = lambda meters: max(1, int(round(meters / mpp)))
    sand = morphology.binary_opening(sand, morphology.disk(px(1.0)))
    sand = morphology.remove_small_holes(sand, px(2) ** 2)
    water = morphology.binary_opening(water, morphology.disk(px(1.5)))
    water = morphology.remove_small_holes(water, px(4) ** 2)
    smooth = morphology.binary_opening(smooth_grass, morphology.disk(px(2.0)))
    smooth = morphology.remove_small_holes(smooth, px(3) ** 2)
    # グリーン候補: 滑らかな芝のうち明るく、フェアウェイから「くびれ」で分かれる塊 → 侵食して分離
    bright_smooth = smooth & (val > np.nanpercentile(val[smooth], 55) if smooth.any() else smooth)
    green_core = morphology.binary_opening(bright_smooth, morphology.disk(px(6.0)))   # 直径12m以上の塊のみ
    feats = []
    f_sand, _ = regions_to_features(sand, 'sand', m, 15, 1500, max_ecc=0.985, min_solidity=0.55)
    f_water, _ = regions_to_features(water, 'water', m, 80, 60000, min_solidity=0.3)
    f_green, _ = regions_to_features(green_core, 'green', m, 250, 2200, max_ecc=0.93, min_solidity=0.7)
    f_fair, _ = regions_to_features(smooth, 'fairway', m, 1500, 10 ** 7)
    feats = f_sand + f_water + f_green + f_fair
    # 画像出力
    over = (rgb * 255).astype(np.uint8).copy()
    ov = Image.fromarray(over); d = ImageDraw.Draw(ov, 'RGBA')
    colors = {'sand': (255, 220, 0, 110), 'water': (0, 120, 255, 110), 'green': (0, 255, 80, 120), 'fairway': (255, 255, 255, 35)}
    outline = {'sand': (255, 200, 0, 255), 'water': (0, 80, 255, 255), 'green': (0, 255, 0, 255), 'fairway': (255, 255, 255, 120)}
    for f in sorted(feats, key=lambda f: {'fairway': 0, 'water': 1, 'sand': 2, 'green': 3}[f['properties']['class']]):
        ring = [tuple(m.to_px(p[1], p[0])) for p in f['geometry']['coordinates'][0]]
        if len(ring) >= 3: d.polygon(ring, fill=colors[f['properties']['class']], outline=outline[f['properties']['class']])
    ov.save(os.path.join(OUT, 'seg_overlay.png'))
    m.img.save(os.path.join(OUT, 'aerial_mosaic.jpg'), quality=85)
    mask = np.zeros((H, W, 3), np.uint8)
    mask[smooth] = (120, 200, 120); mask[tree] = (20, 70, 20); mask[sand] = (240, 220, 120); mask[water] = (60, 120, 255); mask[green_core] = (0, 255, 0)
    Image.fromarray(mask).save(os.path.join(OUT, 'seg_mask.png'))
    for f in feats: f.pop('_px', None); f.pop('_label', None)
    json.dump({'type': 'FeatureCollection', 'features': feats}, open(os.path.join(OUT, 'features.geojson'), 'w'))
    rep = {'z': a.z, 'bbox': bbox, 'size_px': [W, H], 'm_per_px': mpp, 'missing_tiles': m.missing,
           'counts': {c: sum(1 for f in feats if f['properties']['class'] == c) for c in ['sand', 'water', 'green', 'fairway']},
           'cover_pct': {'grass': round(float(grass.mean() * 100), 1), 'tree': round(float(tree.mean() * 100), 1), 'smooth_grass': round(float(smooth.mean() * 100), 1), 'sand': round(float(sand.mean() * 100), 2), 'water': round(float(water.mean() * 100), 2)}}
    json.dump(rep, open(os.path.join(OUT, 'seg_report.json'), 'w'), indent=1)
    print(json.dumps(rep, indent=1))

if __name__ == '__main__':
    main()
