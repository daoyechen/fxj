#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""按任务书做单包：切一本，出 正文.md + 校验.tsv + 回执.txt，可选打 zip。

用法：
  python3 08_tools/make_pack.py P01 [--zip]

包号 → 本，在 PACKS 里定义。一包一本，与 30_dispatch/包界定义_第一批.md 一致。

与旧 split_ben.py 的区别（旧脚本已弃用为「草稿」，不再作为交付路径）：
1. 图表类内容按任务书三节排除，不进正文（旧脚本会切成「诸药五味五行互含文」等节）
2. 输出三件套，不再只出一个 md
3. 逐页计字数，出校验表，删除字数必须为 0
"""
import os, re, sys, json, csv, zipfile, shutil

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAGES = os.path.join(BASE, '04_packages/ocr/FX-022_传承集/pages')
OUT = os.path.join(BASE, '40_return/41_return_tmp/packs')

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
    'P21': ('二十一', '周连淼第二次抄本', 479, 494),   # 下篇自 p495 起，本包止于 p494（2026-12-05 验收发现越界）
}

DROP_EXACT = {'上篇传承诸本', '上篇 传承诸本', '上篇 传承諸本', '上篇传承諸本',
              '唐以前中医经典丛书', '唐以前中医经典丛书⋯', '唐以前中医经典丛书…',
              '传承集', '辅行诀五脏用药法要 传承集', '《辅行诀五脏用药法要》传承集',
              '目 录', '目录'}
DROP_RE = [re.compile(r'^《辅行诀》.{0,20}抄本第\s*\d+\s*页$'),
           re.compile(r'^[^\u4e00-\u9fff]*唐以前中医经典\S{0,3}[^\u4e00-\u9fff]*$'),
           re.compile(r'^[^\u4e00-\u9fff]*《?辅行诀五[脏臟腔]用药法要》?\s*传承集[^\u4e00-\u9fff]*$'),
           re.compile(r'^[•·….⋯\-—\s]*(上篇|下篇)\s*传承[诸諸]本[•·….⋯\-—\s]*$'),
           re.compile(r'^[•·….⋯\-—\s]*《?辅行诀五[脏臟腔]用药法要》?\s*传承集[•·….⋯\-—\s]*$'),
           re.compile(r'^[•·….⋯\-—\s]*辅行诀五脏用药法要\s*传承集[•·….⋯\-—\s]*$'),
           re.compile(r'^.{0,12}抄本第\d+页$'),
           re.compile(r'^\d{1,3}$'),
           re.compile(r'^[•·⋯\.\-—\s]+$'),
           re.compile(r'^-{3,}$')]

# 印出的篇题（本本实际用到的）
FEAT = ['病证', '救诸', '诸药', '体用图', '体用', '外感', '卒死',
        '检录', '汤液经法', '补泻法', '五脏小补泻']

# 标志句 → 篇名
MARK = [('救诸病误治', '以救诸病误治'), ('救诸病误治', '救诸误治'),
        ('救诸劳损', '救诸劳损病方'), ('救诸劳损', '诸劳损病方'),
        ('检录伊尹汤液经法方', '检录常情需用'), ('检录伊尹汤液经法方', '检录伊尹'),
        ('外感天行', '外感天行'),
        ('治中恶卒死', '中恶卒死者'), ('治中恶卒死', '治中恶卒死'),
        ('附·启喉熨耳', '启喉以通肺气'), ('附·启喉熨耳', '灌耳方')]

# 任务书三节：图表类不进正文
EXCLUDE_KEYS = ['体用图', '汤液图法释', '五行互含', '诸药五味', '散汤法',
                '用药表', '药石七味', '二十五味', '位次涵义']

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

def drop_lead(lines):
    lead = 0; short = 0
    for i, ln in enumerate(lines[:25]):
        ss = ln.replace(' ', '')
        if len(ss) <= 12 and not any(c in ss for c in '。，：；'):
            short += 1
            if short >= 6:
                lead = i + 1
        else:
            short = 0
            if lead:
                break
    return lines[lead:] if lead else lines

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


def build(pack):
    no, name, s, e = PACKS[pack]
    pages = {}
    missing = []
    for n in range(s, e + 1):
        ls = clean_page(n)
        if ls is None:
            missing.append(n); continue
        pages[n] = ls

    flat = []
    for n in range(s, e + 1):
        if n in pages:
            flat.extend([(n, l) for l in pages[n]])
    # ---- 卷首目录页：不丢弃，作为正文一篇保留 ----
    # 2026-12-06 定。上一版曾「识别目录并丢弃」，引发两个连锁错误：
    #   1) P14 p340 整页（得书来历、抄写者题名、唯静说明）被误判为目录丢掉，正文只剩 9 字
    #   2) 校验表仍记「删除 0」，与事实差 544 字
    # 结论：目录页也是这本书的内容，弃掉就是丢字；且「丢弃」这个动作本身
    # 让校验表无法自证。改为保留，篇题标「（卷首·目录）」。
    lead = 0
    lead_chars = 0

    # ---- 目录页处理：整块抽出，不参与篇题判定，切完段后作为「（卷首·目录）」一篇插回 ----
    # 目录里的方名与正文章节名完全相同，若留在 flat 里会被切成十几个同名篇。
    toc_block = []
    for i, (n, ln) in enumerate(flat):
        ss = ln.replace(' ', '')
        if '目录' in ss and len(ss) <= 30:
            toc_block.append(flat[i])
            j = i + 1
            while j < len(flat):
                s2 = flat[j][1].replace(' ', '')
                if len(s2) > 16 or any(c in s2 for c in '。，；！？'):
                    break
                toc_block.append(flat[j]); j += 1
            flat = flat[:i] + flat[j:]
            break


    # 切段
    secs = []           # (head, page, [(page,line)], 是否图表)
    cur, curp, buf, curx = '（篇前·书名与序文）', s, [], False
    marked = set()
    for n, ln in flat:
        h = is_head(ln)
        m = None if h else mark_of(ln)
        start_new = False
        if h:
            start_new = True
        elif m and m not in marked and len(buf) >= 8:
            marked.add(m)
            start_new = True
        if start_new:
            secs.append((cur, curp, buf, curx))
            cur = h if h else f'{m}（据标志句定位）'
            curp = n; buf = []; curx = excluded(cur)
            if h and excluded(h):
                curx = True
        buf.append((n, ln))
    secs.append((cur, curp, buf, curx))

    # 目录一篇：插在「篇前」之后
    if toc_block:
        tsec = ('（卷首·目录）', toc_block[0][0], toc_block, False)
        secs.insert(1 if len(secs) > 1 else len(secs), tsec)

    # 成文
    head_block = [f'# 辅行诀 · {name}',
                  '',
                  f'- 出处：辅行诀五脏用药法要传承集（学苑出版社 2008 年 9 月第 1 版）上篇 第{no}种',
                  f'- OCR 页段：PDF p{s}–p{e}（共 {e - s + 1} 页）',
                  '- 转录层级：**原样转录，未校订**；OCR 讹字原样保留，未改一字',
                  '- 生成：`08_tools/make_pack.py`，逐页计字，删除字数须为 0',
                  '', '---', '']
    lines = list(head_block)
    rows = []
    written_chars = 0
    excluded_chars = 0
    for head, page, buf, is_x in secs:
        if not buf and head == '（篇前·书名与序文）':
            continue

        title_out = head
        if is_x and any(page_is_text(x[0]) for x in buf):
            title_out = head + '（表＋正文混合·仅收正文）'
        lines.append(f'## {title_out}')
        lines.append('')
        n_chars = sum(len(re.sub(r'\s', '', l)) for _, l in buf)
        if is_x:
            # 按页拆：表格页排除，正文页保留
            text_rows = [x for x in buf if page_is_text(x[0])]
            table_rows = [x for x in buf if not page_is_text(x[0])]
            if text_rows:
                tb = sum(len(re.sub(r'\s', '', l)) for _, l in text_rows)
                lines.append(f'> 原页 p{page}–p{buf[-1][0] if buf else page} 中的表格部分，'
                             f'按本批包界排除 {len(table_rows)} 行／{tb and ""}留待 `03_图法图谱`。'
                             f'同段内的正文（书名、序文、论述）已按原样保留于下。')
                lines.append('')
                for _, l in text_rows:
                    lines.append(l)
                lines.append('')
                written_chars += tb
                excluded_chars += (n_chars - tb)
                # 篇题改标，说明本段是「表 + 正文」混合，已只收正文
                lines[-1] = lines[-1]  # 保持说明行
                rows.append([head + '（表＋正文混合，仅收正文）', page, n_chars, tb, 0, n_chars - tb])
            else:
                lines.append('> **本篇属图表类，按本批包界（`30_dispatch/包界定义_第一批.md` 三节）不纳入正文。**')
                lines.append(f'> 原页 p{page}–p{buf[-1][0] if buf else page}，共 {len(buf)} 行，留待 `03_图法图谱` 另册处理。')
                lines.append('')
                excluded_chars += n_chars
                continue
        for _, l in buf:
            lines.append(l)
        lines.append('')
        written_chars += n_chars
        rows.append([head, page, n_chars, n_chars, 0, 0])

    md = '\n'.join(lines)

    heads_chars = sum(len(re.sub(r'\s', '', h)) for h, _, _, _ in secs)

    # ---- 校验：三重恒等式 ----
    # 1) 拆分不丢行：flat 总字 = 各段 buf 总字（+ 卷首丢弃的目录块，已单列）
    # 源 = 正文 flat ＋ 抽出的目录块（目录已作为一篇收进正文）
    src_all = (sum(len(re.sub(r'\s', '', l)) for _, l in flat)
               + sum(len(re.sub(r'\s', '', l)) for _, l in toc_block))
    sec_sum = sum(sum(len(re.sub(r'\s', '', l)) for _, l in b) for _, _, b, _ in secs)
    drop_chars = src_all - sec_sum                       # 应为 0：一字不丢
    # 2) 写盘不丢字：成文正文（-- 之后、非篇题、非提示行）= written_chars
    tail = md.split('\n---\n', 1)[1] if '\n---\n' in md else md
    disk = sum(len(re.sub(r'\s', '', ln)) for ln in tail.split('\n')
               if ln.strip() and not ln.startswith('## ') and not ln.startswith('>'))
    # 3) 删除 = 源 - 写入 - 图表排除
    # 源 = 写入 + 图表排除 + 删除。三者互斥且覆盖全部源字，故删除 = 源 − 写入 − 排除
    deleted = src_all - written_chars - excluded_chars

    heads_chars = sum(len(re.sub(r'\s', '', h)) for h, _, _, _ in secs)

    # ---- 校验：三重恒等式 ----
    # 1) 拆分不丢行：flat 总字 = 各段 buf 总字（+ 卷首丢弃的目录块，已单列）
    # 源 = 正文 flat ＋ 抽出的目录块（目录已作为一篇收进正文）
    src_all = (sum(len(re.sub(r'\s', '', l)) for _, l in flat)
               + sum(len(re.sub(r'\s', '', l)) for _, l in toc_block))
    sec_sum = sum(sum(len(re.sub(r'\s', '', l)) for _, l in b) for _, _, b, _ in secs)
    drop_chars = src_all - sec_sum                       # 应为 0：一字不丢
    # 2) 写盘不丢字：成文正文（-- 之后、非篇题、非提示行）= written_chars
    tail = md.split('\n---\n', 1)[1] if '\n---\n' in md else md
    disk = sum(len(re.sub(r'\s', '', ln)) for ln in tail.split('\n')
               if ln.strip() and not ln.startswith('## ') and not ln.startswith('>'))
    # 3) 删除 = 源 - 写入 - 图表排除
    # 逐段累加已写与已排，避免混合段重复计算
    _w = sum(sum(len(re.sub(r'\s', '', l)) for _, l in b)
             for h2, _, b, x2 in secs
             if not x2 or any(page_is_text(y[0]) for y in b))
    deleted = src_all - _w - excluded_chars
    if deleted < 0:
        # 混合段：写入含正文页、排除含表页，两边都已按实际行计
        deleted = src_all - (_w + excluded_chars)

    tsv = os.path.join(OUT, pack, '校验.tsv')
    os.makedirs(os.path.dirname(tsv), exist_ok=True)
    with open(tsv, 'w', encoding='utf-8-sig', newline='') as f:
        w = csv.writer(f, delimiter='\t')
        w.writerow(['篇名', '起始PDF页', '源字数', '成文字数', '插入字数', '删除字数'])
        for r in rows:
            w.writerow(r)
        w.writerow(['【合计·正文】', '', written_chars, written_chars, 0, 0])
        w.writerow([])
        w.writerow(['【核对】', '项目', '字数', '判定', '说明', ''])
        w.writerow(['', '源文总字（页段清洗后）', src_all, '', '含图表段与卷首目录块', ''])
        w.writerow(['', '未收字数（应为 0）', drop_chars, 'OK' if drop_chars == 0 else 'ERR', '源 − 各段之和', ''])
        w.writerow(['', '其中目录页', len(toc_block) and sum(len(re.sub(r'\s','',l)) for _,l in toc_block) or 0, '已收', '作「（卷首·目录）」一篇', ''])
        w.writerow(['', '图表段（按包界排除）', excluded_chars, 'OK', '不进正文，留 03_图法图谱', ''])
        w.writerow(['', '写入正文', written_chars, '', '', ''])
        w.writerow(['', '磁盘实读正文', disk, 'OK' if disk == written_chars else 'ERR', '写盘后回读核对', ''])
        w.writerow(['', '删除字数', deleted, 'OK' if deleted == 0 else 'ERR', '必须为 0', ''])
        w.writerow(['', '插入字数（篇题）', heads_chars, '', '我加的篇题，允许不为 0', ''])

    open(os.path.join(OUT, pack, '正文.md'), 'w', encoding='utf-8').write(md)

    un = []
    if missing: un.append(f'缺页 {missing}')
    _x = [x for x in secs if x[3]]
    if _x:
        un.append('图表段 ' + '、'.join(f'{x[0]}(p{x[1]})' for x in _x) + ' 未纳入正文，留 03_图法图谱')
    _lg = [(h, len(b)) for h, _, b, x in secs if len(b) > 150 and not x]
    if _lg:
        un.append('偏长段（未强拆）：' + '、'.join(f'{h}={n}行' for h, n in _lg) + '，本本此段未印篇题')
    if drop_chars:
        un.append(f'有 {drop_chars} 字未入正文，需查')

    # ---- 回传须知（规程 3.5：包根第一层，五行以内，只把承接人推到正确位置） ----
    notice = f'''交四样：任务书.md 已在此包内，正文.md／校验.tsv／回执.txt 随包
不必重做，按任务书第三节核对
覆盖不全必须写明到哪一页
第 3 步要对 OCR 原页，原页在资料库「FXJ1派发」的 FXJ_OCR原页 包里
回执有问题写在回执.txt 的「未决」一行
'''
    open(os.path.join(OUT, pack, '回传须知.txt'), 'w', encoding='utf-8').write(notice)

    # ---- 包内任务书（自足，接手人不需再问） ----
    task_md = f'''# 任务书 · {pack} · {name}

包号：FXJ_B01_{pack}_{name}_r1
范围：`辅行诀五脏用药法要传承集`（学苑出版社 2008 年 9 月第 1 版）PDF **p{s}–p{e}**，共 {e-s+1} 页。
　　　本本为传承集上篇「传承诸本」第 {no} 种。

## 一、这个包是什么

已完成的交付件。收到包后**按第三节核对，不用重做**。

- `正文.md`　该本全文，按篇切段，原样转录
- `校验.tsv`　逐篇字数账 + 三项核对
- `回执.txt`　覆盖／方法／未决 三行
- `任务书.md`　本文件

## 二、开工先验证（收包第一步）

1. 打开 `正文.md`，第一行应为 `# 辅行诀 · {name}`。
2. 第二条列表项应为 `- OCR 页段：PDF p{s}–p{e}（共 {e-s+1} 页）`。
3. 打开 `校验.tsv`，最后一节「【核对】」里：
   - `删除字数` 必须为 **0**
   - `磁盘实读正文` 与 `写入正文` 必须**相等**
   任一不符，整包退回，不要使用。

**见到以下情况立即停手回报：**
- `正文.md` 标题里的本名与本任务书包名不一致 → 包发错了
- 校验表「删除字数」不为 0 → 切分丢字，不可用
- 校验表缺失或缺「【核对】」节 → 包不完整

## 三、验收（三步，按序）

| 步 | 查什么 | 不过怎么办 |
|---|---|---|
| 1 | **覆盖**：`回执.txt` 第一行是否为 `p{s}–p{e} 全部 {e-s+1} 页` | 缺页则判部分交付，补派缺段 |
| 2 | **字段**：`校验.tsv` 表头是否为「篇名／起始PDF页／源字数／成文字数／插入字数／删除字数」六列 | 表头不对，退重交 |
| 3 | **抽字**：抽首、中、尾三篇，各取 3 行，与 OCR 原页对照 | 有改字、补字、省字，退 |

### 第 3 步的 OCR 原页在哪

资料库 `辅行诀/派发/` 下有 `FXJ_OCR原页_FX-022传承集_721页.zip`，解出得 `p0001.txt`–`p0721.txt`。

本包页段 p{s}–p{e} 对应 `p{s:04d}.txt`–`p{e:04d}.txt`。取包内 `正文.md` 首篇、中篇、末篇各 3 行，与对应文件逐字比。

**比什么：** 查的是「承接人有没有改字、补字、省字」。因为包内正文照抄 OCR，两边应当一致。
**比不出什么：** OCR 本身错没错。本批是原样转录，讹字照留是设计，不算缺陷。

抽验只支持其检查范围内的结论，不能当全书零错。

## 四、本包已知情况（别当缺陷）

{chr(10).join('- ' + x for x in (un if un else ['无']))}

## 五、硬规矩

1. **正文一字不改。** OCR 讹字（如「辦」「胜」「日」代「曰」）原样保留。本批是原样转录层，校订属另一层。
2. **不许补字。** 看不清就保留 OCR 原样，不许猜、不许用括号补。
3. **图表类不在本包。** 体用图、五行互含表、散汤法、用药表等按 `30_dispatch/包界定义_第一批.md` 三节排除，归 `03_图法图谱` 另册。
4. **篇界是机械判定。** 篇题后缀「（据标志句定位）」者为按正文标志句切的，非原书印出，引用时须注明。
5. **不设底本。** 全项目多本并列（`06_rulings/D001_底本裁定.md`）。引用写「据某本」，不写「辅行诀原文」。

## 六、出处与追溯

- 源件：`10_material/19_nas/02_校勘辑校/陶弘景_辅行诀五藏用药法要传承集_学苑2008_张大昌钱超尘编.pdf`（SHA256 4dc8c9bd76112ed732f9f131fa181f9df3664bf42e9fc56c40487b3fd3d75910）
- OCR 产物：资料库 `辅行诀/派发/FXJ_OCR原页_FX-022传承集_721页.zip` 内 `p{s:04d}.txt` – `p{e:04d}.txt`
- 生成工具：`08_tools/make_pack.py`（macOS Vision OCR，zh-Hans/zh-Hant，accurate）
- 包界：`30_dispatch/包界定义_第一批.md`
'''
    open(os.path.join(OUT, pack, '任务书.md'), 'w', encoding='utf-8').write(task_md)

    hui = ['覆盖：p%u–p%u 全部 %u 页' % (s, e, e - s + 1),
           '方法：macOS Vision OCR（zh-Hans/zh-Hant，accurate）→ 按篇切分，未校字',
           '未决：']
    hui.append('；'.join(un) if un else '无')
    open(os.path.join(OUT, pack, '回执.txt'), 'w', encoding='utf-8').write('\n'.join(hui) + '\n')

    return {'pack': pack, 'name': name, 'pages': f'{s}-{e}',
            'secs': len([x for x in secs if x[2] or x[0] != '（篇前·书名与序文）']),
            'xsecs': len([x for x in secs if x[3]]), 'written': written_chars, 'excluded': excluded_chars,
            'drop': drop_chars, 'disk': disk, 'deleted': deleted, 'missing': missing}

# ---- 生成后硬闸门：任一条不过，拒绝出包 ----
BAN_WORDS = ['唐以前中医经典', '上篇传承诸本', '上篇 传承诸本', '上篇 传承諸本',
             '下篇 相关论文', '下篇 传承诸本', '辅行诀五脏用药法要 传承集',
             '《辅行诀五脏用药法要》传承集']
# 图表类词：出现在篇题里说明包界破了，图表不该成篇
CHART_WORDS = ['体用图', '汤液图法释', '五行互含', '诸药五味', '散汤法', '用药表',
               '药石七味', '二十五味', '位次涵义']

def gate(pack, md, s, e, name='', no=''):
    """生成后硬闸门。返回违规清单，非空即不许发包。"""
    bad = []
    tail = md.split('\n---\n', 1)[1] if '\n---\n' in md else md
    # 1 页眉页脚残留
    for ln in tail.split('\n'):
        t = ln.strip()
        if t.startswith('## ') or t.startswith('>'): continue
        for w in BAN_WORDS:
            if w in t:
                bad.append(f'页眉残留: {t[:40]}'); break
    # 2 页码行残留（纯 ASCII 数字，1–3 位）。①②③ 是校注圈号，属正文，不算。
    for ln in tail.split('\n'):
        t = ln.strip()
        if re.fullmatch(r'[0-9]{1,3}', t):
            bad.append(f'页码残留: {t}')
    # 3 图表类被切成篇
    for h in re.findall(r'^## (.+)$', md, flags=re.M):
        if any(w in h for w in CHART_WORDS) and '图表类' not in h and '仅收正文' not in h:
            seg = md.split(f'## {h}', 1)[1].split('\n## ', 1)[0]
            if '本篇属图表类' not in seg:
                bad.append(f'图表类成篇: {h}')
    # 4 篇名重复
    heads = re.findall(r'^## (.+)$', md, flags=re.M)
    dup = {x for x in heads if heads.count(x) > 1}
    for d in dup: bad.append(f'篇名重复: {d}')
    # 5 空段（既无正文又非图表说明）
    for h in heads:
        seg = md.split(f'## {h}', 1)[1].split('\n## ', 1)[0]
        body = [x for x in seg.split('\n') if x.strip() and not x.strip().startswith('>')]
        if not body and '本篇属图表类' not in seg:
            bad.append(f'空段: {h}')
    # 6 页段越界：正文里出现「别的本子」的标题。
    #    本包自己的标题行（如「一.《辅行诀》范志良抄本」）是正文，不算越界。
    #    只报与本包本名不符的。
    other = re.compile(r'^([一二三四五六七八九十]{1,3})[、.]《(.{0,20})')
    CN = '一二三四五六七八九十'
    NO_CN = no
    for ln in tail.split('\n'):
        t = ln.strip()
        m2 = other.match(t)
        if not m2:
            continue
        num = m2.group(1)
        # OCR 常把「十五」认成「一五」，统一成标准写法再比
        num = num.replace('一五', '十五').replace('二五', '二十五')
        # 本包自己的序号与标题行放行（OCR 可能把本名个别字认错，如「研」→「妍」）
        if num == NO_CN and (name[:3] in t or '辅行诀' in t or '张大昌' in t):
            continue
        bad.append(f'疑似他本标题: {t[:40]}')
    return bad


def do_zip(pack, name):
    d = os.path.join(OUT, pack)
    z = os.path.join(OUT, f'FXJ_B01_{pack}_{name}_r1.zip')
    with zipfile.ZipFile(z, 'w', zipfile.ZIP_DEFLATED) as zf:
        for fn in ('回传须知.txt', '任务书.md', '正文.md', '校验.tsv', '回执.txt'):
            zf.write(os.path.join(d, fn), fn)
    return z

if __name__ == '__main__':
    args = sys.argv[1:]
    packs = [a for a in args if a.startswith('P')] or sorted(PACKS)
    for p in packs:
        r = build(p)
        md = open(os.path.join(OUT, p, '正文.md'), encoding='utf-8').read()
        viol = gate(p, md, *PACKS[p][2:], name=PACKS[p][1], no=PACKS[p][0])
        r['gate'] = 'PASS' if not viol else f'FAIL {len(viol)}'
        print(json.dumps(r, ensure_ascii=False))
        if viol:
            for v in viol[:5]: print('   GATE:', v)
            print('   >>> 闸门未过，拒绝打包')
            continue
        if '--zip' in args:
            print('  zip:', do_zip(p, r['name']))
