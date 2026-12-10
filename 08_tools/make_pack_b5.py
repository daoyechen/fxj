#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""第 5 批：《辅行诀五藏用药法要传承集》下篇研究论文转录（FXJ0501-0504）

产物形态与第 4 批不同：不是逐字双记表，而是**篇级**交付：
  正文.md（每篇一节，篇题/作者/页码在节首）
  篇目.csv（篇序,篇题,作者,起页,止页,备注）
  回执.txt、自检输出.txt
页影用原图原向（本书横排简体，raw 即正向）。
"""
import os, sys, shutil, zipfile, csv

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(BASE, '08_tools'))
import make_pack_b4 as b4

PDF = os.path.join(BASE, '10_material/19_nas/02_校勘辑校/陶弘景_辅行诀五藏用药法要传承集_学苑2008_张大昌钱超尘编.pdf')
OUT = os.path.join(BASE, '30_dispatch')
BATCH = 5

PACKS = [
    ('FXJ0501', 498, 541, '钱超尘《汤液经法》《伤寒论》《辅行诀》古今谈；篇末附影印图版数页'),
    ('FXJ0502', 542, 601, '王雪苔《对辅行诀的调查与校勘考释》、梁永宣《与金匮要略方关系探微》、王淑民《五脏补泻法文献传承探讨》、范志良四篇、王子旭两篇'),
    ('FXJ0503', 602, 656, '刘德兴两篇、姜宗瑞五篇、孙伯果一篇、经方配伍法则一篇'),
    ('FXJ0504', 657, 692, '徐浩等《汤液经图诠释》、徐浩《二旦六神方组方理论》、衣之镖《张大昌生平事略》'),
]


def taskbook(pid, start, end, content, npages):
    return f'''# 任务书 · {pid} · 《辅行诀五藏用药法要传承集》下篇研究论文

包号：{pid}　批次：第 {BATCH} 批　页段：PDF p{start}–p{end}，共 {npages} 页
本包论文：{content}

## 〇、这批按什么标准做（先看）

| 项 | 定 |
|---|---|
| 生产方式 | AI 视觉转录**单遍初稿**；派发方抽字核验，抽验范围外**未核** |
| 档位 | 对照阅读级（L2 研究论文层），残错目标 ≤2%（仅已核范围） |
| 零容忍 | 篇题、作者、篇序、起止页错；整篇漏录；整页崩坏 |
| 不做 | 校勘裁定、异文考订；拿不准写 □ 或记「未决」，不猜 |

**未核部分不得当作已核数据引用。**

## 一、这是什么本子

《辅行诀五藏用药法要传承集》（学苑出版社 2008，张大昌、钱超尘编）。
下篇收研究论文 20 余篇，**横排简体排印**，各篇独立起讫。
本卷属 L2（注本注文、研究论文层），**不进经文序列**，不建条号。

## 二、做什么（篇级交付，不是逐字表）

### 2.1 正文.md

每篇一节，格式固定：

```markdown
## 篇1 篇题照录（作者）

### p0498
<该页正文照录>

### p0499
<该页正文照录>
```

- 篇题照录原字，**不加书名号以外的改动**；作者与单位行照录。
- 正文按页分段，保留页眉页脚外的全部文字；**脚注、表格文字、括注照录**。
- 英文、数字、标点照原样；上标脚注号写成 `[1]`。
- **图版页**（整页为书影/拓片/照片，无排印正文）：该页只写
  `> 图版页：pXXXX（书内第 N 页），内容为 XX 书影，未转录`
- 跨页句子按页断开，不连写；下一页开头照录原字。

### 2.2 篇目.csv

| 列 | 填什么 |
|---|---|
| `篇序` | 1,2,3… 本包内连续 |
| `篇题` | 照录原题 |
| `作者` | 照录署名（多人用「、」） |
| `起页` | 该篇首 PDF 页号 |
| `止页` | 该篇末 PDF 页号（含） |
| `备注` | 图版页、续表、无署名等；没有写「无」 |

**篇界判据**：篇题居中大字 + 下一行作者署名。篇末即下一篇篇题前。
同一作者连续两篇，按篇题各算一篇。

## 三、页码

书内页看页脚实际印的页码；PDF 页看阅读器页序。
**不许用差值推算**——中间有图版插页，偏移不恒定。

## 四、拿不准怎么办

**别停下来问，按判据自己定，把依据写进回执。**

| 情况 | 怎么做 |
|---|---|
| 字迹模糊 | 正文写 □，`备注` 写「pXXX 有残字」 |
| 表格版式复杂 | 按行照录文字，行列结构在备注说明 |
| 图版页 | 按 2.1 记「图版页」，不硬抄 |
| 篇题/作者判不准 | 照录可辨部分，备注写「篇题待核」 |

停手只有三种：包内不是目标书、任务书自相矛盾、给错书页。

## 五、中间结果必须落盘

每篇做完写一次 `work/篇N.md`，交件前合并成 `正文.md`。

## 六、回传

- 交到资料库 **「FXJ5回传」**
- 打成 `{pid}.zip`（补交加 `(r2)`）
- 包内保留：`正文.md`、`篇目_{pid}.csv`、`回执.txt`、`自检输出.txt`
- **`原页/` 不用回传**
- 补交必须写一行 `改动：`
- 做不出来也要交回执（覆盖写 0，说明卡在哪）

## 七、交件前自检

```
python3 自检.py 正文.md 篇目_{pid}.csv p{start} p{end} > 自检输出.txt 2>&1
```

有 ✗ 改到没有；有 ⚠ 在回执说明。
'''


def paper_csv(pid):
    rows = [['篇序', '篇题', '作者', '起页', '止页', '备注']]
    rows.append(['（示例，删掉）1', '《汤液经法》与《辅行诀》', '某某', '498', '520', '无'])
    return rows


def receipt(pid, start, end, npages):
    return f'''覆盖：PDF p{start}–p{end}，共 {npages} 页
方法：（可选：怎么读的、用的什么工具）
未决：（有就写位置与性质，没有写「无」）
问题：（这类活难在哪；没有写「无」）
'''


def build(only=None):
    made = []
    for pid, start, end, content in PACKS:
        if only and pid not in only:
            continue
        d = os.path.join(OUT, pid + '_src')
        if os.path.exists(d):
            shutil.rmtree(d)
        os.makedirs(d)
        npages = end - start + 1
        print(f'[{pid}] 抽页 p{start}–p{end} …')
        pages = b4.extract_pages(PDF, start, end, os.path.join(d, '原页'), rotate=0)
        if len(pages) != npages:
            print(f'  ! 页数不符：要 {npages}，得 {len(pages)}')

        open(os.path.join(d, '任务书.md'), 'w', encoding='utf-8').write(
            taskbook(pid, start, end, content, npages))
        with open(os.path.join(d, f'篇目_{pid}.csv'), 'w', encoding='utf-8-sig', newline='') as f:
            csv.writer(f).writerows(paper_csv(pid))
        open(os.path.join(d, '回执.txt'), 'w', encoding='utf-8').write(
            receipt(pid, start, end, npages))
        open(os.path.join(d, '回传须知.txt'), 'w', encoding='utf-8').write(
            f'交四样：正文.md ＋ 篇目_{pid}.csv ＋ 回执.txt ＋ 自检输出.txt\n'
            f'打成：{pid}.zip（补交才加 (r2)）\n'
            f'交到：资料库「FXJ5回传」\n'
            f'范围：PDF p{start}–p{end}，越界即退\n'
            f'交前先跑：python3 自检.py 正文.md 篇目_{pid}.csv {start} {end}\n')
        shutil.copy(os.path.join(BASE, '08_tools/自检_论文.py'), os.path.join(d, '自检.py'))

        zpath = os.path.join(OUT, pid + '.zip')
        if os.path.exists(zpath):
            os.remove(zpath)
        with zipfile.ZipFile(zpath, 'w', zipfile.ZIP_DEFLATED) as z:
            for root, dirs, files in os.walk(d):
                for fn in sorted(files):
                    fp = os.path.join(root, fn)
                    z.write(fp, os.path.relpath(fp, d))
        sz = os.path.getsize(zpath)
        print(f'  -> {pid}.zip  {sz:,} 字节  页影 {len(pages)} 张')
        made.append((pid, start, end, npages, sz, len(pages)))

    print('\n=== 汇总 ===')
    for m in made:
        print(f'{m[0]}  p{m[1]}–p{m[2]}  {m[3]}页  包 {m[4]:,}字节  页影{m[5]}张')
    return made


if __name__ == '__main__':
    only = set(sys.argv[1:]) or None
    build(only)
