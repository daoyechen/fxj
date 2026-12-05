#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把传承集 OCR 原文按「本 → 篇」切分，输出可读 markdown。

用法：
  python3 08_tools/split_ben.py <本序> [--out 目录]

本序用中文数字（一、二、…、二十一）。产出 <本名>.md。

只做三件事：清页眉页脚、按篇标题切段、加出处头。**不改字、不补字、不校订。**
OCR 错字原样保留，因为这是「原样转录」，校订属另一层。
"""
import os, re, sys, json

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAGES = os.path.join(BASE, '04_packages/ocr/FX-022_传承集/pages')

# 本序 → (本名, 起始页, 结束页)；结束页 = 下一本起始页 − 1
BEN = {
    '一': ('范志良抄本（1965年）', 100, 118),
    '二': ('张大昌抄本（1974年）', 119, 131),
    '三': ('刘德兴抄本（1975年）', 132, 153),
    '四': ('中国中医研究院打印本（1975年）', 154, 169),
    '五': ('衣之镖抄本（1976年）', 170, 190),
    '六': ('孙伯果抄本（1976年）', 191, 210),
    '七': ('丁勤喜抄本（1979年）', 211, 231),
    '八': ('《张大昌注辅行诀》衣之镖抄本（1979年）', 232, 257),
    '九': ('刘世忠抄本（1979年）', 258, 272),   # 2026-12-05 看图定：p258 为第九本起始页
    '十': ('张偓南别集本（1980年）', 273, 275),
    '十一': ('《张大昌注辅行诀》刘德兴所藏抄本（1983年）', 276, 304),
    '十二': ('赵俊欣抄本（1985年）', 305, 320),
    '十三': ('周连淼（森）抄本（1966年内容，1989年过录）', 321, 339),
    '十四': ('刘祥之抄本（1998年）', 340, 364),
    '十五': ('王子旭抄本（1964年内容，过录时间不详）', 365, 381),
    '十六': ('范志良第二次抄本（1972年前）', 382, 402),
    '十七': ('张大昌抄本残卷（1977年前）', 403, 412),
    '十八': ('王云亭抄本（1979年后）', 413, 430),
    '十九': ('《张大昌注辅行诀》周连淼抄本（1981年后）', 431, 460),
    '二十': ('张义霄抄本（1988年前）', 461, 478),
    '二十一': ('周连淼第二次抄本（1988年后）', 479, 507),
}

DROP_EXACT = {'上篇传承诸本', '上篇 传承诸本', '上篇 传承諸本', '上篇传承諸本',
              '唐以前中医经典丛书', '唐以前中医经典丛书⋯', '传承集',
              '辅行诀五脏用药法要 传承集', '目 录', '目录'}
DROP_RE = [re.compile(r'^《辅行诀》.*抄本第\d+页$'),
           re.compile(r'^《辅行诀》.*第\s*\d+\s*页$'),
           re.compile(r'^\d{1,3}$'),
           re.compile(r'^[•·⋯\.\s]+$')]

PIAN = ['序文', '辨肝脏病证', '辨心脏病证', '又心胞病方', '又心包病方', '辨脾脏病证',
        '辨肺脏病证', '辨肾脏病证', '五脏小补泻', '救诸病误治', '救诸劳损',
        '检录伊尹', '诸药五味', '五味补泻体用图', '外感天行', '治中恶卒死', '启喉', '熨耳']

def clean_lines(t):
    out = []
    for ln in t.split('\n'):
        s = ln.strip()
        if not s:
            continue
        if s in DROP_EXACT:
            continue
        if any(r.match(s) for r in DROP_RE):
            continue
        out.append(s)
    return out

def is_pian_head(s):
    """篇标题 = 短行（≤26 字）、无句读、含篇名特征词。
    各本篇名差异大（「辨肝脏病证文并方」「辨肝脏病证并药第一章」「肝脏病证并治法第一」），
    所以按特征词认，不按固定字符串。"""
    ss = s.replace(' ', '').replace('\u3000', '')
    if len(ss) > 26 or '：' in ss or '。' in ss or '，' in ss:
        return None
    # 书名行、题署行不是篇题
    if '卷' in ss or '撰' in ss or '抄本' in ss or '（19' in ss or '(19' in ss:
        return None
    FEAT = ['序文', '病证', '救诸', '诸药', '体用图', '体用', '外感',
            '卒死', '检录', '汤液经法', '补泻法', '五脏小补泻']
    if any(f in ss for f in FEAT):
        return ss
    return None

# 篇界标志句：本本可能不印篇题，只在正文里点出篇名。
# 2026-12-05 用户授权：命中即正式切分为篇，篇题后缀「（据标志句定位）」，与印出的篇题区分。
MARK = [
 ('救诸病误治', '以救诸病误治'), ('救诸病误治', '救诸误治'),
 ('救诸劳损', '救诸劳损病方'), ('救诸劳损', '诸劳损病方'),
 ('检录伊尹汤液经法方', '检录常情需用'), ('检录伊尹汤液经法方', '检录伊尹'),
 ('检录伊尹汤液经法方', '汤液经法》方'), ('检录伊尹汤液经法方', '尹伊汤液'),
 ('诸药五味五行互含文', '诸药五味'), ('诸药五味五行互含文', '五行互含'),
 ('诸药五味五行互含文', '二十五味'), ('诸药五味五行互含文', '位次涵义表'),
 ('金石草木药五味五行互含文', '金石'), ('金石草木药五味五行互含文', '草木药'),
 ('诸散汤法', '散汤法'), ('诸散汤法', '诸小泻散汤'), ('诸散汤法', '诸大泻散汤'),
 ('治五劳诸方', '治五劳'), ('治五劳诸方', '五劳诸方'),
 ('五味补泻体用图', '体用图'), ('五味补泻体用图', '补泻体用'), ('五味补泻体用图', '汤液图法释'),
 ('外感天行', '外感天行'), ('外感天行', '二旦'), ('外感天行', '六神'),
 ('治中恶卒死', '中恶卒死者'), ('治中恶卒死', '治中恶卒死'), ('治中恶卒死', '卒死中恶'),
 ('附·启喉熨耳', '启喉以通肺气'), ('附·启喉熨耳', '灌耳方'),
 ('附·药释', '药释'), ('附·神仙解语丹', '神仙解语丹'),
 ('附·大小勾陈螣蛇四方', '勾陈'), ('附·大小勾陈螣蛇四方', '螣蛇'),
 ('附·五大补汤异文', '五大补汤'), ('附·药石七味五行互含', '药石七味'),
 ('附·复脉汤注释', '复脉汤'),
]

def mark_candidate(s):
    for pian, key in MARK:
        if key in s:
            return pian
    return None

# 人工校正：本序 → [(篇名, 起始 PDF 页)]。命中该页即在该页前强行起新篇。
# 用于 OCR 无篇题、标志句又抓不到的地方。改这里等于一次显式裁定，须在 CHANGES 留痕。
OVERRIDE = {
}

def main():
    if len(sys.argv) < 2:
        sys.exit('用法: split_ben.py <本序> [--out 目录]')
    no = sys.argv[1]
    outdir = os.path.join(BASE, '04_packages/split')
    if '--out' in sys.argv:
        outdir = sys.argv[sys.argv.index('--out') + 1]
    if no not in BEN:
        sys.exit(f'未知本序：{no}，可选：{" ".join(BEN)}')
    name, s, e = BEN[no]
    os.makedirs(outdir, exist_ok=True)

    lines, pages_used, pages_missing = [], [], []
    for n in range(s, e + 1):
        p = os.path.join(PAGES, f'p{n:04d}.txt')
        if not os.path.exists(p):
            pages_missing.append(n)
            continue
        lines.extend(clean_lines(open(p, encoding='utf-8').read()))
        pages_used.append(n)

    # 丢开头的目录/提要块：连续短行（≤12 字、无标点）超过 6 行，且尚未出现长行
    lead = 0
    short = 0
    for i, ln in enumerate(lines[:25]):   # 只在前 25 行找目录块，避免误吞正文中的药名列表
        ss = ln.replace(' ', '')
        if len(ss) <= 12 and not any(c in ss for c in '。，：；'):
            short += 1
            if short >= 6: lead = i + 1
        else:
            short = 0
            if lead: break
    if lead: lines = lines[lead:]

    # 切篇
    sections, cur, curbuf = [], '（篇前）', []
    marked = set()
    for s2 in lines:
        k = is_pian_head(s2)
        if k:
            sections.append((cur, curbuf)); cur, curbuf = s2, []
        else:
            m = mark_candidate(s2)
            if m and m not in marked and len(curbuf) >= 8:
                marked.add(m)
                # 2026-12-05 用户授权：篇界候选正式切分为篇
                sections.append((cur, curbuf))
                cur, curbuf = f'{m}（据标志句定位）', []
            curbuf.append(s2)
    sections.append((cur, curbuf))

    md = [f'# 辅行诀 · {name}', '',
          f'- 出处：`辅行诀五脏用药法要传承集`（学苑出版社 2008）上篇 第{no}种',
          f'- OCR 页段：PDF p{s}–p{e}（共 {len(pages_used)} 页）',
          f'- 转录层级：**原样转录**，未校订；OCR 讹字原样保留',
          f'- 生成：08_tools/split_ben.py，输入为 OCR 逐页文本', '', '---', '']
    for head, body in sections:
        if not body and head == '（篇前）':
            continue
        md.append(f'## {head}' if head != '（篇前）' else '## （篇前·书名与序文）')
        md.append('')
        if len(body) > 150:
            md.append(f'> ⚠ 本段 {len(body)} 行，偏长。本本此段未印篇题，无法据题切分；可能含多篇，也可能是一篇连排。**未强行切分**，待目视判定。')
            md.append('')
        if len(body) < 3:
            md.append(f'> 卷首总题：本段 {len(body)} 行，作独立条目保留（用户 2026-12-05 定）。')
            md.append('')
        md.extend(body)
        md.append('')

    out = os.path.join(outdir, f'辅行诀_传承集_{no}_{re.sub(r"[（）]", "_", name)}.md')
    with open(out, 'w', encoding='utf-8') as f:
        f.write('\n'.join(md))
    meta = {'本序': no, '本名': name, '页段': f'{s}-{e}', '页数': len(pages_used),
            '缺页': pages_missing, '篇数': len([x for x in sections if x[1] or x[0] != '（篇前）']),
            '字符数': sum(len(''.join(b)) for _, b in sections), '输出': out}
    print(json.dumps(meta, ensure_ascii=False))

if __name__ == '__main__':
    main()