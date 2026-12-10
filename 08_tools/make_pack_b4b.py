#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""第 4 批增补包：王雪苔本「简化字厘定本」（FXJ0406-0407）＋ 药表与体用图（FXJ0408）

与 make_pack_b4（繁体本）的差别：
- 简体本：页影为竖排简体经文（无校注），原文字栏照录简体字形，不许改成繁体。
- 图表包：p38 药表逐行照录、p39 五边形图文字照录＋图说。
任务书按 2026-12-10 更新后的技能口径写死三处：
  1) 生产档位（AI 视觉转录初稿＋派发方抽核，对照阅读级 ≤2%，硬伤零容忍）
  2) 回传必交自检原始终端输出（自检输出.txt）
  3) 页码三轨：书内页按页脚实际印的页码，不按「PDF−12」推算
"""
import os, sys, shutil, zipfile, csv

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(BASE, '08_tools'))
import make_pack_b4 as b4

PDF = b4.PDF
OUT = b4.OUT
BATCH = b4.BATCH

PACKS = [
    ('FXJ0406', 50, 61, '38–49', 'simp', '简化字厘定本·前半（经文，无校注）'),
    ('FXJ0407', 62, 73, '50–61', 'simp', '简化字厘定本·后半（经文，无校注；p74 空白页不入包）'),
    ('FXJ0408', 38, 39, '26–27', 'chart', '诸药之精二十五味表（p38）＋五味补泻体用图（p39）'),
]

GATE = '''## 〇、这批按什么标准做（先看）

| 项 | 定 |
|---|---|
| 生产方式 | AI 视觉转录**单遍初稿**；派发方抽字核验，抽验范围之外**未核** |
| 档位 | 对照阅读级，残错目标 ≤2%（仅就已核范围） |
| 零容忍 | 篇题、方名、条号、归属、成段脱字、整页崩坏——一处不过 |
| 不做 | 逐字校勘级、异文裁定；拿不准写 □ 或记「未决」，不猜 |

**未核部分不得当作已核数据引用。** 回执里要写清哪些页你核过、哪些没核。
'''

RULES_COMMON = '''## 五、拿不准怎么办

**别停下来问，按判据自己定，把判断依据写进回执。**

| 情况 | 怎么做 |
|---|---|
| 字模糊、认不出 | `原文字` 写 □，`备注` 写「pXX 第 N 行不清」 |
| 整页空白 | `备注` 写「pXX 空白页」，覆盖行照实写 |
| 简繁/异体判不准 | `简体` 栏照常填，`备注` 写「转写待核」 |

**只有三种情况该停手（继续做一定是废件）：**
1. 包内页影不是这本书
2. 任务书两处判据打架
3. 给的是 A 书页，让录 B 书

其余一律「记下来继续做」。

## 六、中间结果必须落盘

每做完 10–20 页，把这一段写进 `work/` 目录（如 `work/p0050-0060.md`）再继续。
只放在对话里，上下文一压缩就全丢。交件前合并成 `正文.md`。
'''

RETURN_COMMON = '''## 七、回传

- 交到资料库 **「FXJ4回传」**
- 打成 `{pid}.zip`（补交才加 `(r2)`、`(r3)`）
- 包内保留：`交付_{pid}.csv`、`正文.md`、`回执.txt`、`自检输出.txt`
- **`原页/` 不用回传**
- **补交必须多写一行 `改动：`**：改了什么、为什么、影响哪些页
- **做不出来也要交回执**：一页没做也交，覆盖写 0，把卡在哪写进「问题」
- 做到一半跑不完，在本 session 里接着做完再整包交，不交半成品
'''

PAGE_RULE = '''**两套页号都要写，但不许用差值推算。**
书内页看该页页脚／页边**实际印的页码**；PDF 页看阅读器页序。
两者一般相差 12，但中间可能有空白页、插图页，必须逐页看印刷页码确认。
'''


def taskbook_simp(pid, start, end, span, content, npages):
    return f'''# 任务书 · {pid} · 王雪苔《辅行诀脏腑用药法要校注考证》简化字厘定本

包号：{pid}　批次：第 {BATCH} 批　页段：PDF p{start}–p{end}（书内第 {span} 页），共 {npages} 页
内容：{content}

{GATE}

## 一、这是什么本子

王雪苔校注考证本上篇分两部分：前半「繁体字校注本」（另批已做），
后半「简化字厘定本」即本包——**竖排简体经文，不带双行校注**。
它是校者厘定的简体读本，与繁体本同一文本，字形为简体。

## 二、做什么

逐页读 `原页/p{start:04d}.png` … `p{end:04d}.png`，把每个字录进 `正文.md`，
再逐字生成 `交付_{pid}.csv`（一行一字，五列）。

{PAGE_RULE}

## 三、两栏怎么填

| 列 | 填什么 |
|---|---|
| `原文字` | **照录页影字形（本卷是简体字形）**，一个都不许改成繁体 |
| `简体` | 同 `原文字` 一字（本卷即简体），只作检索键 |
| `页` | PDF 页号 |
| `位置` | 行-字，如 `3-12` |
| `备注` | 没有就写「无」 |

**本卷最容易犯的错：把简体写成繁体。** 页影是「脏、药、学」，就录「脏、药、学」，
不许「还原」成「臟、藥、學」。原样才是对。

## 四、印刷符号照原样录（易错，必看）

原页印着方括号、圈号、缺字符，照符号录，不得换成汉字：

| 原页印的 | 写成 | 不许写成 |
|---|---|---|
| 方括号【病】〔炙〕 | 原样 | **一病一**（把括号记成「一」是错的） |
| 圈号 ①②③ | 原样保留 | 删掉、改成 (1) |
| 缺字空位 | □ | 猜一个字补上 |

括号不进逐字表（CSV 只放汉字，一行一个字），但 `正文.md` 必须原样带符号。

{RULES_COMMON}

{RETURN_COMMON.format(pid=pid)}

## 八、交件前自检

```
python3 自检.py 交付_{pid}.csv 正文.md > 自检输出.txt 2>&1
```

有 ✗ 改到没有；有 ⚠ 在回执写清原因。`自检输出.txt` 原样随包交。
'''


def taskbook_chart(pid, start, end, span, content, npages):
    return f'''# 任务书 · {pid} · 王雪苔本药表与体用图（图表单位）

包号：{pid}　批次：第 {BATCH} 批　页段：PDF p{start}–p{end}（书内第 {span} 页），共 {npages} 页
内容：{content}

{GATE}

## 一、这是什么

王雪苔校注考证本上篇的两页图表，属**图形单位**，不进经文序列：
- **p{start:04d}（书内 26）**：诸药之精五味五行表——25 味药按五味分五行，带 ①–④ 小注。
- **p{end:04d}（书内 27）**：五味补泻体用图——五边形图，图内与图周有文字。

## 二、做什么

### 2.1 药表页（p{start:04d}）

按原页**行序**逐行照录全部文字，一行原页文字对应 `正文.md` 一行：

```
味咸皆属火　旋覆【花】为之主　大黄为木　泽泻为土　厚朴为金　硝石为水
味甘皆属土　人参①为之主　甘草为木　大枣为火　参【门】冬为金　茯苓为水
…
```

小注 ①–④ 照录在页末，前缀 `> 注：`。
**保留【】与圈号**，不得把括号记成「一」。

### 2.2 图页（p{end:04d}）

1. 先照录图内与图周的全部文字（按从右到左、从上到下）；
2. 再写一段 `> 图说：`，用方位描述图形：
   中心是什么、五个顶点各是什么、连线方向、箭头有无、内外圈关系。
   例：`> 图说：五边形，顶点顺时针依次为「酸、苦、甘、辛、咸」，中心「土」，…`

### 2.3 逐字表

按 5.x 格式生成 `交付_{pid}.csv`，只收**文字**（含图内文字），图说段落不进逐字表。

{PAGE_RULE}

## 三、印刷符号照原样录

同前：方括号、圈号照录，不得汉字化；缺字写 □。

{RULES_COMMON}

{RETURN_COMMON.format(pid=pid)}

## 八、交件前自检

```
python3 自检.py 交付_{pid}.csv 正文.md > 自检输出.txt 2>&1
```

`自检输出.txt` 原样随包交。
'''


def build(only=None):
    os.makedirs(OUT, exist_ok=True)
    made = []
    for pid, start, end, span, kind, content in PACKS:
        if only and pid not in only:
            continue
        d = os.path.join(OUT, pid + '_src')
        if os.path.exists(d):
            shutil.rmtree(d)
        os.makedirs(d)
        npages = end - start + 1
        print(f'[{pid}] 抽页 p{start}–p{end}（{kind}）…')
        pages = b4.extract_pages(PDF, start, end, os.path.join(d, '原页'))
        if len(pages) != npages:
            print(f'  ! 页数不符：要 {npages}，得 {len(pages)}')

        tb = taskbook_simp(pid, start, end, span, content, npages) if kind == 'simp' \
            else taskbook_chart(pid, start, end, span, content, npages)
        open(os.path.join(d, '任务书.md'), 'w', encoding='utf-8').write(tb)

        with open(os.path.join(d, f'交付_{pid}.csv'), 'w', encoding='utf-8-sig', newline='') as f:
            csv.writer(f).writerows(b4.cvs_template(pid))

        open(os.path.join(d, '回执.txt'), 'w', encoding='utf-8').write(
            b4.receipt_template(pid, start, end, npages, span))

        open(os.path.join(d, '回传须知.txt'), 'w', encoding='utf-8').write(
            f'交四样：交付_{pid}.csv ＋ 正文.md ＋ 回执.txt ＋ 自检输出.txt\n'
            f'打成：{pid}.zip（补交才加 (r2)、(r3)）\n'
            f'交到：资料库「FXJ4回传」\n'
            f'范围：PDF p{start}–p{end}（书内 {span}），越界即退\n'
            f'交前先跑：python3 自检.py 交付_{pid}.csv 正文.md > 自检输出.txt\n')

        checker = '08_tools/自检_simp.py' if kind == 'simp' else '08_tools/自检_b4.py'
        shutil.copy(os.path.join(BASE, checker), os.path.join(d, '自检.py'))

        zpath = os.path.join(OUT, pid + '.zip')
        if os.path.exists(zpath):
            os.remove(zpath)
        with zipfile.ZipFile(zpath, 'w', zipfile.ZIP_DEFLATED) as z:
            for root, dirs, files in os.walk(d):
                for fn in sorted(files):
                    fp = os.path.join(root, fn)
                    z.write(fp, os.path.relpath(fp, d))
        sz = os.path.getsize(zpath)
        nent = len(zipfile.ZipFile(zpath).infolist())
        print(f'  -> {pid}.zip  {sz:,} 字节  {nent} 项  页影 {len(pages)} 张')
        made.append((pid, start, end, npages, sz, nent, len(pages)))

    print('\n=== 汇总 ===')
    for m in made:
        print(f'{m[0]}  p{m[1]}–p{m[2]}  {m[3]}页  包 {m[4]:,}字节  {m[5]}项  页影{m[6]}张')
    return made


if __name__ == '__main__':
    only = set(sys.argv[1:]) or None
    build(only)
