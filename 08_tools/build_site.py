#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""编译单版本浏览页：王雪苔《辅行诀脏腑用药法要校注考证》

输入（均为已验收回传件与派发页影，只读）：
  40_return/41_return_tmp/FXJ0401..0405/正文.md  → 繁体本 p15–49
  40_return/41_return_tmp/FXJ0406..0407/正文.md  → 简体本 p50–73
  40_return/41_return_tmp/FXJ0408/正文.md        → 图表 p38–39
  30_dispatch/FXJ04xx_src/原页/*.png             → 页影
  06_rulings/校正表_B4.csv                        → 页级校记

输出：
  90_out/wxt/index.html   单版本浏览页（左页影右文字，可翻页）
  90_out/wxt/pages/*.jpg  页影
  data 内嵌于 HTML，不依赖后端。

规矩：页面只由本脚本生成，不手改 90_out；产物只写「据王雪苔校注考证本（人民军医 2009）」。
"""
import os, re, csv, json, html
from PIL import Image

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RET = os.path.join(BASE, '40_return/41_return_tmp')
DISP = os.path.join(BASE, '30_dispatch')
OUT = os.path.join(BASE, '90_out/wxt')

PARTS = [
    ('繁', '繁體字校注本', '经王雪苔校注的繁体正文（含双行校注）', [
        ('FXJ0401', 15, 20), ('FXJ0402', 21, 25), ('FXJ0403', 26, 31),
        ('FXJ0404', 32, 37), ('FXJ0405', 40, 49)]),
    ('图', '图表（药表与体用图）', '诸药之精二十五味表、五味补泻体用图', [
        ('FXJ0408', 38, 39)]),
    ('简', '簡化字釐定本', '校者厘定的简体读本（经文，无校注）', [
        ('FXJ0406', 50, 61), ('FXJ0407', 62, 73)]),
]

PAGE_RE = re.compile(r'^##\s*p0*(\d+)')

def parse_md(path):
    pages = {}
    cur = None
    for line in open(path, encoding='utf-8'):
        m = PAGE_RE.match(line)
        if m:
            cur = int(m.group(1))
            pages[cur] = {'printed': None, 'blocks': []}
            m2 = re.search(r'书内第\s*(\d+)\s*页', line)
            if m2:
                pages[cur]['printed'] = int(m2.group(1))
            continue
        if cur is None:
            continue
        s = line.rstrip('\n')
        if not s.strip():
            continue
        kind = 'note' if s.startswith('>') else 'text'
        if kind == 'note':
            s = re.sub(r'^>\s*', '', s)
        pages[cur]['blocks'].append({'k': kind, 't': s})
    return pages

def load_simp_map():
    """从已验收的双记 CSV 建「原字→简体」字表（一字一映射，取最常见）。"""
    from collections import Counter, defaultdict
    m = defaultdict(Counter)
    for pid in ['FXJ0401', 'FXJ0402', 'FXJ0403', 'FXJ0404', 'FXJ0405', 'FXJ0408']:
        f = os.path.join(RET, pid, f'交付_{pid}.csv')
        if not os.path.exists(f):
            continue
        for r in csv.DictReader(open(f, encoding='utf-8-sig')):
            yw = (r.get('原文字') or '').strip()
            jt = (r.get('简体') or '').strip()
            if len(yw) == 1 and len(jt) == 1 and yw != jt:
                m[yw][jt] += 1
    return {k: v.most_common(1)[0][0] for k, v in m.items()}


def load_corrections():
    p = os.path.join(BASE, '06_rulings/校正表_B4.csv')
    m = {}
    if not os.path.exists(p):
        return m
    for r in csv.DictReader(open(p, encoding='utf-8-sig')):
        try:
            pg = int(r['页'])
        except Exception:
            continue
        m.setdefault(pg, []).append({
            'pos': r.get('位置', ''), 'got': r.get('交付作', ''),
            'should': r.get('应为', ''), 'state': r.get('状态', '')})
    return m

def main():
    os.makedirs(os.path.join(OUT, 'pages'), exist_ok=True)
    corr = load_corrections()
    smap = load_simp_map()
    data = {'book': '《辅行诀脏腑用药法要校注考证》',
            'source': '《辅行诀脏腑用药法要校注考证》',
            'parts': []}

    for pcode, pname, pdesc, packs in PARTS:
        part = {'code': pcode, 'name': pname, 'desc': pdesc, 'pages': []}
        for pid, start, end in packs:
            md = os.path.join(RET, pid, '正文.md')
            if not os.path.exists(md):
                print(f'  ! 缺 {md}')
                continue
            pages = parse_md(md)
            for n in range(start, end + 1):
                info = pages.get(n)
                if info is None:
                    part['pages'].append({'pdf': n, 'printed': n - 12,
                                          'blocks': [{'k': 'note', 't': '（本页无转录内容）'}],
                                          'img': None, 'fix': corr.get(n, [])})
                    continue
                src_img = os.path.join(DISP, f'{pid}_src/原页', f'p{n:04d}.png')
                jpg_name = f'p{n:04d}.jpg'
                if os.path.exists(src_img):
                    im = Image.open(src_img).convert('L')
                    im.thumbnail((1500, 2200))
                    im.save(os.path.join(OUT, 'pages', jpg_name), 'JPEG', quality=82, optimize=True)
                else:
                    jpg_name = None
                blocks = []
                for b in info['blocks']:
                    nb = dict(b)
                    if pcode != '简':
                        nb['s'] = ''.join(smap.get(c, c) for c in b['t'])
                    blocks.append(nb)
                part['pages'].append({
                    'pdf': n,
                    'printed': info['printed'] if info['printed'] else n - 12,
                    'blocks': blocks,
                    'img': jpg_name,
                    'fix': corr.get(n, []),
                })
        # 章节目录：繁/图用已核实的篇界（正文里篇题行不全），简本按篇题识别
        HARD = {
            '繁': [('序文', 15), ('辨肝臟病證文並方', 16), ('辨心臟病證文並方', 21),
                   ('辨脾臟病證文並方', 24), ('辨肺臟病證文並方', 26), ('辨腎臟病證文並方', 29),
                   ('救諸病誤治方', 32), ('救諸勞損病方', 35), ('外感天行病方', 40),
                   ('治中惡卒死方', 45), ('附啟喉熨耳方', 49)],
            '图': [('藥表與體用圖', 38)],
        }
        lo = part['pages'][0]['pdf'] if part['pages'] else 0
        hi = part['pages'][-1]['pdf'] if part['pages'] else 0
        if pcode in HARD:
            part['chapters'] = [{'name': n, 'pdf': p0} for n, p0 in HARD[pcode]
                                if lo <= p0 <= hi]
        else:
            import re as _re
            CH = _re.compile(r'^(辨[肝心脾肺肾][脏臟藏]病[证證]文)')
            part['chapters'] = []
            for pg in part['pages']:
                for b in pg['blocks']:
                    if b['k'] != 'text':
                        continue
                    m = CH.match(_re.sub(r'[【】〔〕「」\s]', '', b['t'].strip()))
                    if m and (not part['chapters'] or part['chapters'][-1]['name'] != m.group(1)):
                        part['chapters'].append({'name': m.group(1), 'pdf': pg['pdf']})
            if not part['chapters'] or part['chapters'][0]['pdf'] != lo:
                part['chapters'].insert(0, {'name': '簡化字釐定本·卷首', 'pdf': lo})
        data['parts'].append(part)

    total = sum(len(p['pages']) for p in data['parts'])
    write_html(data)
    print(f'站点已生成：90_out/wxt/index.html  共 {total} 页')

def write_html(data):
    js = json.dumps(data, ensure_ascii=False)
    tpl = open(os.path.join(BASE, '08_tools/site_template.html'), encoding='utf-8').read()
    doc = tpl.replace('__TITLE__', data['book']).replace('__DATA__', js)
    open(os.path.join(OUT, 'index.html'), 'w', encoding='utf-8').write(doc)

if __name__ == '__main__':
    main()
