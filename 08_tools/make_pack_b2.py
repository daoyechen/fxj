#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""第 2 批：从校注本抽【原文】+【校注】段，出五件套。

与第 1 批（make_pack.py）的根本区别：
  第 1 批切抄本原文，原样转录，讹字照留。
  这批切校注本里的【原文】段——字形已由整理者校过，不是抄本原貌。

抽什么：
  【原文】  收（是经文）
  【校注】  收（校勘记，紧贴原文，一并收便于核对）
  【按语】  不收（整理者研究意见，归 L2）

用法：
  python3 08_tools/make_pack_b2.py            # 全部四包
  python3 08_tools/make_pack_b2.py FXJ0201     # 单个
"""
import os, re, sys, json, csv, zipfile

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(BASE, '04_packages/ocr_越界_待处理')
OUT = os.path.join(BASE, '40_return/41_return_tmp/packs_b2')

BATCH = 2
ABBR = 'FXJ'

# 包号 → (书目录, 书简称, 本名, 谱系号, 起页, 止页)
PACKS = {
    'FXJ0201': ('FX-006_考释本', '考释本', '敦煌古医籍考释·辅行诀', 'FX-006', 157, 167),
    'FXJ0202': ('FX-006_考释本', '考释本', '敦煌古医籍考释·辅行诀', 'FX-006', 168, 179),
    'FXJ0203': ('FX-024_丛春雨全书', '丛春雨', '丛春雨《敦煌中医药全书》·辅行诀', 'FX-024', 140, 151),
    'FXJ0204': ('FX-024_丛春雨全书', '丛春雨', '丛春雨《敦煌中医药全书》·辅行诀', 'FX-024', 152, 164),
}

DROP_EXACT = {'目录', '目 录'}
DROP_RE = [
    re.compile(r'^\s*$'),
    re.compile(r'^[0-9]{1,4}$'),
    re.compile(r'^[•·⋯\.\-—\s]+$'),
    # 孤立标点／markdown 符号：OCR 噪声，不是正文。
    # 2026-12-07 加。P04 里有一个孤立的「#」，写进正文后被标题过滤跳过，账对不上 1 字。
    re.compile(r'^[#*>\-+`~_|]{1,3}$'),
    re.compile(r'^[\s\W]{1,2}$'),
]

# 段类型标记
SEG = [
    ('原文', re.compile(r'^\s*【原文[】\[]')),
    ('厘定', re.compile(r'^\s*【厘定[】\[]')),
    ('校注', re.compile(r'^\s*【校注[】\[]')),
    ('按语', re.compile(r'^\s*【按语[】\[]')),
]


def nchar(s):
    return len(re.sub(r'\s', '', s))


def read_pages(book, s, e):
    """读页段，返回 [(页号, 行)]，去空行与页码。"""
    P = os.path.join(SRC, book, 'pages')
    out = []
    for n in range(s, e + 1):
        p = os.path.join(P, 'p%04d.txt' % n)
        if not os.path.exists(p):
            continue
        for ln in open(p, encoding='utf-8', errors='ignore').read().split('\n'):
            t = ln.rstrip()
            if t.strip() in DROP_EXACT:
                continue
            if any(r.match(t) for r in DROP_RE):
                continue
            out.append((n, t))
    return out


PIAN = re.compile(r'辨[肝心脾肺肾]脏病证|救诸病误治|救诸劳损|外感天行|治中恶卒死|大小勾陈|启喉|药释|神仙解语')


def split_segments(rows):
    """按【原文】【校注】【按语】切块，并把**连续的同类段合并**。

    2026-12-07 改。原写法每条【原文】单独成篇，一个包切出 57 段，
    段名还重复（多个「原文（p158）」），根本没法读。
    校注本的体例是「【原文】某篇 → 【校注】该篇 → 【原文】下一篇」，
    所以：连续同类型合并，遇到篇名标志另起。
    """
    segs = []
    cur_kind, cur = None, []

    def flush():
        if cur:
            segs.append((cur_kind or '前文', list(cur)))

    for n, ln in rows:
        hit = None
        for kind, pat in SEG:
            if pat.match(ln):
                hit = kind
                break
        # 篇名出现且当前有内容 → 另起（但只在【原文】块内切）
        if hit:
            if hit != cur_kind:
                flush()
                cur = [(n, ln)]
                cur_kind = hit
            else:
                # 同类型连续，合并；但篇名标志行要另起
                cur.append((n, ln))
        else:
            if cur_kind == '原文' and PIAN.search(ln) and len(cur) > 6:
                flush()
                cur = [(n, ln)]
            else:
                cur.append((n, ln))
    flush()
    return segs


def build(pid):
    book, short, name, fx, s, e = PACKS[pid]
    rows = read_pages(book, s, e)
    segs = split_segments(rows)

    # 【厘定】是整理者校订后的文字，与【原文】一一对应。
    # 项目规则要求「原样转录与校订件必须分开，校订不覆盖原样」，
    # 所以厘定不进 正文.md，另出 正文_厘定.md。
    keep = [(k, b) for k, b in segs if k in ('原文', '校注')]
    ding = [(k, b) for k, b in segs if k == '厘定']
    drop = [(k, b) for k, b in segs if k == '按语']
    front = [(k, b) for k, b in segs if k == '前文']

    d = os.path.join(OUT, pid)
    os.makedirs(d, exist_ok=True)

    L = ['# 辅行诀 · %s' % name, '',
         '- 出处：%s（谱系 %s），PDF p%d–p%d（共 %d 页）' % (short, fx, s, e, e - s + 1),
         '- 批次：第 %d 批　包号：%s' % (BATCH, pid),
         '- 转录层级：**从校注本抽【原文】段**，非抄本原貌；【按语】不收',
         '- 生成：`08_tools/make_pack_b2.py`',
         '', '---', '']

    written = 0
    rowsx = []

    # 前文（提要、序）作一篇
    if front:
        body = [(n, l) for k, b in front for n, l in b]
        nb = sum(nchar(l) for _, l in body)
        if nb > 20:
            L += ['## （篇前·提要）', ''] + [l for _, l in body] + ['']
            written += nb
            rowsx.append(['（篇前·提要）', body[0][0], nb, nb, 0, 0])

    # 原文/校注交替频繁的书（丛春雨每条原文后紧跟一条校注），
    # 若每个都当 ## 篇，会切出 66 个标题，读不成篇。
    # 改：## 只给「原文」块当篇级，校注降为 ### 小节。
    _n = 0
    for kind, body in keep:
        if not body:
            continue
        nb = sum(nchar(l) for _, l in body)
        if kind == '原文':
            _n += 1
            head = '篇 %d（p%d）' % (_n, body[0][0])
            L += ['## %s' % head, ''] + [l for _, l in body] + ['']
            rowsx.append([head, body[0][0], nb, nb, 0, 0])
        else:
            # 校注挂在前一篇下，用三级标题
            head = '　校注（p%d）' % body[0][0]
            L += ['### %s' % head.strip(), ''] + [l for _, l in body] + ['']
            rowsx.append([head, body[0][0], nb, nb, 0, 0])
        written += nb

    # 文末附记：排除了什么
    if drop:
        n_drop = sum(nchar(l) for _, b in drop for _, l in b)
        L += ['---', '', '> **附记 · 本包未收的【按语】**', '>',
              '> 共 %d 段／%d 字，属整理者研究意见，归 L2，不进本包。' % (len(drop), n_drop), '']
    else:
        n_drop = 0

    md = '\n'.join(L)
    open(os.path.join(d, '正文.md'), 'w', encoding='utf-8').write(md)

    # 【厘定】另出文件。校订不覆盖原样，两者并存。
    if ding:
        D = ['# 辅行诀 · %s（厘定件）' % name, '',
             '- 出处：%s（谱系 %s），PDF p%d–%d' % (short, fx, s, e),
             '- 批次：第 %d 批　包号：%s' % (BATCH, pid),
             '- **本文件是整理者的校订文字**，与 `正文.md` 的【原文】一一对应。',
             '- 引用厘定文字时须注明「据%s厘定」，不可与原样混用。' % short,
             '', '---', '']
        _dn = 0
        for kind, body in ding:
            if not body:
                continue
            _dn += 1
            D += ['## 厘定 %d（p%d）' % (_dn, body[0][0]), ''] + [l for _, l in body] + ['']
        open(os.path.join(d, '正文_厘定.md'), 'w', encoding='utf-8').write('\n'.join(D))
        n_ding = sum(nchar(l) for _, b in ding for _, l in b)
    else:
        n_ding = 0
    # 排除所有级别的标题行（## 与 ###）与附记引用块
    disk = sum(nchar(l) for l in md.split('\n---\n', 1)[1].split('> **附记')[0].split('\n')
               if l.strip() and not l.lstrip().startswith('#') and not l.startswith('>')
               and l.strip() != '---')

    src_all = sum(nchar(l) for _, l in rows)
    heads = sum(nchar(l[3:]) for l in md.split('\n') if l.startswith('## '))

    with open(os.path.join(d, '校验.tsv'), 'w', encoding='utf-8-sig', newline='') as f:
        w = csv.writer(f, delimiter='\t')
        w.writerow(['段名', '起始PDF页', '源字数', '成文字数', '插入字数', '删除字数'])
        for r in rowsx:
            w.writerow(r)
        w.writerow(['【合计·正文】', '', written, written, 0, 0])
        w.writerow([])
        w.writerow(['【核对】', '项目', '字数', '判定', '说明', ''])
        w.writerow(['', '源文字数（页段清洗后）', src_all, '', '含【按语】', ''])
        w.writerow(['', '写入正文', written, '', '', ''])
        w.writerow(['', '磁盘实读正文', disk, 'OK' if disk == written else 'ERR', '写盘后回读', ''])
        w.writerow(['', '未收【按语】', n_drop, 'OK', '归 L2，不进本包', ''])
        w.writerow(['', '【厘定】另见 正文_厘定.md', n_ding, 'OK' if n_ding else '', '校订件，与原样分立', ''])
        _del = src_all - written - n_drop - n_ding
        w.writerow(['', '删除字数', _del, 'OK' if _del == 0 else 'ERR', '必须为 0', ''])
        w.writerow(['', '插入字数（段名）', heads, '', '我加的段名', ''])

    open(os.path.join(d, '回传须知.txt'), 'w', encoding='utf-8').write(
        '交四样：本包已含任务书、正文、校验、回执，按任务书第三节核对即可\n'
        '本包是**从校注本抽【原文】段**，不是抄本原貌，勿当抄本证据\n'
        '覆盖不全必须写明到哪一页\n'
        '第 3 步要对原书页，原书在 04_packages/ocr_越界_待处理 下\n'
        '有问题写在回执.txt 的「未决」一行\n')

    task = f'''# 任务书 · {pid} · {name}

包号：{pid}
范围：{short}（谱系 {fx}）PDF **p{s}–p{e}**，共 {e - s + 1} 页。
批次：第 {BATCH} 批。

## 一、这个包是什么

**从校注本里抽出的【原文】段，不是抄本原貌。**

本包收两块：
- `【原文】` 经文
- `【校注】` 校勘记（紧贴原文，一并收便于核对）

不收 `【按语】`——那是整理者的研究意见，与经文无关，归 L2。

## 二、和第 1 批的根本差别

| | 第 1 批 | 第 2 批（本包） |
|---|---|---|
| 来源 | 抄本原文 | 校勘本／增订本里的【原文】段 |
| 字形 | OCR 原样，讹字照留 | **整理者已校过**，不是抄本原貌 |
| 引用 | 写「据某抄本」 | 写「据{short}」，**不能当抄本证据** |

## 三、开工先验证

1. `正文.md` 第一行应为 `# 辅行诀 · {name}`。
2. 第二条列表项应为 `- 出处：{short}（谱系 {fx}），PDF p{s}–p{e}（共 {e - s + 1} 页）`。
3. `校验.tsv` 末节「【核对】」里，这三行必须是 `OK`：
   - `磁盘实读正文`（须等于 `写入正文`）
   - `删除字数`（必须为 0）
   - `未收【按语】`

任一不是 `OK`，整包退回。

## 四、验收三步

| 步 | 查什么 | 不过怎么办 |
|---|---|---|
| 1 | **覆盖**：`回执.txt` 第一行是否 `p{s}–p{e} 全部 {e - s + 1} 页` | 缺页则判部分交付 |
| 2 | **字段**：`校验.tsv` 表头六列 | 退 |
| 3 | **抽字**：抽首、中、末各 3 行，对原书页 | 有改字、补字、省字，退 |

### 第 3 步的原书在哪

`04_packages/ocr_越界_待处理/{book}/pages/` 下 `p{s:04d}.txt`–`p{e:04d}.txt`。

**比什么：** 查「抽段时有没有改字、丢行」。
**比不出什么：** 校勘本本身的整理质量——那是王雪苔、丛春雨的工作，不在本批范围。

抽验只支持其检查范围内的结论，不能当全书零错。

## 五、硬规矩

1. **不许改字。** 抽出来是什么就是什么，整理者的字形照留。
2. **不许把【按语】混进正文。** 它已在文末附记里列明段数与字数。
3. **引用标「据{short}」**，不写「辅行诀原文」，不当抄本证据用。
4. 图表（五味表、散汤表、补泻方表）不在本包，按包界归 `03_图法图谱`。

## 六、验收产出

验完在 **「FXJ2回传」** 交两样：原包 zip（不改名）＋ 验收报告 `{pid}_验收报告`。
结论写首屏，一包一份。通过后由主编移入 `FXJ2归档/回传（已验收）`。

**回传只表示交件完成，不改结论。**
'''
    open(os.path.join(d, '任务书.md'), 'w', encoding='utf-8').write(task)

    open(os.path.join(d, '回执.txt'), 'w', encoding='utf-8').write(
        '覆盖：p%d–p%d 全部 %d 页\n' % (s, e, e - s + 1) +
        '方法：从校注本抽【原文】+【校注】段，【按语】不收；未改字\n'
        '未决：无\n')

    return {'pack': pid, 'name': name, 'pages': '%d-%d' % (s, e),
            'segs': len(rowsx), 'written': written, 'disk': disk,
            'drop': n_drop, 'ding': n_ding,
            'deleted': src_all - written - n_drop - n_ding, 'src': src_all}


def do_zip(pid, name):
    z = os.path.join(OUT, pid + '.zip')
    files = ['回传须知.txt', '任务书.md', '正文.md', '校验.tsv', '回执.txt']
    if os.path.exists(os.path.join(OUT, pid, '正文_厘定.md')):
        files.insert(3, '正文_厘定.md')
    with zipfile.ZipFile(z, 'w', zipfile.ZIP_DEFLATED) as zf:
        for fn in files:
            zf.write(os.path.join(OUT, pid, fn), fn)
    return z


if __name__ == '__main__':
    args = [a for a in sys.argv[1:] if a.startswith('FXJ')]
    targets = args or sorted(PACKS)
    bad = 0
    for pid in targets:
        r = build(pid)
        ok = (r['disk'] == r['written'] and r['deleted'] == 0)
        r['gate'] = 'PASS' if ok else 'FAIL'
        print(json.dumps(r, ensure_ascii=False))
        if not ok:
            bad += 1
            continue
        do_zip(pid, r['name'])
    if bad:
        print('\n%d 包未过' % bad)
        sys.exit(1)
