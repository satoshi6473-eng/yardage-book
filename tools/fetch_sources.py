#!/usr/bin/env python3
"""データ源の自動取得（人手なし）。
 1) OpenStreetMap (Overpass): ゴルフ場ポリゴン・ホール・グリーン等
 2) 国土地理院 シームレス空中写真タイル (z16-18) と標高タイル (dem5a_png z15, dem_png z14)
 3) 公式サイト(アコーディア) のレイアウトページHTMLと画像
出力: data/raw/ 以下 + data/raw/manifest.json
使い方: python3 tools/fetch_sources.py [--lat 36.0672 --lng 139.3363 --radius 1800]
"""
import argparse, json, math, os, subprocess, sys, time, re, urllib.parse

CENTER = (36.067237, 139.336315)
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'data', 'raw')
UA = 'yardage-book-research/0.1 (personal, non-commercial test)'

def curl(url, out=None, data=None, retries=3, timeout=90):
    cmd = ['curl', '-sS', '-f', '-L', '--max-time', str(timeout), '-A', UA]
    if data is not None:
        cmd += ['--data-urlencode', 'data=' + data]
    if out:
        os.makedirs(os.path.dirname(out), exist_ok=True)
        cmd += ['-o', out]
    cmd.append(url)
    last = None
    for i in range(retries):
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode == 0:
            return r.stdout if not out else out
        last = r.stderr.strip()
        time.sleep(2 * (i + 1))
    return None if out else ('__ERR__' + str(last))

def deg2tile(lat, lng, z):
    n = 2 ** z
    x = int((lng + 180) / 360 * n)
    y = int((1 - math.log(math.tan(math.radians(lat)) + 1 / math.cos(math.radians(lat))) / math.pi) / 2 * n)
    return x, y

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--lat', type=float, default=CENTER[0]); ap.add_argument('--lng', type=float, default=CENTER[1])
    ap.add_argument('--radius', type=int, default=1800, help='m')
    ap.add_argument('--skip-tiles', action='store_true')
    a = ap.parse_args()
    os.makedirs(OUT, exist_ok=True)
    man = {'center': [a.lat, a.lng], 'steps': {}}

    # ---- 1) OSM ----
    q = f"""[out:json][timeout:90];
(
  nwr["leisure"="golf_course"](around:{a.radius+1500},{a.lat},{a.lng});
  nwr["golf"](around:{a.radius+1500},{a.lat},{a.lng});
  nwr["natural"="water"](around:{a.radius},{a.lat},{a.lng});
  nwr["landuse"="grass"](around:{a.radius},{a.lat},{a.lng});
  nwr["name"~"おおむらさき|大紫"](around:5000,{a.lat},{a.lng});
);
out body geom;"""
    osm = None
    # 両エンドポイントとも断続的に落ちる(接続リセット/HTMLエラー応答)ため、複数ラウンド試す
    for rnd in range(8):
        for ep in ['https://overpass-api.de/api/interpreter', 'https://overpass.kumi.systems/api/interpreter']:
            r = curl(ep, data=q, retries=1, timeout=150)
            if r and not r.startswith('__ERR__'):
                try:
                    osm = json.loads(r); man['steps']['osm'] = {'endpoint': ep, 'elements': len(osm.get('elements', [])), 'attempts': rnd + 1}; break
                except Exception as e:
                    man['steps']['osm'] = {'endpoint': ep, 'error': 'bad json: ' + r[:300].replace('\n', ' ')}
            else:
                man['steps']['osm'] = {'endpoint': ep, 'error': (r or 'no response')[:300]}
            print('osm fail', rnd, ep, man['steps']['osm'].get('error', '')[:120], flush=True)
            time.sleep(10)
        if osm: break
    if osm:
        json.dump(osm, open(os.path.join(OUT, 'osm_golf.json'), 'w'), ensure_ascii=False)
        tags = {}
        for el in osm['elements']:
            for k, v in (el.get('tags') or {}).items():
                if k in ('golf', 'leisure', 'natural', 'landuse', 'sport'):
                    tags[f'{k}={v}'] = tags.get(f'{k}={v}', 0) + 1
        man['steps']['osm']['tag_counts'] = tags
        # ゴルフ場ポリゴンのbbox
        lats, lngs = [], []
        for el in osm['elements']:
            t = el.get('tags') or {}
            if t.get('leisure') == 'golf_course' and 'おおむらさき' in json.dumps(t, ensure_ascii=False) or (t.get('leisure') == 'golf_course' and el.get('bounds') and abs(((el['bounds']['minlat'] + el['bounds']['maxlat']) / 2) - a.lat) < 0.01):
                b = el.get('bounds')
                if b: lats += [b['minlat'], b['maxlat']]; lngs += [b['minlon'], b['maxlon']]
        if lats:
            man['course_bbox_osm'] = [min(lats), min(lngs), max(lats), max(lngs)]

    # bbox: OSM由来があればそれ+150m、なければ中心±radius
    if man.get('course_bbox_osm'):
        s, w, n, e = man['course_bbox_osm']; pad = 0.0015
        bbox = [s - pad, w - pad, n + pad, e + pad]
    else:
        dlat = a.radius / 111000; dlng = a.radius / (111000 * math.cos(math.radians(a.lat)))
        bbox = [a.lat - dlat, a.lng - dlng, a.lat + dlat, a.lng + dlng]
    man['bbox'] = bbox

    # ---- 2) GSI tiles ----
    if not a.skip_tiles:
        layers = [('seamlessphoto', 'jpg', [16, 17, 18]), ('dem5a_png', 'png', [15]), ('dem_png', 'png', [14]), ('std', 'png', [16])]
        for layer, ext, zs in layers:
            got = miss = 0
            for z in zs:
                x0, y0 = deg2tile(bbox[2], bbox[1], z); x1, y1 = deg2tile(bbox[0], bbox[3], z)
                for x in range(x0, x1 + 1):
                    for y in range(y0, y1 + 1):
                        out = os.path.join(OUT, 'tiles', layer, str(z), str(x), f'{y}.{ext}')
                        if os.path.exists(out) and os.path.getsize(out) > 0: got += 1; continue
                        if curl(f'https://cyberjapandata.gsi.go.jp/xyz/{layer}/{z}/{x}/{y}.{ext}', out=out, retries=2, timeout=30): got += 1
                        else: miss += 1
                        time.sleep(0.05)
            man['steps'][f'gsi_{layer}'] = {'zooms': zs, 'ok': got, 'missing': miss}
            print(layer, got, miss, flush=True)

    # ---- 3) 公式サイト ----
    base = 'https://reserve.accordiagolf.com/golfCourse/saitama/oomurasaki/'
    pages = {}
    for name in ['', 'layout', 'detail']:
        html = curl(base + name)
        if html and not html.startswith('__ERR__'):
            open(os.path.join(OUT, f'accordia_{name or "top"}.html'), 'w').write(html)
            pages[name or 'top'] = len(html)
            if name == 'layout':
                imgs = sorted(set(re.findall(r'(?:src|data-src|href)=["\']([^"\']+\.(?:png|jpe?g|webp|svg)(?:\?[^"\']*)?)', html, re.I)))
                man['steps']['accordia_layout_images_found'] = len(imgs)
                n = 0
                for u in imgs:
                    full = urllib.parse.urljoin(base + name, u)
                    if 'accordiagolf' not in full: continue
                    fn = re.sub(r'[^A-Za-z0-9._-]', '_', urllib.parse.urlparse(full).path.strip('/'))[-120:]
                    if curl(full, out=os.path.join(OUT, 'accordia_img', fn), retries=1, timeout=30): n += 1
                man['steps']['accordia_layout_images_saved'] = n
        else:
            pages[name or 'top'] = 'error: ' + (html or '')[:200]
    man['steps']['accordia_pages'] = pages

    json.dump(man, open(os.path.join(OUT, 'manifest.json'), 'w'), ensure_ascii=False, indent=1)
    print(json.dumps(man, ensure_ascii=False, indent=1))

if __name__ == '__main__':
    main()
