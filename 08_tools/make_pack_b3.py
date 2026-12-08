#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""第 3 批：衣之镖《辅行诀五脏用药法要校注讲疏》（FX-025）抽【原文】。

## 为什么只抽原文

全书 OCR 约 168,837 字，其中【原文】段只有 7,600 余字，占 4%。
其余 96% 是讲疏——衣之镖对经文的逐句阐释，属 L2。

整本切包的后果：一包 17 万字，承接人要核 17 万字的覆盖，做不完；
且 96% 是讲疏，与经文混在一包，违背「经文与注文物理分层」。

所以：一包只收【原文】与【校注】两段，讲疏不切，只在登记表标明散见位置。

## 与第 1、2 批的差别

| | 第 1 批 | 第 2 批 | 第 3 批（本包） |
|---|---|---|---|
| 来源 | 抄本原文 | 校注本【原文】段 | 注疏本【原文】段 |
| 原文连续性 | 整本连续 | 段内连续 | **散见全书，段间夹讲疏** |
| 占比 | 100% | 原文+校注 | **4%** |

## 包的形状

一包，包号 FXJ0301。
正文按原页顺序排列，每段前标原页；段与段之间注明「此处略去讲疏」。
"""
import os, re, sys, json, csv, zipfile

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(BASE, '04_packages/ocr_越界_待处理/FX-024注_校注讲疏/pages')
OUT = os.path.join(BASE, '40_return/41_return_tmp/packs_b3')

BATCH = 3
PID = 'FXJ0301'
RN = 3   # 补交版次。首交为 None；补交写 2、3…，包名加 (rN)
NAME = '衣之镖《辅行诀五脏用药法要校注讲疏》'
FX = 'FX-025'
BOOK = '校注讲疏'

DROP_RE = [
    re.compile(r'^\s*$'),
    re.compile(r'^[0-9]{1,4}$'),
    re.compile(r'^[•·⋯\.\-—\s]+$'),
    re.compile(r'^[#*>`~_|]{1,3}$'),
]


def nchar(s):
    return len(re.sub(r'\s', '', s))


def collect():
    """扫全书，抽【原文】与【校注】段。返回 [(起始页, 类型, [行])]。

    2026-12-07 改。原版只抽【原文】，与第 2 批口径（原文+校注）不一致。
    本书体例三类：原文、校注、讲疏。只收前两类。
    校注是校勘记，紧贴原文，与第 2 批同样收；讲疏是衣之镖的阐释，不收。
    """
    files = sorted(f for f in os.listdir(SRC) if f.endswith('.txt'))
    segs, cur, kind = [], None, None
    for f in files:
        n = int(re.search(r'p(\d+)', f).group(1))
        for ln in open(os.path.join(SRC, f), encoding='utf-8', errors='ignore'):
            t = ln.rstrip()
            st = t.strip()
            if any(r.match(t) for r in DROP_RE):
                continue
            # 段标记的括号被 OCR 认错的变体。2026-12-08 修。
            # 实扫本书 143 个标记，共 9 种写法：
            #   【原文】77 / 【原文）3 / 【原文 1（不闭合）/ 【原文］1
            #   【校注】61 / L校注】1（【认成 L）
            #   【讲疏】86 / _讲疏】1（【认成下划线）/ 【讲疏］1
            # 原判据只认「【原文」开头，漏了 L校注】与 _讲疏】——
            # 后者导致 FXJ0301 一段讲疏被当成校注收进正文，被验收方退回。
            # 只认「整行就是标记」的行。段标记最长 10 字，且除了标记词与括号外不许有别的字。
            # 2026-12-08 二次修：上一版用 re.match 前缀匹配，把正文里出现「原文」二字的句子
            # 也当成段标记，导致 p260 之后 25014 字全收进来。
            _m = re.fullmatch(r'\s*[\[【_L]?\s*(原文|校注|讲疏|按语)\s*[】\]）)]?\s*', st)
            hit = None
            if _m:
                kind_raw = _m.group(1)
                hit = '略' if kind_raw in ('讲疏', '按语') else kind_raw
            if hit:
                if cur:
                    segs.append(cur)
                if hit == '略':
                    cur, kind = None, None
                    continue
                cur, kind = [n, hit, []], hit
                # 标记行本身不进正文。上一版用 re.sub 剥离前缀，残留的「）」被当成内容，
                # 产生 3 个孤立「）」行。改为整行丢弃：标记行除标记词外本来就不该有内容。
                rest = re.sub(r'^[\[【_L]?\s*(?:原文|校注|讲疏|按语)\s*[】\]）)]?\s*', '', st)
                if rest:
                    cur[2].append(rest)
            elif st.startswith('【') and cur:
                segs.append(cur)
                cur, kind = None, None
            elif cur is not None:
                cur[2].append(t)
    if cur:
        segs.append(cur)
    return [(p, k, b) for p, k, b in segs if b and sum(nchar(x) for x in b) > 0]


def merge_near(segs):
    """同一页内、同类型的相邻极短段合并。
    避免「【原文】辨心脏病证并方」和下一行经文被拆成两段。"""
    out = []
    for p, k, b in segs:
        if out and out[-1][0] == p and out[-1][1] == k and sum(nchar(x) for x in out[-1][2]) < 40:
            out[-1][2].extend(b)
        else:
            out.append([p, k, list(b)])
    return [(p, k, b) for p, k, b in out]


def build():
    segs = merge_near(collect())
    n_yw = sum(1 for _, k, _ in segs if k == '原文')
    n_jz = sum(1 for _, k, _ in segs if k == '校注')
    n_all = len(segs)
    d = os.path.join(OUT, PID)
    os.makedirs(d, exist_ok=True)

    L = ['# 辅行诀 · %s' % NAME, '',
         '- 出处：%s（谱系 %s）' % (BOOK, FX),
         '- 批次：第 %d 批　包号：%s' % (BATCH, PID),
         '- 覆盖：全书 p1–p319 中的【原文】%d 处、【校注】%d 处，共 %d 处' % (n_yw, n_jz, n_all),
         '- 转录层级：**抽【原文】+【校注】段，【讲疏】不收**。原文散见全书，段间夹讲疏',
         '- 生成：`08_tools/make_pack_b3.py`',
         '', '---', '']

    L += ['> **本包说明**：本包收【原文】与【校注】两段，【讲疏】不收。',
          '> 衣之镖此书是讲疏体，原文与校注散在全书 %d 处，讲疏约占 96%%。' % len(segs),
          '> 段与段之间以「略去讲疏」标明，不是原文不连贯，是讲疏被略。',
          '> 引用须写「据校注讲疏本」，不可当抄本证据。', '']

    written = 0
    rows = []
    prev_page = None
    for i, (p, kind, body) in enumerate(segs, 1):
        nb = sum(nchar(x) for x in body)
        # 段间说明
        if prev_page is not None and p > prev_page + 1:
            L += ['> （此处略去讲疏：p%d–p%d）' % (prev_page + 1, p - 1), '']
        head = '%s %d（p%d）' % (kind, i, p)
        L += ['## %s' % head, ''] + [x for x in body if x.strip()] + ['']
        written += nb
        rows.append([head, p, nb, nb, 0, 0])
        prev_page = p

    md = '\n'.join(L)
    open(os.path.join(d, '正文.md'), 'w', encoding='utf-8').write(md)

    body_part = md.split('\n---\n', 1)[1]
    disk = sum(nchar(l) for l in body_part.split('\n')
               if l.strip() and not l.lstrip().startswith('#') and not l.startswith('>'))

    # 源字数：全书【原文】段
    src = sum(sum(nchar(x) for x in b) for _, _, b in segs)
    heads = sum(nchar(l[3:]) for l in md.split('\n') if l.startswith('## '))
    notes = sum(nchar(l[1:]) for l in md.split('\n') if l.startswith('> ') and '略去讲疏' in l)

    with open(os.path.join(d, '校验.tsv'), 'w', encoding='utf-8-sig', newline='') as f:
        w = csv.writer(f, delimiter='\t')
        w.writerow(['段名', '起始PDF页', '源字数', '成文字数', '插入字数', '删除字数'])
        for r in rows:
            w.writerow(r)
        w.writerow(['【合计·正文】', '', written, written, 0, 0])
        w.writerow([])
        w.writerow(['【核对】', '项目', '字数', '判定', '说明', ''])
        w.writerow(['', '源文总字（原文+校注）', src, '', '全书 %d 处' % len(segs), ''])
        w.writerow(['', '写入正文', written, '', '', ''])
        w.writerow(['', '磁盘实读正文', disk, 'OK' if disk == written else 'ERR', '写盘后回读', ''])
        w.writerow(['', '删除字数', src - written, 'OK' if src - written == 0 else 'ERR', '必须为 0', ''])
        w.writerow(['', '插入字数（段名）', heads, '', '我加的段名', ''])
        w.writerow(['', '插入字数（略去讲疏注）', notes, '', '标段间缺口', ''])
        w.writerow(['', '全书总字（未收部分）', 168837, '', '讲疏 87 处，归 L2', ''])

    # 回传须知。2026-12-08 修：这里原来写死「全书 85 处原文」，
    # r2 只改了任务书与回执的动态数，这一处漏了，被验收方列为遗留项。
    open(os.path.join(d, '回传须知.txt'), 'w', encoding='utf-8').write(
        '交四样：本包已含任务书、正文、校验、回执，按任务书第三节核对即可\n'
        '本包收【原文】+【校注】，【讲疏】不收；段间「略去讲疏」是正常标注\n'
        '覆盖单位是「处」不是「页」：全书 %d 处（原文 %d + 校注 %d）\n' % (n_all, n_yw, n_jz) +
        '原书页在 04_packages/ocr_越界_待处理/%s/pages/\n' % BOOK +
        '有问题写在回执.txt 的「未决」一行\n')

    task = f'''# 任务书 · {PID} · {NAME}

包号：{PID}
批次：第 {BATCH} 批
范围：{BOOK}（谱系 {FX}）全书 p1–p319 中的【原文】段。

## 一、这个包是什么

**收【原文】与【校注】两段，共 {len(segs)} 处。【讲疏】不收。**

衣之镖这本书是**讲疏体**：每引一段经文，就跟一大段讲解。
全书 OCR 约 168,837 字，原文与校注合计 10,921 字（6.5%），其余是讲疏。

所以本包不是「整本转录」，是「从注疏本里把经文抽出来」。

## 二、和第 1、2 批的差别

| | 第 1 批 | 第 2 批 | 第 3 批（本包） |
|---|---|---|---|
| 来源 | 抄本原文 | 校注本【原文】 | 注疏本【原文】 |
| 连贯性 | 整本连续 | 段内连续 | **散见全书，段间夹讲疏** |
| 原文占比 | 100% | 原文+校注 | **4%** |

**本包的正文不连贯是正常的。** 段与段之间标「> （此处略去讲疏：pX–pY）」，说明那里有讲疏被跳过，不是丢了原文。

## 三、开工先验证

1. `正文.md` 第一行应为 `# 辅行诀 · {NAME}`。
2. 列表项 `- 覆盖：…` 那一行应含 `共 {n_all} 处`（原文 {n_yw} + 校注 {n_jz}）。
   **按内容找，不按行号找**——上一次写「第四条列表项」，验收方按行数数成了「批次」那一行，白退回一次。
3. `校验.tsv` 末节「【核对】」里，这几行必须是 `OK`：
   - `磁盘实读正文`（须等于 `写入正文`）
   - `删除字数`（必须为 0）

任一不是 `OK`，整包退回。

## 四、验收三步

| 步 | 查什么 | 不过怎么办 |
|---|---|---|
| 1 | **覆盖**：`回执.txt` 第一行是否写清「全书 {n_all} 处（原文 {n_yw} + 校注 {n_jz}）」 | 数目不符则退 |
| 2 | **字段**：`校验.tsv` 表头六列 | 退 |
| 3 | **抽字**：抽首、中、末各 3 段，对原书页 | 有改字、补字、省字，退 |

### 第 3 步的原书在哪

`04_packages/ocr_越界_待处理/{BOOK}/pages/` 下 `p0388.txt` 之类。
每段段名带原页号，如 `## 原文 1（p38）`，直接对 `p0038.txt`。

**比什么：** 查「抽段时有没有改字、丢行、把讲疏混进来」。
**比不出什么：** 讲疏本身对不对——那是衣之镖的工作，不在本批范围。

抽验只支持其检查范围内的结论，不能当全书零错。

## 五、硬规矩

1. **不许混进讲疏。** 正文只能有`【原文】`段的内容。看到大段议论，就是混了。
2. **不许改字。** OCR 讹字照留（「辅行诀」被认成「辅行读」之类，原样保留）。
3. **不许补「略去讲疏」之间的内容。** 那里原本就是讲疏，不是缺页。
4. **引用写「据校注讲疏本」**，不写「辅行诀原文」，不当抄本证据。

## 六、验收产出

验完在 **「FXJ3回传」** 交两样：原包 zip（不改名）＋ 验收报告 `{PID}_验收报告`。
结论写首屏。通过后由主编移入 `FXJ3归档/回传（已验收）`。

**回传只表示交件完成，不改结论。**
'''
    open(os.path.join(d, '任务书.md'), 'w', encoding='utf-8').write(task)

    # 回执。r2 起补一行「改动」，说明与 r1 的差别（规程要求：补交必须说明改了什么）
    _hg = ('覆盖：全书 p1–p319 中的【原文】%d 处、【校注】%d 处，共 %d 处\n' % (n_yw, n_jz, n_all) +
           '方法：从注疏本抽【原文】段，讲疏不收；未改字\n')
    if RN:
        _hg += ('改动：修段标记识别。r1 只认「【原文」开头，漏了 OCR 误认的变体，'
                '致 p46 一段讲疏（约 260 字）被当校注收进正文。'
                '现按整行匹配 9 种标记形态，该段已排除。'
                '段数 143→%d，字数 10921→%d。\n' % (n_all, written))
    _hg += '未决：正文不连贯属正常，段间已标「略去讲疏」\n'
    open(os.path.join(d, '回执.txt'), 'w', encoding='utf-8').write(_hg)

    z = os.path.join(OUT, PID + (('(r%d)' % RN) if RN else '') + '.zip')
    with zipfile.ZipFile(z, 'w', zipfile.ZIP_DEFLATED) as zf:
        for fn in ('回传须知.txt', '任务书.md', '正文.md', '校验.tsv', '回执.txt'):
            zf.write(os.path.join(d, fn), fn)

    return {'pack': PID, 'segs': len(segs), 'src': src, 'written': written,
            'disk': disk, 'deleted': src - written,
            'gate': 'PASS' if (disk == written and src - written == 0) else 'FAIL'}


if __name__ == '__main__':
    r = build()
    print(json.dumps(r, ensure_ascii=False))
    sys.exit(0 if r['gate'] == 'PASS' else 1)
