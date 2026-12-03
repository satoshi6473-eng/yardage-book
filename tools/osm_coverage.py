#!/usr/bin/env python3
"""日本全体でOSMにホール線(golf=hole)が登録されているゴルフ場がどれだけあるかを数える。
出力: data/raw/osm_coverage_jp.json"""
import json, os, subprocess, time, math
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'data', 'raw', 'osm_coverage_jp.json')
Q_COUNT = '''[out:json][timeout:300];
area["ISO3166-1"="JP"]["admin_level"="2"]->.jp;
way["leisure"="golf_course"](area.jp); out count;
relation["leisure"="golf_course"](area.jp); out count;
way["golf"="hole"](area.jp); out count;
way["golf"="tee"](area.jp); out count;
way["golf"="green"](area.jp); out count;
way["golf"="fairway"](area.jp); out count;'''
Q_HOLES = '''[out:json][timeout:300];
area["ISO3166-1"="JP"]["admin_level"="2"]->.jp;
way["golf"="hole"](area.jp); out center tags;'''
def run(q):
    for ep in ['https://overpass-api.de/api/interpreter', 'https://overpass.kumi.systems/api/interpreter']:
        for i in range(4):
            r = subprocess.run(['curl', '-sS', '-f', '--max-time', '320', '--data-urlencode', 'data=' + q, ep], capture_output=True, text=True)
            if r.returncode == 0:
                try: return json.loads(r.stdout)
                except Exception: pass
            time.sleep(10 * (i + 1))
    return None
res = {'counts': None, 'courses_with_holes': None, 'holes_with_ref': None}
c = run(Q_COUNT)
if c: res['counts'] = [e.get('tags') for e in c.get('elements', [])]
h = run(Q_HOLES)
if h:
    els = [e for e in h.get('elements', []) if 'center' in e]
    res['hole_ways'] = len(els)
    res['holes_with_ref'] = sum(1 for e in els if (e.get('tags') or {}).get('ref'))
    # 1.5km でクラスタ → コース数の概算
    pts = [(e['center']['lat'], e['center']['lon']) for e in els]; clusters = []
    for lat, lon in pts:
        for cl in clusters:
            if abs(cl[0] - lat) < 0.014 and abs(cl[1] - lon) < 0.017: cl[2] += 1; break
        else: clusters.append([lat, lon, 1])
    res['courses_with_holes'] = len(clusters)
    res['courses_with_9plus_holes'] = sum(1 for cl in clusters if cl[2] >= 9)
    res['cluster_sample'] = clusters[:50]
json.dump(res, open(OUT, 'w'), ensure_ascii=False, indent=1)
print(json.dumps(res, ensure_ascii=False)[:2000])
