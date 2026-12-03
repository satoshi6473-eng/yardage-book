#!/usr/bin/env python3
"""ホール番号の自動推定（人手なし）
 入力: OSM (フェアウェイ/グリーン/池/バンカー) + 公式サイトのスコア表(HTML)
 手順: 1) スコア表を解析 2) OSMからホール単位(フェアウェイ+グリーン / Par3はグリーンのみ)を構成
       3) 「前ホールのグリーン→次ホールのティー」の近接で9ホールの連鎖を探索 4) パー列・距離列でコース(東/中/西)に対応付け
 出力: data/derived/holes.json (ティー推定・グリーン・番号), data/derived/infer_report.json"""
import json, os, re, html, math, itertools, sys
import numpy as np
from matplotlib.path import Path
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, 'data', 'raw'); DER = os.path.join(ROOT, 'data', 'derived')
YD = 0.9144

# ---------- 地理ユーティリティ (ローカル平面座標 m) ----------
LAT0, LNG0 = 36.0662, 139.3360
def xy(lat, lng): return np.array([(lng - LNG0) * 111320 * math.cos(math.radians(LAT0)), (lat - LAT0) * 110574])
def ll(p): return [LAT0 + p[1] / 110574, LNG0 + p[0] / (111320 * math.cos(math.radians(LAT0)))]
def poly_area(P):
    x, y = P[:, 0], P[:, 1]; return 0.5 * abs(np.dot(x, np.roll(y, 1)) - np.dot(y, np.roll(x, 1)))
def dist_pt_poly(p, P):
    """点とポリゴン境界/内部の距離 (内部なら0)"""
    if Path(P).contains_point(p): return 0.0
    d = np.inf
    for i in range(len(P)):
        a, b = P[i], P[(i + 1) % len(P)]; ab = b - a; t = np.clip(np.dot(p - a, ab) / (np.dot(ab, ab) + 1e-9), 0, 1)
        d = min(d, np.linalg.norm(p - (a + t * ab)))
    return d

# ---------- 1) スコア表 ----------
def parse_scorecard():
    h = open(os.path.join(RAW, 'accordia_layout.html'), encoding='utf-8', errors='ignore').read()
    t = re.sub(r'<script.*?</script>|<style.*?</style>', '', h, flags=re.S)
    t = html.unescape(re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', t)))
    holes = []
    # "東 HOLE:1 PAR 5 Aグリーン Blue 477 White 477 Green 446 Red 390 Bグリーン Blue 452 ..." の繰り返し
    cur_course = None
    for m in re.finditer(r'(?:(東|中|西|南|北)\s+)?HOLE:(\d+)\s+PAR\s+(\d)\s+Aグリーン\s+Blue\s+(\d+)\s+White\s+(\d+)\s+Green\s+(\d+)\s+Red\s+(\d+)(?:\s+Bグリーン\s+Blue\s+(\d+)\s+White\s+(\d+)\s+Green\s+(\d+)\s+Red\s+(\d+))?', t):
        if m.group(1): cur_course = m.group(1)
        A = [int(m.group(i)) for i in (4, 5, 6, 7)]; B = [int(m.group(i)) for i in (8, 9, 10, 11)] if m.group(8) else None
        holes.append({'course': cur_course, 'no': int(m.group(2)), 'par': int(m.group(3)), 'A': A, 'B': B})
    # HDCP は別表 ("HOLE PAR Blue Tee White Tee Green Tee Red Tee HDCP 1 5 560 537 514 455 5 ...")
    hd = {}
    for cm in re.finditer(r'(東|中|西)\s+Aグリーン\s+HO\s*LE\s+PAR\s+Blue\s+Tee\s+White\s+Tee\s+Green\s+Tee\s+Red\s+Tee\s+HDCP((?:\s+\d+\s+\d\s+\d+\s+\d+\s+\d+\s+\d+\s+\d+){9})', t):
        nums = list(map(int, re.findall(r'\d+', cm.group(2))))
        for i in range(9):
            r = nums[i * 7:(i + 1) * 7]; hd[(cm.group(1), r[0])] = r[6]
    for hh in holes: hh['hdcp'] = hd.get((hh['course'], hh['no']))
    # 重複排除（ページ内で2回出る場合）
    seen = {}; out = []
    for hh in holes:
        k = (hh['course'], hh['no'])
        if k not in seen: seen[k] = 1; out.append(hh)
    return out

# ---------- 2) OSM 幾何 ----------
def load_osm(course_name='おおむらさき'):
    osm = json.load(open(os.path.join(RAW, 'osm_golf.json')))
    course = None
    for el in osm['elements']:
        tg = el.get('tags') or {}
        if tg.get('leisure') == 'golf_course' and course_name in tg.get('name', '') and el['type'] == 'way':
            course = np.array([xy(p['lat'], p['lon']) for p in el['geometry']])
    cp = Path(course)
    feats = {'fairway': [], 'green': [], 'bunker': [], 'water': [], 'tee': []}
    for el in osm['elements']:
        tg = el.get('tags') or {}
        k = tg.get('golf') or ('water' if tg.get('natural') == 'water' else None)
        if k not in feats or el['type'] != 'way' or 'geometry' not in el: continue
        P = np.array([xy(p['lat'], p['lon']) for p in el['geometry']])
        if len(P) < 4: continue
        c = P.mean(axis=0)
        if not cp.contains_point(c): continue
        feats[k].append({'id': el['id'], 'P': P, 'c': c, 'area': poly_area(P)})
    return course, feats

def axis_ends(P):
    """ポリゴンの主軸方向の両端点"""
    c = P.mean(axis=0); U, S, Vt = np.linalg.svd(P - c, full_matrices=False); v = Vt[0]
    proj = (P - c) @ v
    return P[np.argmin(proj)], P[np.argmax(proj)], v

def build_units(feats):
    """フェアウェイ(複数ポリゴンの連結も含む)+グリーンのホール単位、および単独グリーン(Par3候補)"""
    fw = feats['fairway']; gr = feats['green']
    # フェアウェイ同士が近い(60m以内)なら同一ホールとして連結
    n = len(fw); parent = list(range(n))
    def find(i):
        while parent[i] != i: parent[i] = parent[parent[i]]; i = parent[i]
        return i
    for i in range(n):
        for j in range(i + 1, n):
            d = min(dist_pt_poly(p, fw[j]['P']) for p in fw[i]['P'][::max(1, len(fw[i]['P']) // 25)])
            if d < 45: parent[find(i)] = find(j)
    groups = {}
    for i in range(n): groups.setdefault(find(i), []).append(i)
    units = []; used_green = set()
    glist = sorted(groups.values(), key=lambda g: -sum(fw[i]['area'] for i in g))   # 大きいフェアウェイから優先してグリーンを割り当て
    for g in glist:
        P = np.vstack([fw[i]['P'] for i in g])
        a, b, v = axis_ends(P)
        if np.linalg.norm(a - b) < 120: continue   # 断片は捨てる(Par3候補側で拾う)
        # 各端から近いグリーン
        def near_greens(pt, r=110):
            out = []
            for gi, G in enumerate(gr):
                if gi in used_green: continue
                d = dist_pt_poly(pt, G['P'])
                if d < r: out.append((d, gi))
            return sorted(out)
        na, nb = near_greens(a), near_greens(b)
        if not na and not nb: continue
        # グリーン端 = 近いグリーンがある側（両側にあれば、より近い側）
        if na and (not nb or na[0][0] <= nb[0][0]): gend, send, gl = a, b, na
        else: gend, send, gl = b, a, nb
        greens = [gi for d, gi in gl if d < 110][:2]
        used_green.update(greens)
        gc = np.mean([gr[gi]['c'] for gi in greens], axis=0)
        units.append({'kind': 'fw', 'fw_ids': [fw[i]['id'] for i in g], 'green_ids': [gr[gi]['id'] for gi in greens], 'greens': greens,
                      'green': gc, 'start': send, 'fw_len': float(np.linalg.norm(gend - send)), 'fw_area': float(sum(fw[i]['area'] for i in g)),
                      'dir': (gc - send) / (np.linalg.norm(gc - send) + 1e-9)})
    # 残ったグリーン → Par3 候補（近接する2グリーンは同一ホール）
    rest = [gi for gi in range(len(gr)) if gi not in used_green]
    while rest:
        gi = rest.pop(0); grp = [gi]
        for gj in rest[:]:
            if np.linalg.norm(gr[gi]['c'] - gr[gj]['c']) < 70: grp.append(gj); rest.remove(gj)
        gc = np.mean([gr[g]['c'] for g in grp], axis=0)
        units.append({'kind': 'p3', 'fw_ids': [], 'green_ids': [gr[g]['id'] for g in grp], 'greens': grp, 'green': gc, 'start': None, 'fw_len': 0.0, 'fw_area': 0.0, 'dir': None})
    return units

# ---------- 3) 連鎖探索 ----------
def predict_tee(u, L_m):
    """スコア表の長さ L からティー位置を推定（グリーンから逆方向に L）"""
    if u['dir'] is None: return None
    return u['green'] - u['dir'] * L_m

def solve(units, card, clubhouse):
    """各コース9ホールの並びを、(1) Par3⇔p3ユニット (2) 長さ整合 (3) 連鎖距離 (4) 1番ティー/9番グリーンがクラブハウス近傍 で探索"""
    courses = sorted(set(h['course'] for h in card), key=lambda c: ['東', '中', '西'].index(c) if c in ['東', '中', '西'] else 9)
    def L_of(h): return h['A'][0] * YD   # Blue/Aグリーン
    def fits(h, u):
        if h['par'] == 3: return u['kind'] == 'p3'
        if u['kind'] != 'fw': return True   # フェアウェイ未登録のホール(ペナルティで扱う)
        L = L_of(h)
        return u['fw_len'] < L + 40 and u['fw_len'] > L * 0.3
    def tee_of(h, u, prev_green):
        if u['kind'] == 'fw': return predict_tee(u, L_of(h))
        # Par3: ティーはグリーンから L 離れ、前ホールグリーン(またはクラブハウス)に最も近い方向
        L = L_of(h); ref = prev_green if prev_green is not None else clubhouse
        v = ref - u['green']; d = np.linalg.norm(v)
        return u['green'] + v / (d + 1e-9) * L
    results = {}; all_used = set()
    for c in courses:
        hs = sorted([h for h in card if h['course'] == c], key=lambda h: h['no'])
        best = (np.inf, None)
        # ビームサーチ
        beam = [(0.0, [], None)]
        for k, h in enumerate(hs):
            nb = []
            for cost, seq, prev_green in beam:
                for ui, u in enumerate(units):
                    if ui in seq or ui in all_used or not fits(h, u): continue
                    tee = tee_of(h, u, prev_green)
                    ref = prev_green if prev_green is not None else clubhouse
                    d = np.linalg.norm(tee - ref)
                    # 1番ティーはクラブハウスから 400m 以内, 以降は前グリーンから 250m 以内を基本に、超過はペナルティ
                    lim = 450 if k == 0 else 220
                    pen = max(0, d - lim) * 3 + d * 0.3
                    # 長さ整合ペナルティ (fwユニット): フェアウェイ長が L に比べ短すぎる
                    if u['kind'] == 'fw': pen += max(0, (L_of(h) - 120) - u['fw_len'] - 60) * 0.5
                    else: pen += 150 if h['par'] > 3 else 0
                    nb.append((cost + pen, seq + [ui], u['green']))
            nb.sort(key=lambda x: x[0]); beam = nb[:400]
            if not beam: print(c, 'no candidates at hole', h['no']); break
        if beam:
            # 9番グリーンがクラブハウス近傍
            scored = [(cost + max(0, np.linalg.norm(g - clubhouse) - 450) * 2, seq, g) for cost, seq, g in beam]
            scored.sort(key=lambda x: x[0]); best = scored[0]
            all_used.update(best[1]); results[c] = {'cost': float(best[0]), 'seq': best[1], 'alt_cost': float(scored[1][0]) if len(scored) > 1 else None,
                                                      'alt_seq': scored[1][1] if len(scored) > 1 else None}
    return results, courses

def main():
    card = parse_scorecard()
    course, feats = load_osm()
    units = build_units(feats)
    # クラブハウス: コース中心付近で、フェアウェイでもグリーンでもない大きな明るい屋根 → ここでは簡易にコース多角形の重心を使用
    clubhouse = course.mean(axis=0)
    cards = {c: [h for h in card if h['course'] == c] for c in set(h['course'] for h in card)}
    print('scorecard holes:', len(card), {c: len(v) for c, v in cards.items()})
    print('units:', len(units), 'fw:', sum(1 for u in units if u['kind'] == 'fw'), 'p3:', sum(1 for u in units if u['kind'] == 'p3'))
    for i, u in enumerate(units):
        print(i, u['kind'], 'fw_len=%.0f' % u['fw_len'], 'greens', len(u['greens']), 'green@', np.round(u['green']).tolist(), 'start@', None if u['start'] is None else np.round(u['start']).tolist())
    res, courses = solve(units, card, clubhouse)
    out = []; rep = {'units': len(units), 'clubhouse': ll(clubhouse), 'courses': {}}
    for c in courses:
        if c not in res: rep['courses'][c] = 'unsolved'; continue
        r = res[c]; hs = sorted([h for h in card if h['course'] == c], key=lambda h: h['no'])
        prev = None; rows = []
        for h, ui in zip(hs, r['seq']):
            u = units[ui]; L = h['A'][0] * YD
            if u['kind'] == 'fw': tee = u['green'] - u['dir'] * L
            else:
                ref = prev if prev is not None else clubhouse; v = ref - u['green']; tee = u['green'] + v / (np.linalg.norm(v) + 1e-9) * L
            d_prev = None if prev is None else float(np.linalg.norm(tee - prev))
            rows.append({'no': h['no'], 'par': h['par'], 'unit': ui, 'kind': u['kind'], 'L_yd': h['A'][0], 'fw_len_m': round(u['fw_len']), 'walk_from_prev_m': None if d_prev is None else round(d_prev)})
            out.append({'id': f'{c}{h["no"]}', 'course': c, 'no': h['no'], 'par': h['par'], 'hdcp': h.get('hdcp'), 'yardsA': h['A'], 'yardsB': h['B'],
                        'tee': ll(tee), 'green': ll(u['green']), 'tee_source': 'estimated_from_length', 'green_source': 'osm', 'osm_green_ids': u['green_ids'], 'osm_fairway_ids': u['fw_ids'],
                        'confidence': None})
            prev = u['green']
        rep['courses'][c] = {'cost': r['cost'], 'alt_cost': r['alt_cost'], 'same_as_alt': r['alt_seq'] == r['seq'], 'rows': rows}
        print(c, 'cost=%.0f alt=%.0f' % (r['cost'], r['alt_cost'] or -1))
        for row in rows: print('  ', row)
    json.dump(out, open(os.path.join(DER, 'holes.json'), 'w'), ensure_ascii=False, indent=1)
    json.dump(rep, open(os.path.join(DER, 'infer_report.json'), 'w'), ensure_ascii=False, indent=1)
    json.dump(card, open(os.path.join(DER, 'scorecard.json'), 'w'), ensure_ascii=False, indent=1)

if __name__ == '__main__':
    main()
