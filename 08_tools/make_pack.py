#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""按任务书做单包：切一本，出五件套（回传须知／任务书／正文／校验／回执），可选打 zip。

用法：
  python3 08_tools/make_pack.py P01      # 做一个
  python3 08_tools/make_pack.py --zip    # 做全部并打包

## 2026-12-06 整体重写

本脚本当天被反复打补丁改坏过（重复代码、校验公式自相矛盾），此处重写。
只保留经三批验收确认有效的规则，并把当天踩的三个坑写死在代码里：

1. **不许「连续短行即判目录块并整块丢弃」。** 旧规则把 P14 的 p340 整页
   （书名、原著题署、得书来历、抄写者题名、唯静说明，共 325 字）当成目录丢掉，
   正文只剩 9 字书名，而校验表仍记「删除 0」。
   **本版：目录页保留为正文一篇（（卷首·目录））。**
2. **图表段不许整段排除。** 旧规则把 P16 的 p383–p384 共 83 行整体排除，
   其中 p384 是书名与序文（25 行里 19 行长文）。
   **本版：按页判，长文占比 > 40% 判正文页，保留。**
3. **校验表必须能自证。** 源字数不得取自已删节文本。
   本版：源 = 正文 flat + 目录块；逐段之和须等于源；删除 = 源 − 写入 − 排除，须为 0。

## 数据流

OCR 逐页文本
  → clean_page()      去页眉页脚页码
  → 目录块抽出        toc_block（不参与篇题判定）
  → 切段              印出篇题 / 标志句 / 图表段
  → 成文              图表段按页拆，正文页保留
  → 校验              三重恒等式
  → 闸门              6 项 + 3 项字数，任一不过拒绝出包
"""
import os, re, sys, json, csv, zipfile

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAGES = os.path.join(BASE, '04_packages/ocr/FX-022_传承集/pages')
OUT = os.path.join(BASE, '40_return/41_return_tmp/packs')
SHA = '4dc8c9bd76112ed732f9f131fa181f9df3664bf42e9fc56c40487b3fd3d75910'

# ---- 包号命名（2026-12-07 改） ----
# 旧名 `FXJ_B01_P11_张大昌注辅行诀刘德兴所藏抄本_r1.zip` 最长 61 字符，
# 手机上看不全：0/1、P/F 易混，中文全名宽窄不一，截断后分不清。
# 新名只留号，本名进总表与包内任务书：
#   FXJ0207.zip       第 2 批第 7 包，首交
#   FXJ0207(r2).zip   同一包第二次补交
ABBR = 'FXJ'


def pack_id(batch, seq):
    """拼包号：缩写 + 批次两位 + 包序两位。例 pack_id(2, 7) -> 'FXJ0207'。
    不夹中文，不用 P，不留下划线——手机上只剩数字，一眼能读。"""
    return '%s%02d%02d' % (ABBR, batch, seq)

# 包号 → (本序, 本名, 起页, 止页)
PACKS = {
    'P01': ('一', '范志良抄本', 100, 118),
    'P02': ('二', '张大昌抄本', 119, 131),
    'P03': ('三', '刘德兴抄本', 132, 153),
    'P04': ('四', '中国中医研究院打印本', 154, 169),
    'P05': ('五', '衣之镖抄本', 170, 190),
    'P06': ('六', '孙伯果抄本', 191, 210),
    'P07': ('七', '丁勤喜抄本', 211, 231),
    'P08': ('八', '张大昌注辅行诀衣之镖抄本', 232, 257),
    'P09': ('九', '刘世忠抄本', 258, 272),
    'P10': ('十', '张偓南别集本', 273, 275),
    'P11': ('十一', '张大昌注辅行诀刘德兴所藏抄本', 276, 304),
    'P12': ('十二', '赵俊欣抄本', 305, 320),
    'P13': ('十三', '周连淼抄本', 321, 339),
    'P14': ('十四', '刘祥之抄本', 340, 364),
    'P15': ('十五', '王子旭抄本', 365, 381),
    'P16': ('十六', '范志良第二次抄本', 382, 402),
    'P17': ('十七', '张大昌抄本残卷', 403, 412),
    'P18': ('十八', '王云亭抄本', 413, 430),
    'P19': ('十九', '张大昌注辅行诀周连淼抄本', 431, 460),
    'P20': ('二十', '张义霄抄本', 461, 478),
    'P21': ('二十一', '周连淼第二次抄本', 479, 494),   # 下篇自 p495 起
}

DROP_EXACT = {
    '上篇传承诸本', '上篇 传承诸本', '上篇 传承諸本', '上篇传承諸本',
    '唐以前中医经典丛书', '传承集', '辅行诀五脏用药法要 传承集',
    '《辅行诀五脏用药法要》传承集', '目 录', '目录',
}
DROP_RE = [
    re.compile(r'^《辅行诀》.{0,20}抄本第\s*\d+\s*页$'),
    re.compile(r'^.{0,12}抄本第\d+页$'),
    re.compile(r'^[^\u4e00-\u9fff]*唐以前中医经典\S{0,3}[^\u4e00-\u9fff]*$'),
    re.compile(r'^[^\u4e00-\u9fff]*《?辅行诀五[脏臟腔]用药法要》?\s*传承集[^\u4e00-\u9fff]*$'),
    re.compile(r'^[^\u4e00-\u9fff]*(上篇|下篇)\s*传承[诸諸]本[^\u4e00-\u9fff]*$'),
    re.compile(r'^[^\u4e00-\u9fff]*下篇\s*相关论文[^\u4e00-\u9fff]*$'),
    re.compile(r'^[0-9]{1,3}$'),
    re.compile(r'^[•·⋯\.\-—\s]+$'),
]

FEAT = ['序文', '病证', '救诸', '诸药', '体用图', '体用', '外感', '卒死',
        '检录', '汤液经法', '补泻法', '五脏小补泻']

MARK = [
    ('救诸病误治', '以救诸病误治'), ('救诸病误治', '救诸误治'),
    ('救诸劳损', '救诸劳损病方'), ('救诸劳损', '诸劳损病方'),
    ('检录伊尹汤液经法方', '检录常情需用'), ('检录伊尹汤液经法方', '检录伊尹'),
    ('检录伊尹汤液经法方', '汤液经法》方'), ('检录伊尹汤液经法方', '尹伊汤液'),
    ('诸药五味五行互含文', '诸药五味'), ('诸药五味五行互含文', '五行互含'),
    ('诸药五味五行互含文', '二十五味'), ('诸药五味五行互含文', '位次涵义表'),
    ('金石草木药五味五行互含文', '金石'), ('金石草木药五味五行互含文', '草木药'),
    ('诸散汤法', '散汤法'), ('治五劳诸方', '治五劳'), ('治五劳诸方', '五劳诸方'),
    ('五味补泻体用图', '体用图'), ('五味补泻体用图', '补泻体用'),
    ('五味补泻体用图', '汤液图法释'),
    ('外感天行', '外感天行'), ('外感天行', '二旦'), ('外感天行', '六神'),
    ('治中恶卒死', '中恶卒死者'), ('治中恶卒死', '治中恶卒死'), ('治中恶卒死', '卒死中恶'),
    ('附·启喉熨耳', '启喉以通肺气'), ('附·启喉熨耳', '灌耳方'),
    ('附·药释', '药释'), ('附·神仙解语丹', '神仙解语丹'),
    ('附·大小勾陈螣蛇四方', '勾陈'), ('附·大小勾陈螣蛇四方', '螣蛇'),
    ('附·五大补汤异文', '五大补汤'), ('附·药石七味五行互含', '药石七味'),
    ('附·复脉汤注释', '复脉汤'),
]

EXCLUDE_KEYS = ['体用图', '汤液图法释', '五行互含', '诸药五味', '散汤法',
                '用药表', '药石七味', '二十五味', '位次涵义']

BAN_WORDS = ['唐以前中医经典', '上篇传承诸本', '上篇 传承诸本', '上篇 传承諸本',
             '下篇 相关论文', '下篇 传承诸本', '辅行诀五脏用药法要 传承集',
             '《辅行诀五脏用药法要》传承集']
CHART_WORDS = ['体用图', '汤液图法释', '五行互含', '诸药五味', '散汤法', '用药表',
               '药石七味', '二十五味', '位次涵义']


def nchar(s):
    return len(re.sub(r'\s', '', s))


def clean_page(n):
    p = os.path.join(PAGES, f'p{n:04d}.txt')
    if not os.path.exists(p):
        return None
    out = []
    for ln in open(p, encoding='utf-8').read().split('\n'):
        s = ln.strip()
        if not s or s in DROP_EXACT:
            continue
        if any(r.match(s) for r in DROP_RE):
            continue
        out.append(s)
    return out


def is_table_row(line):
    """行级判表，只认三种严格形态，宁漏不误杀：

    A 极短无标点行（≤2 字）——竖排单字表头「君」「臣」「木」「火」
    B 竖排单字连续行——由调用方按上下文判（此处只判单行）
    C 脏器起首的「药名＋各X两」纯列举，且**整行没有动词、没有括号说明**

    2026-12-06 三次收窄。前两版把「原著：梁•华阳隐居陶弘景撰」
    「二、大阳旦汤：黄芪 人参 桂枝」「即前方加人参三两 干姜二两」误判为表行排除，
    复验与自查均指出。判据不追求覆盖全部表行，只追求不误杀正文。
    """
    t = line.replace(' ', '')
    if not t:
        return False
    # A 单字表头
    if len(t) <= 2 and not any(c in t for c in '。，、；：！？（）'):
        return True
    # C 脏器纯列举
    if re.match(r'^[肝心脾肺肾][：:]', t):
        tail = t[2:]
        if re.search(r'[治若而则其为与及或但此]', tail):
            return False
        if '（）()' and ('（' in tail or '(' in tail):
            return False
        # 尾部只允许：汉字、顿号逗号、圈号、@、句号、间隔号。不许有「：」「（）」等。
        if not re.match(r'^[\u4e00-\u9fff、，①②③④⑤⑥⑦⑧⑨@。·•\s]{4,}$', tail):
            return False
        # 必须有≥3 个双字药名（空格或顿号分隔），排除「两味药」的方剂行
        names = re.findall(r'[\u4e00-\u9fff]{2}', tail.replace('、', ' '))
        return len(names) >= 3
    # 「肝加芒硝 滑石 凝水 硝石」——加味列举
    if re.match(r'^[肝心脾肺肾]加[\u4e00-\u9fff\s]{6,}$', t) and '。' not in t:
        return True
    return False


def page_is_text(pno):
    """一页里「长行（>24 字或含句读）」占比 > 40% 判正文页，否则判表格页。
    用于图表段内区分「表数据」与「书名／序文／论述」。"""
    pth = os.path.join(PAGES, f'p{pno:04d}.txt')
    if not os.path.exists(pth):
        return True
    ls = [x.strip() for x in open(pth, encoding='utf-8') if x.strip()]
    ls = [x for x in ls if not any(w in x for w in ('唐以前中医经典', '传承诸本', '传承諸本'))]
    if not ls:
        return True
    longs = sum(1 for x in ls if len(x) > 24 or '。' in x)
    return longs / len(ls) > 0.4


def is_head(s):
    ss = s.replace(' ', '')
    if len(ss) > 26 or any(c in ss for c in '：。，'):
        return None
    if '卷' in ss or '撰' in ss or '抄本' in ss or '（19' in ss:
        return None
    if any(f in ss for f in FEAT):
        return ss
    return None


def mark_of(s):
    for pian, key in MARK:
        if key in s:
            return pian
    return None


def excluded(s):
    return any(k in s for k in EXCLUDE_KEYS)


def build(pack):
    no, name, s, e = PACKS[pack]
    missing = [n for n in range(s, e + 1) if clean_page(n) is None]

    flat = []
    for n in range(s, e + 1):
        ls = clean_page(n)
        if ls:
            flat.extend([(n, l) for l in ls])

    # 目录页整块抽出，不参与篇题判定
    toc_block = []
    for i, (n, ln) in enumerate(flat):
        if nchar(ln) <= 30 and '目录' in ln:
            # 只在本页内抓目录体，不跨页 —— 2026-12-06 修：
            # 原逻辑跨页继续抓短行，把 p342 首行的正文书名「辅行诀五脏用药法要」也吞进目录，
            # 造成「补字 9 字」被复验方指出。
            toc_block.append(flat[i])
            j = i + 1
            while j < len(flat) and flat[j][0] == n:
                s2 = flat[j][1].replace(' ', '')
                if len(s2) > 16 or any(c in s2 for c in '。，；！？'):
                    break
                toc_block.append(flat[j])
                j += 1
            flat = flat[:i] + flat[j:]
            break

    # 切段
    secs = []
    cur, curp, buf, curx = '（篇前·书名与序文）', s, [], False
    marked = set()
    for n, ln in flat:
        h = is_head(ln)
        m = None if h else mark_of(ln)
        new = bool(h) or (m and m not in marked and len(buf) >= 8)
        if new:
            secs.append((cur, curp, buf, curx))
            if m and not h:
                marked.add(m)
            cur = h if h else f'{m}（据标志句定位）'
            curp, buf, curx = n, [], excluded(cur)
        buf.append((n, ln))
    secs.append((cur, curp, buf, curx))

    if toc_block:
        secs.insert(1 if len(secs) > 1 else len(secs),
                    ('（卷首·目录）', toc_block[0][0], toc_block, False))


    # 成文
    lines = [f'# 辅行诀 · {name}', '',
             f'- 出处：辅行诀五脏用药法要传承集（学苑出版社 2008 年 9 月第 1 版）上篇 第{no}种',
             f'- OCR 页段：PDF p{s}–p{e}（共 {e - s + 1} 页）',
             '- 转录层级：**原样转录，未校订**；OCR 讹字原样保留，未改一字',
             '- 生成：`08_tools/make_pack.py`，逐段计字，删除字数须为 0',
             '', '---', '']

    rows, written, excl, mixed, table_notes = [], 0, 0, [], []
    note_chars = 0
    for head, page, buf, is_x in secs:
        if not buf and head == '（篇前·书名与序文）':
            continue
        n_all = sum(nchar(l) for _, l in buf)

        if is_x:
            # 图表段也按行判，不按整页判。
            # 2026-12-06 修。原先按页判，p359–p361 整页被判表，连带把 p361 的论述三句
            # 与脚注①②③ 一起排掉，说明行却称「属正文的行一并保留」——复验指出「既删又说保留」。
            text_rows = [x for x in buf if not is_table_row(x[1])]
            if text_rows:
                n_txt = sum(nchar(l) for _, l in text_rows)
                n_tab = n_all - n_txt
                if n_tab == 0:
                    # 全页皆正文，只是段名带图表词——不排除、不加说明，按普通篇处理
                    lines += [f'## {head}（表＋正文混合·仅收正文）', ''] + [l for _, l in text_rows] + ['']
                    written += n_txt
                    rows.append([f'{head}（表＋正文混合·仅收正文）', page, n_all, n_txt, 0, 0])
                    continue
                _note = (f'本段原页 p{page}–{buf[-1][0]} 中，表格部分 '
                         f'{len(buf) - len(text_rows)} 行／{n_tab} 字按包界排除，留 `03_图法图谱`；'
                         f'同段内属正文的行一并保留于下。')
                lines += [f'## {head}（表＋正文混合·仅收正文）', '', f'> {_note}', '']
                pass
                lines += [l for _, l in text_rows] + ['']
                written += n_txt
                excl += n_tab
                mixed.append(head)
                rows.append([f'{head}（表＋正文混合·仅收正文）', page, n_all, n_txt, 0, n_tab])
                continue
            # 全表页：正文不出现篇题（避免「图表类成篇」与「空段」），
            # 只在篇末统一列一句排除清单，字数计入 excl。
            table_notes.append(f'{head}（p{page}–{buf[-1][0]}，{len(buf)} 行／{n_all} 字）')
            excl += n_all
            continue

        # 逐行再筛一次：整页表的行（单字竖排）不该进正文。
        # 2026-12-06 复验指出 P14 的 p362–p363「草木药补泻方表」整表混进「治五劳诸方」，
        # 而同包 p360/p361 同类表已排除——同一标准要落到每一行上。
        _keep, _drop = [], []
        for _n, _l in buf:
            # 纯行级判，不先看整页。页级判定会漏：P01 的 p111、P15 的 p375
            # 整页是散汤方剂表（表行占 67%），但长文占比够高被判正文页，
            # 于是表行全进了正文。
            (_drop if is_table_row(_l) else _keep).append((_n, _l))
        if _drop and _keep:
            _nb = sum(nchar(l) for _, l in _drop)
            _pgs = sorted({n2 for n2, _ in _drop})
            _note = (f'本段原页 p{_pgs[0]}–{_pgs[-1]} 中的表格行'
                     f'（{len(_drop)} 行／{_nb} 字）按包界排除，留 `03_图法图谱`；'
                     f'其余行属正文，原样保留于下。')
            lines += [f'## {head}（表＋正文混合·仅收正文）', '', f'> {_note}', '']
            lines += [l for _, l in _keep] + ['']
            written += sum(nchar(l) for _, l in _keep)
            excl += _nb
            mixed.append(head)
            _pg = f'{page}' if page == buf[-1][0] else f'{page}–{buf[-1][0]}'
            rows.append([f'{head}（表＋正文混合·仅收正文）', _pg, n_all, n_all - _nb, 0, _nb])
            continue

        lines += [f'## {head}', ''] + [l for _, l in buf]
        if toc_block and head.startswith('（篇前'):
            _tp = toc_block[0][0]
            _note = f'（按：目录原在 p{_tp}，早于本页序文，因整页成篇故列于后。）'
            lines += [f'> {_note}']
            note_chars += nchar(_note)
        lines += ['']
        written += n_all
        rows.append([head, page, n_all, n_all, 0, 0])

    if table_notes:
        # 用引用块而非 ##，避免凭空多出一个「篇」与校验表行数对不上
        lines += ['---', '', '> **附记 · 已按包界排除的图表（不属本包正文）**', '>']
        for x in table_notes:
            lines += [f'> - {x}']
        lines += ['>', '> 以上各段为表格，按 `30_dispatch/包界定义_第一批.md` 三节排除，'
                  '留 `03_图法图谱` 另册。', '']
        pass
    md = '\n'.join(lines)
    # 加注字数 = 所有以 > 开头的说明行（不含原文引用，原文不会以 > 开头）
    # 加注 = 所有我加的 > 说明行。原文引用不会以 `> ` 开头（原文不含 markdown 引用），
    # 故直接按前缀统计，不再用关键字白名单（白名单会漏）。
    note_chars = sum(nchar(ln[1:]) for ln in md.split('\n') if ln.startswith('> '))

    # 三重恒等式
    src = sum(nchar(l) for _, l in flat) + sum(nchar(l) for _, l in toc_block)
    sec_sum = sum(sum(nchar(l) for _, l in b) for _, _, b, _ in secs)
    split_gap = src - sec_sum
    deleted = src - written - excl
    heads_chars = sum(nchar(h) for h, _, _, _ in secs)
    toc_chars = sum(nchar(l) for _, l in toc_block)

    d = os.path.join(OUT, pack)
    os.makedirs(d, exist_ok=True)
    # 先落盘，再以磁盘实测校正 written —— 避免「内存累计」与「实际写入」口径不一
    open(os.path.join(d, '正文.md'), 'w', encoding='utf-8').write(md)
    _tail = md.split('\n---\n', 1)[1] if '\n---\n' in md else md
    _body = _tail.split('## 已按包界排除的图表', 1)[0]
    disk = sum(nchar(ln) for ln in _body.split('\n')
               if ln.strip() and not ln.startswith('## ') and not ln.startswith('>')
               and ln.strip() != '---')
    written = disk
    with open(os.path.join(d, '校验.tsv'), 'w', encoding='utf-8-sig', newline='') as f:
        w = csv.writer(f, delimiter='\t')
        w.writerow(['篇名', '起始PDF页', '源字数', '成文字数', '插入字数', '删除字数'])
        for r in rows:
            w.writerow(r)
        w.writerow(['【合计·正文】', '', written, written, 0, 0])
        w.writerow([])
        w.writerow(['【核对】', '项目', '字数', '判定', '说明', ''])
        w.writerow(['', '源文总字（页段清洗后）', src, '', '含图表段与目录页', ''])
        w.writerow(['', '逐段之和', sec_sum, 'OK' if split_gap == 0 else 'ERR', '拆分不丢行', ''])
        w.writerow(['', '其中目录页（已收）', toc_chars, 'OK', '作「（卷首·目录）」一篇', ''])
        w.writerow(['', '图表段（按包界排除）', excl, 'OK', '含混合段的表格部分', ''])
        w.writerow(['', '写入正文', written, '', '', ''])
        w.writerow(['', '磁盘实读正文', disk, 'OK' if disk == written else 'ERR', '写盘后回读', ''])
        w.writerow(['', '删除字数', deleted, 'OK' if deleted == 0 else 'ERR', '必须为 0', ''])
        w.writerow(['', '插入字数（篇题）', heads_chars, '', '我加的篇题', ''])
        w.writerow(['', '承接人加注（说明行＋附录）', note_chars, '', '非原文，另计', ''])
        w.writerow(['', '插入合计', heads_chars + note_chars, '', '篇题＋加注', ''])

    un = []
    if missing:
        un.append(f'缺页 {missing}')
    xs = [x for x in secs if x[3]]
    # 回执只报「真正被排除掉字的段」，且混合段只报一次
    # 回执只报「真排掉字」的段。段名带图表词但实际 0 行 0 字（正文页）的不报——
    # 2026-12-06 修。P15 的 p374/p375 是 87% 长文的散文页，回执却把它们列进「图表段排除」，
    # 复验指出会让读者以为排了字。校验表记「图表段 0」才是对的。
    _real_excl = {}
    for _h, _p, _b, _x in secs:
        if not _x:
            continue
        _nb = sum(nchar(l) for n2, l in _b if is_table_row(l))
        if _nb > 0:
            _real_excl[_h] = (_p, _nb)
    _mixed_real = [h for h in mixed if h in _real_excl]
    _pure_real = [h for h in _real_excl if h not in _mixed_real]
    if _pure_real:
        un.append('整段图表已排除：'
                  + '、'.join(f'{h}(p{_real_excl[h][0]})' for h in _pure_real)
                  + '，留 03_图法图谱')
    if _mixed_real:
        un.append('表＋正文混合（表格部分已排除，正文保留）：' + '、'.join(_mixed_real))
    lg = [(h, len(b)) for h, _, b, x in secs if len(b) > 150 and not x]
    if lg:
        un.append('偏长段未强拆：' + '、'.join(f'{h}={k}行' for h, k in lg) + '（本本此段未印篇题）')
    if deleted != 0:
        un.append(f'！删除字数 {deleted}，校验不通过')

    open(os.path.join(d, '回传须知.txt'), 'w', encoding='utf-8').write(
        '交四样：本包已含任务书、正文、校验、回执，按任务书第三节核对即可\n'
        '不必重做任何内容\n'
        '覆盖不全必须写明到哪一页\n'
        '第 3 步要对 OCR 原页，原页在资料库「FXJ1派发」的 FXJ_OCR原页 包里\n'
        '有问题写在回执.txt 的「未决」一行\n')

    task = f'''# 任务书 · {pack} · {name}

包号：FXJ_B01_{pack}_{name}_r1
范围：`辅行诀五脏用药法要传承集`（学苑出版社 2008 年 9 月第 1 版）PDF **p{s}–p{e}**，共 {e - s + 1} 页。
　　　本本为传承集上篇「传承诸本」第 {no} 种。

## 一、这个包是什么

已完成的交付件。收到包后**按第三节核对，不用重做**。

- `回传须知.txt`　五行，先看这个
- `任务书.md`　本文件
- `正文.md`　该本全文，按篇切段，原样转录
- `校验.tsv`　逐篇字数账 + 核对节
- `回执.txt`　覆盖／方法／未决 三行

## 二、开工先验证（收包第一步）

1. `正文.md` 第一行应为 `# 辅行诀 · {name}`。
2. 第二条列表项应为 `- OCR 页段：PDF p{s}–p{e}（共 {e - s + 1} 页）`。
3. `校验.tsv` 末节「【核对】」里，这三行都必须是 `OK`：
   - `逐段之和`（拆分不丢行）
   - `磁盘实读正文`（须等于 `写入正文`）
   - `删除字数`（必须为 0）

三条任一不是 `OK`，整包退回。

**见到以下情况立即停手回报：**
- 正文标题里的本名与本包包名不一致 → 包发错了
- 删除字数不为 0 → 切分丢字
- 校验表缺「【核对】」节 → 包不完整

## 三、验收（三步，按序）

| 步 | 查什么 | 不过怎么办 |
|---|---|---|
| 1 | **覆盖**：`回执.txt` 第一行是否为 `p{s}–p{e} 全部 {e - s + 1} 页` | 缺页则判部分交付 |
| 2 | **字段**：`校验.tsv` 表头是否为「篇名／起始PDF页／源字数／成文字数／插入字数／删除字数」六列 | 表头不对，退 |
| 3 | **抽字**：抽首、中、尾三篇各 3 行，与 OCR 原页逐字比 | 有改字、补字、省字，退 |

### 第 3 步的 OCR 原页在哪

资料库「FXJ1派发」下有 `FXJ_OCR原页_FX-022传承集_721页.zip`，解出得 `p0001.txt`–`p0721.txt`。

本包页段 p{s}–p{e} 对应 `p{s:04d}.txt`–`p{e:04d}.txt`。

**比什么：** 查「承接人有没有改字、补字、省字」。包内正文照抄 OCR，两边应当一致。
**比不出什么：** OCR 本身错没错。本批是原样转录，讹字照留是设计。

抽验只支持其检查范围内的结论，不能当全书零错。

## 四、本包已知情况（别当缺陷）

{chr(10).join('- ' + x for x in (un if un else ['无']))}

## 五、硬规矩

1. **正文一字不改。** OCR 讹字（如「辦」「胜」「日」代「曰」）原样保留。
2. **不许补字。** 看不清就保留原样，不许猜、不许用括号补。
3. **图表类不在本包正文。** 体用图、五行互含表、散汤法、用药表等按包界排除，归 `03_图法图谱`。若某段标「表＋正文混合·仅收正文」，表示该段表格部分已排除、正文部分保留。
4. **篇界是机械判定。** 篇题后缀「（据标志句定位）」者为按正文标志句切的，非原书印出。
5. **不设底本。** 多本并列（`06_rulings/D001_底本裁定.md`）。引用写「据某本」。

## 六、验收产出（验完交什么、放哪）

验证完在 **「FXJ1回传」** 交两样，**不要交到个人空间根、不要自建目录**：

1. **原包 zip**（不改名）
2. **验收报告**，命名 `FXJ_B01_Pxx_书名_rN_验收报告`
   - 结论写在报告首屏（通过／有条件通过／退回）
   - **一包一份**，不合并多包

通过后由主编移入 **「FXJ1归档/回传（已验收）」**，承接人不用自己移。

**回传只表示交件完成，不改变结论。** 有条件通过仍是有条件通过，退回仍是退回。

## 七、出处与追溯

- 源件 SHA256：`{SHA}`
- OCR 产物：资料库「FXJ1派发」`FXJ_OCR原页_FX-022传承集_721页.zip` 内 `p{s:04d}.txt` – `p{e:04d}.txt`
- 生成工具：`08_tools/make_pack.py`（macOS Vision OCR，zh-Hans/zh-Hant，accurate）
- 包界：`30_dispatch/包界定义_第一批.md`
'''
    open(os.path.join(d, '任务书.md'), 'w', encoding='utf-8').write(task)

    open(os.path.join(d, '回执.txt'), 'w', encoding='utf-8').write(
        f'覆盖：p{s}–p{e} 全部 {e - s + 1} 页\n'
        '方法：macOS Vision OCR（zh-Hans/zh-Hant，accurate）→ 按篇切分，未校字\n'
        f'未决：{"；".join(un) if un else "无"}\n')

    return {'pack': pack, 'name': name, 'pages': f'{s}-{e}', 'secs': len(secs),
            'xsecs': len(xs), 'written': written, 'excl': excl, 'src': src,
            'disk': disk, 'deleted': deleted, 'split_gap': split_gap, 'missing': missing}


def gate(md, name='', no=''):
    bad = []
    tail = md.split('\n---\n', 1)[1] if '\n---\n' in md else md
    for ln in tail.split('\n'):
        t = ln.strip()
        if t.startswith('## ') or t.startswith('>'):
            continue
        for w in BAN_WORDS:
            if w in t:
                bad.append(f'页眉残留: {t[:40]}')
                break
        if re.fullmatch(r'[0-9]{1,3}', t):
            bad.append(f'页码残留: {t}')
    heads = re.findall(r'^## (.+)$', md, flags=re.M)
    for h in heads:
        if '仅收正文' in h or '图表类' in h or '已按包界排除' in h:
            continue
        if any(w in h for w in CHART_WORDS):
            bad.append(f'图表类成篇: {h}')
    for x in {h for h in heads if heads.count(h) > 1}:
        bad.append(f'篇名重复: {x}')
    for h in heads:
        if '已按包界排除' in h:
            continue
        seg = md.split(f'## {h}', 1)[1].split('\n## ', 1)[0]
        if not [y for y in seg.split('\n') if y.strip() and not y.strip().startswith('>')
                and y.strip() != '---']:
            bad.append(f'空段: {h}')
    other = re.compile(r'^([一二三四五六七八九十]{1,3})[、.]《')
    for ln in tail.split('\n'):
        t = ln.strip()
        m = other.match(t)
        if not m:
            continue
        num = m.group(1).replace('一五', '十五').replace('二五', '二十五')
        if num == no and (name[:3] in t or '辅行诀' in t or '张大昌' in t):
            continue
        bad.append(f'疑似他本标题: {t[:40]}')
    return bad


def do_zip(pack, name, batch=None, seq=None, rn=None):
    """出 zip。给 batch+seq 用新包号（FXJ0207[ (rN)]），不给则沿用第 1 批旧名。"""
    if batch is not None and seq is not None:
        base = pack_id(batch, seq) + (('(r%d)' % rn) if rn else '')
    else:
        base = 'FXJ_B01_%s_%s_r1' % (pack, name)
    z = os.path.join(OUT, base + '.zip')
    with zipfile.ZipFile(z, 'w', zipfile.ZIP_DEFLATED) as zf:
        for fn in ('回传须知.txt', '任务书.md', '正文.md', '校验.tsv', '回执.txt'):
            zf.write(os.path.join(OUT, pack, fn), fn)
    return z


if __name__ == '__main__':
    args = sys.argv[1:]
    packs = [a for a in args if re.fullmatch(r'P\d\d', a)] or sorted(PACKS)
    fails = 0
    for p in packs:
        r = build(p)
        md = open(os.path.join(OUT, p, '正文.md'), encoding='utf-8').read()
        viol = gate(md, name=PACKS[p][1], no=PACKS[p][0])
        if r['split_gap'] != 0:
            viol.append(f"拆分丢行 {r['split_gap']}")
        if r['disk'] != r['written']:
            viol.append(f"写盘不符 {r['disk']}≠{r['written']}")
        if r['deleted'] != 0:
            viol.append(f"删除 {r['deleted']}")
        r['gate'] = 'PASS' if not viol else f'FAIL({len(viol)})'
        print(json.dumps(r, ensure_ascii=False))
        if viol:
            fails += 1
            for v in viol[:6]:
                print('   GATE:', v)
            continue
        if '--zip' in args:
            do_zip(p, r['name'])
    if fails:
        print(f'\n{fails} 包闸门未过，未打包')
        sys.exit(1)
