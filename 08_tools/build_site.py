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
    data = {'book': '輔行訣臟腑用藥法要 · 王雪苔校注考證本',
            'source': '据王雪苔《辅行诀脏腑用药法要校注考证》（人民军医出版社 2009）扫描页影转录',
            'status': 'AI 视觉转录单遍初稿；派发方抽字核验，**抽验范围之外未核**。未核部分不得当作已核数据引用。',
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
                part['pages'].append({
                    'pdf': n,
                    'printed': info['printed'] if info['printed'] else n - 12,
                    'blocks': info['blocks'],
                    'img': jpg_name,
                    'fix': corr.get(n, []),
                })
        data['parts'].append(part)

    total = sum(len(p['pages']) for p in data['parts'])
    write_html(data)
    print(f'站点已生成：90_out/wxt/index.html  共 {total} 页')

def write_html(data):
    js = json.dumps(data, ensure_ascii=False)
    doc = '''<!DOCTYPE html>
<html lang="zh-Hans">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>__TITLE__</title>
<style>
:root{--bg:#faf8f4;--ink:#23201c;--muted:#6f665c;--line:#e2dcd2;--acc:#8c2f1e;--acc2:#b8860b;--card:#fff}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.9 "Songti SC","Noto Serif CJK SC",serif}
header{padding:18px 22px 12px;border-bottom:1px solid var(--line);background:var(--card)}
h1{margin:0 0 4px;font-size:20px;letter-spacing:.02em}
.meta{font-size:12.5px;color:var(--muted);line-height:1.7}
.meta b{color:var(--acc)}
.wrap{display:flex;min-height:calc(100vh - 150px)}
aside{width:240px;border-right:1px solid var(--line);padding:10px 0;overflow:auto;background:var(--card);flex:none}
.part{margin:8px 0 2px;padding:6px 14px;font-size:12.5px;color:var(--muted);letter-spacing:.06em;border-top:1px solid var(--line)}
.part:first-child{border-top:0}
.plist a{display:flex;justify-content:space-between;gap:8px;padding:5px 14px;text-decoration:none;color:var(--ink);font-size:13px}
.plist a:hover{background:#f2ece2}
.plist a.on{background:#efe4d3;border-left:3px solid var(--acc);padding-left:11px}
.plist .n{color:var(--muted);font-size:12px}
main{flex:1;display:flex;gap:18px;padding:18px 22px 40px;align-items:flex-start}
figure{margin:0;flex:0 0 44%;max-width:560px;position:sticky;top:16px}
figure img{width:100%;border:1px solid var(--line);background:#fff;box-shadow:0 1px 3px rgba(0,0,0,.06)}
figcaption{font-size:12px;color:var(--muted);margin-top:6px;display:flex;justify-content:space-between}
.text{flex:1;min-width:0;max-width:760px}
.text h2{font-size:15px;color:var(--muted);font-weight:400;margin:0 0 10px;letter-spacing:.04em}
p{margin:0 0 .85em;text-align:justify}
.note{font-size:13px;color:#5d5449;padding-left:.2em;border-left:2px solid #d8cfc2;margin:2px 0 6px .2em;line-height:1.75}
.fix{background:#fff6e8;border:1px solid #ecd9b8;border-radius:6px;padding:10px 12px;font-size:13px;margin:14px 0 0;color:#6b4c17}
.fix b{color:var(--acc)}
nav{position:fixed;right:16px;bottom:14px;display:flex;gap:8px;z-index:5}
nav button{border:1px solid var(--line);background:var(--card);border-radius:999px;padding:7px 14px;font-size:13px;cursor:pointer}
nav button:hover{border-color:var(--acc);color:var(--acc)}
.hint{font-size:11.5px;color:var(--muted);position:fixed;left:250px;bottom:16px}
@media (max-width:900px){main{flex-direction:column}figure{position:static;flex:none;max-width:none;width:100%}aside{display:none}.hint{display:none}}
</style>
</head>
<body>
<header>
  <h1 id="bk"></h1>
  <div class="meta" id="mt"></div>
</header>
<div class="wrap">
  <aside id="side"></aside>
  <main>
    <figure>
      <img id="pg" alt="页影">
      <figcaption><span id="pgno"></span><span id="pdfno"></span></figcaption>
    </figure>
    <div class="text" id="tx"></div>
  </main>
</div>
<nav><button id="prev">← 上一页</button><button id="next">下一页 →</button></nav>
<div class="hint">← → 翻页</div>
<script>
const D = __DATA__;
let flat = [];
document.getElementById('bk').textContent = D.book;
document.getElementById('mt').innerHTML = '来源：' + D.source + '<br><b>状态：</b>' + D.status;
const side = document.getElementById('side');
D.parts.forEach((p, pi) => {
  const h = document.createElement('div'); h.className='part';
  h.textContent = p.code + '｜' + p.name; side.appendChild(h);
  const box = document.createElement('div'); box.className='plist'; side.appendChild(box);
  p.pages.forEach((pg, gi) => {
    const a = document.createElement('a'); a.href='#';
    a.innerHTML = '<span>書内 ' + pg.printed + '</span><span class="n">PDF ' + pg.pdf + '</span>';
    a.onclick = e => { e.preventDefault(); show(pi, gi); };
    a.id = 'a-' + pi + '-' + gi; box.appendChild(a);
    flat.push([pi, gi]);
  });
});
function esc(s){const d=document.createElement('div');d.textContent=s;return d.innerHTML;}
function show(pi, gi){
  const p = D.parts[pi], pg = p.pages[gi];
  document.querySelectorAll('.plist a').forEach(x=>x.classList.remove('on'));
  const cur = document.getElementById('a-'+pi+'-'+gi); if(cur) cur.classList.add('on');
  const img = document.getElementById('pg');
  if (pg.img) { img.src = 'pages/' + pg.img; img.style.display='block'; }
  else { img.removeAttribute('src'); img.style.display='none'; }
  document.getElementById('pgno').textContent = '書内第 ' + pg.printed + ' 页';
  document.getElementById('pdfno').textContent = 'PDF p' + pg.pdf;
  let h = '<h2>' + esc(p.name) + '　·　書内第 ' + pg.printed + ' 頁</h2>';
  pg.blocks.forEach(b => {
    h += b.k === 'note' ? '<div class="note">' + esc(b.t) + '</div>'
                        : '<p>' + esc(b.t) + '</p>';
  });
  if (pg.fix && pg.fix.length) {
    h += '<div class="fix"><b>校记（' + pg.fix.length + '）</b><br>' + pg.fix.map(f =>
      esc(f.pos) + '：交付作「' + esc(f.got) + '」／应为「' + esc(f.should) + '」　[' + esc(f.state) + ']'
    ).join('<br>') + '</div>';
  }
  document.getElementById('tx').innerHTML = h;
  window.scrollTo({top:0,behavior:'instant'});
  location.hash = pi + '-' + gi;
}
function step(d){
  const h = location.hash.replace('#','').split('-').map(Number);
  let idx = flat.findIndex(x => x[0]===h[0] && x[1]===h[1]);
  if (idx < 0) idx = 0;
  idx = Math.min(flat.length-1, Math.max(0, idx + d));
  show(flat[idx][0], flat[idx][1]);
}
document.getElementById('prev').onclick = () => step(-1);
document.getElementById('next').onclick = () => step(1);
document.addEventListener('keydown', e => {
  if (e.key === 'ArrowLeft') step(-1);
  if (e.key === 'ArrowRight') step(1);
});
const h0 = location.hash.replace('#','').split('-').map(Number);
if (h0.length===2 && !isNaN(h0[0])) show(h0[0], h0[1]); else show(0,0);
</script>
</body>
</html>'''.replace('__TITLE__', data['book']).replace('__DATA__', js)
    open(os.path.join(OUT, 'index.html'), 'w', encoding='utf-8').write(doc)

if __name__ == '__main__':
    main()
