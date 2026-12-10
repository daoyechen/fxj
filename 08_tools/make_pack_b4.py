#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""第 4 批：王雪苔《辅行诀脏腑用药法要校注考证》（FX-023）繁体本逐页转录包。

## 这批为什么这么切

王雪苔本 p15–p49 是**繁体字校注本**，p50–p75 是**简化字厘定本**——
同一段经文的两种字形，排在同一本书里。全项目只有这一份能直接做字形双记。

本批只做繁体本（p15–p49），五包分法见 `30_dispatch/包界定义_第四批.md`。

## 为什么不派 OCR 稿

竖排繁体＋双行小字夹注，Vision 啃不动。实测 8 组参数最好只有 3/8 页达标。
所以本包只给**原页页影**，让承接人逐页读图转录。

## 包里放什么

- `原页/pNNNN.png`：本包页段的页影，正向旋转好（省得承接人自己转）
- `交付_<包号>.csv`：空白模板，两栏（原文字／简体）
- `回执.txt`：空白模板，三栏
- `任务书.md`
- `回传须知.txt`

**不给 OCR 文本。** 给了它就会抄 OCR，那批活白干。
"""
import os, sys, csv, shutil, zipfile, subprocess

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PDF = os.path.join(BASE, '10_material/19_nas/02_校勘辑校/王雪苔_辅行诀脏腑用药法要校注考证_人民军医2009.pdf')
OUT = os.path.join(BASE, '30_dispatch')

BATCH = 4
BOOK = '王雪苔《辅行诀脏腑用药法要校注考证》'
FX = 'FX-023'
OFFSET = 12   # 书内页 = PDF 页 - 12

PACKS = [
    ('FXJ0401', 15, 20, '3–8',   '序文、辨肝脏病证文并方（四汤全）'),
    ('FXJ0402', 21, 25, '9–13',  '辨心脏病证文并方、又心胞病方、辨脾脏病证文并方前半'),
    ('FXJ0403', 26, 31, '14–19', '辨脾脏病证文并方（大补脾止）、辨肺脏病证文并方、辨肾脏病证文并方'),
    ('FXJ0404', 32, 37, '20–25', '救诸病误治方、救诸劳损病方'),
    ('FXJ0405', 40, 49, '28–37', '外感天行方、治中恶卒死方、附启喉熨耳方'),
]

# 本批剔除的页：图表单列，归 03_图法图谱；不塞进经文包
#   p38（书内26）「诸药之精」五味五行表   — 表，属图形单位
#   p39（书内27）五味补泻体用图（五边形） — 图，属图形单位
# 依据：AGENTS 二.11 与第 1 批包界定义第三、四节「不切图表」。
# 这两页另册做，不进 FXB 序列。


def _cn_count(text):
    import re
    return len(re.findall(r'[\u4e00-\u9fff]', text))


def detect_rotation(im, ocr_bin, min_conf=150):
    """逐页检测方向：0/90/180/270 各试，取中文识别字数最多的角度。

    上一版整本统一转 270°，但源扫描方向混杂（p15 正、p21/p26 横），
    统一角度必然一半转坏。必须逐页判。
    """
    import subprocess, tempfile, os
    best_ang, best_n = 0, -1
    for ang in (0, 270, 90, 180):
        im2 = im.rotate(-ang, expand=True) if ang else im
        tf = tempfile.NamedTemporaryFile(suffix='.png', delete=False)
        im2.save(tf.name)
        out = tf.name + '.txt'
        subprocess.run([ocr_bin, tf.name, out], capture_output=True)
        n = _cn_count(open(out, encoding='utf-8').read()) if os.path.exists(out) else 0
        os.unlink(tf.name)
        os.path.exists(out) and os.unlink(out)
        if n > best_n:
            best_ang, best_n = ang, n
        if n >= min_conf and ang == 0:
            break  # 原方向已够好，不必再试
        if best_n >= min_conf and n < best_n * 0.3:
            break  # 后面的角度明显更差，提前收
    return best_ang, best_n


def extract_pages(pdf, start, end, outdir, rotate=0, detect=False,
                  ocr_bin='08_tools/bin/ocr_vision'):
    """抽页转 PNG。

    2026-12-09 二次修正：实测本书全部原图都是**正向竖排**（p15/21/24/26 抽验
    四页全一致），上一版「统一转 270°」把每页都转坏了——起因是拿 OCR 字数
    判方向，但 OCR 偏好「横排化」的错向，字数多不等于方向对。
    正确做法：先看图定全书方向，再决定转不转。detect 仅备用于方向混杂的书。
    """
    from PIL import Image
    import pypdf, io
    r = pypdf.PdfReader(pdf)
    os.makedirs(outdir, exist_ok=True)
    made = []
    for i in range(start - 1, min(end, len(r.pages))):
        imgs = list(r.pages[i].images)
        if not imgs:
            print(f'  ! p{i+1} 无图，跳过')
            continue
        imgs.sort(key=lambda im: len(im.data), reverse=True)
        im = Image.open(io.BytesIO(imgs[0].data)).convert('L')
        if detect:
            ang, conf = detect_rotation(im, ocr_bin)
            if ang == 0 and conf < 20:
                ang = rotate
            elif ang:
                im = im.rotate(-ang, expand=True)
            print(f'  p{i+1}: 旋转 {ang}° (识别{conf}字)')
        elif rotate:
            im = im.rotate(-rotate, expand=True)
        fn = f'p{i+1:04d}.png'
        path = os.path.join(outdir, fn)
        im.save(path, optimize=True)
        made.append((fn, os.path.getsize(path), im.size))
    return made


def taskbook(pid, start, end, span_printed, content, npages):
    return f'''# 任务书 · {pid} · {BOOK}

包号：{pid}
批次：第 {BATCH} 批
范围：PDF p{start}–p{end}（共 {npages} 页）／书内第 {span_printed} 页


## 〇、这批按什么标准做（先看）

| 项 | 定 |
|---|---|
| 生产方式 | AI 视觉转录**单遍初稿**；派发方抽字核验，抽验范围之外**未核** |
| 档位 | 对照阅读级，残错目标 ≤2%（仅就已核范围） |
| 零容忍 | 篇题、方名、条号、归属、成段脱字、整页崩坏——一处不过 |
| 不做 | 逐字校勘级、异文裁定；拿不准写 □ 或记「未决」，不猜 |

**未核部分不得当作已核数据引用。** 回执写清哪些页核过、哪些没核。

## 一、这个包是什么

**{BOOK}**（谱系 {FX}）上篇「**一、繁体字校注本**」的一部分。

本包内容：{content}

**这批活一句话说清：把影印页上的繁体字，照字形一个字一个字录下来。**

不是校对，不是整理，不是判定对错。**看到什么字就录什么字。**

## 二、这本书为什么值得做

王雪苔这本上篇，**同一段经文排了两遍**：

| 部分 | 书内页 | 字形 |
|---|---|---|
| 一、繁体字校注本 | 3–37 | **繁体** |
| 二、简化字厘定本 | 38–63 | **简体** |

前半是繁体，后半是同一段文字的简体厘定。**全项目只有这一份能做到「原文＋简体」两栏并列。**

项目规矩（AGENTS.md 二.6）要求字形双记，但前几批收的全是简体排印本，繁体栏一直空着。**这个包是补那一栏的起点。**

## 三、五包怎么分的

| 包号 | PDF 页段 | 书内页 | 内容 |
|---|---|---|---|
| FXJ0401 | p15–p20 | 3–8 | {PACKS[0][4]} |
| FXJ0402 | p21–p25 | 9–13 | {PACKS[1][4]} |
| FXJ0403 | p26–p31 | 14–19 | {PACKS[2][4]} |
| FXJ0404 | p32–p37 | 20–25 | {PACKS[3][4]} |
| FXJ0405 | p40–p49 | 28–37 | {PACKS[4][4]} |

**本包是 {pid}，只做 p{start}–p{end}。** 别的包不碰。

### 注意：p38、p39 不属本批

书内第 26、27 页（PDF p38、p39）是**「诸药之精」五味五行表**和**五味补泻体用图（五边形）**。

按项目规矩（AGENTS 二.11、第 1 批包界定义第三、四节），**图表单列图形单位，不进经文包**。这两页归 `03_图法图谱`，另册做。

**所以 p37 之后直接跳到 p40，中间两页不是漏了。** 承接人不必找、不必补、不必「顺手做了」。

## 四、包里有什么

```
{pid}/
  ├ 原页/p{start:04d}.png … p{end:04d}.png   ← 本包 {npages} 页页影，已转正向
  ├ 交付_{pid}.csv                          ← 两栏对照表（空白模板）
  ├ 自检.py                                 ← 交前必须跑，见下
  ├ 回执.txt                                ← 三栏（空白模板）
  ├ 任务书.md
  └ 回传须知.txt
```

**包里没有 OCR 文本，是故意的。** 有 OCR 稿就会去抄 OCR；OCR 稿在这本书上识别率不到三成，抄了等于全错。

## 五、怎么做

### 5.1 逐页读图

打开 `原页/p{start:04d}.png`，从上到下、从右到左，把每个字录进 `正文.md`。

**只准照页影录，禁止凭任何电子文本、记忆或「这本书我知道」补写。**
录的每个字都要能在页影上指出来；页影上没有的字一个不许多。
验收时会抽字比对页影，异字、脱行、多字都按退件处理，无让步。

### 5.1.1 本批已知漫漶页（预先申报）

下面几页原页本身就糊，**这些页出现 □ 不算异常**，其余页出现 □ 要说明理由：

| 页 | 情况 |
|---|---|
| p24–p25 | 双行小字密集、字小，个别字迹漫漶 |
| p34 | 行草写刻体，连笔多，多字仅可辨骨架 |
| p47–p49 | 透背字干扰，部分字漫漶 |

不在本包页段的不用管。

每页一节：

```markdown
## p{start:04d}（书内第 {start-OFFSET} 页）

<正文照录>
```

**两套页号都要写，但不许用差值推算。** 书内页看该页页脚／页边**实际印的页码**；PDF 页看阅读器页序。两者一般差 12，但中间可能有空白页、插图页，必须逐页确认。

### 5.2 双行小字夹注

原书版式：**正文单行大字，校注是双行小字挤在下面**，多以 ①②③ 圈号开头。

看到这种，另起一行，前缀 `> 注：`：

```markdown
## p0017（书内第 5 页）

小泻肝汤：治肝实，两胁下痛，痛引少腹，迫急，时干呕者方。
枳实熬 芍药 生姜各三两
右三味，以清浆水三升，煮取一升，顿服之。不瘥，即重作服之。

> 注：①肝實：乙本此下衍「或病」字。
> 注：②迫急當有乾嘔：乙本作「兩目赤痛」。
```

**判不准是小字还是正文：按正文收，记进「未决」。** 宁可多收一条注，不要漏一段经文。

### 5.2.1 印刷符号照原样录（易错，必看）

原页印着方括号、圈号、缺字符，**照符号录，不得换成汉字**：

| 原页印的 | 写成 | 不许写成 |
|---|---|---|
| 方括号 `【病】`〔炙〕 | `【病】`、`〔炙〕` 原样 | **`一病一`**（把括号记成「一」是错的，一 是数字，会改变文义） |
| 圈号 ①②③ | 原样保留 | 删掉、改成 (1) |
| 缺字空位 | `□` | 猜一个字补上 |
| 间隔号・ | 原样 | 删 |

**方括号内的字是校者补/改的字，符号本身也是原书版式的一部分。**
括号不进逐字表（`交付_*.csv` 一份只放汉字，一行一个字），但 `正文.md` 必须原样带符号。

### 5.3 两栏对照表

`交付_{pid}.csv` 一行一个字，五列：

| 列 | 填什么 |
|---|---|
| `原文字` | 照录的繁体字形，**一个都不许改成简体** |
| `简体` | 对应简体写法，只作检索键 |
| `页` | PDF 页号 |
| `位置` | 第几行第几字 |
| `备注` | 「转写待核」等；没有就写「无」 |

**这是本包最核心的产出。** 逐字对应，不许跳字、不许合并。

简繁一对多判不准的（如「發／髮」都简化成「发」），`简体` 栏正常填「发」，`备注` 标「转写待核」。

### 5.4 认不出的字

写 `□`，**不猜**。

如果只能辨出半边，写「仅可辨『氵』旁」这类描述，进「未决」栏。

**绝对不许拿别的版本（传承集、考释本）去补这里的字。** 各本不同，A 本缺字不能用 B 本填。

## 六、验收三步

| 步 | 查什么 | 不过怎么办 |
|---|---|---|
| 0 | **自检**：`python3 自检.py 交付_{pid}.csv 正文.md` | 有 ✗ 就改到没有；有 ⚠ 在回执说明 |
| 1 | **覆盖**：`回执.txt` 第一行是否写清「PDF p{start}–p{end}，共 {npages} 页，书内第 {span_printed} 页」 | 页数不符则退 |
| 2 | **字段**：`交付_{pid}.csv` 五列表头逐字相符；UTF-8 带 BOM | 退 |
| 3 | **抽字**：抽首、中、尾各 5 字，对 `原页/` 里的页影 | 改字、补字、省字，退 |

**第 0 步先跑，不要跳过。** 自检查的都是机械项（BOM、表头、每格一个字、页是数字、位置格式、备注非空），跑一遍能省一轮退件。

自检报 ✗ 必须改掉再交。报 ⚠ 可以交，但回执里要写清为什么（如「p22 第3字原字即作『脏』，非误录」）。

### 第 3 步比什么

**比字形。** 抽一个繁体字，看 `原文字` 栏写的是不是原字形：

- 页上是「臟」，录成「脏」→ **错**，退
- 页上是「發」，录成「发」→ **错**，退
- 页上是「爲」，录成「為」→ **错**，退（异体照原样）

**比不出什么：** 王雪苔的校注对不对、经文内容通不通。那不在本批范围。

抽验只支持其检查范围内的结论，不能当全包零错。

## 七、硬规矩

1. **原文字栏绝不改简。** 简体只进 `简体` 栏，不许覆盖、回写原文字。
   注意：原书本身有些字就印简体字形（如「人参」的参、「术」「门」），
   那是原字形，照录即对；不要为了「看起来像繁体」把这些字改成繁体。
2. **不许改字、补字、省字。** OCR 讹字、原书误字，一律照留。
3. **不许用别的版本补字。** 缺就写 □。
4. **双套页号。** PDF 页与书内页都写，差 12。
5. **只做本包页段。** 越界做到别的包，整包退。
6. **不做简体本**（p50 起）。那是第 5 批。
7. **引用写「据王雪苔校注考证本（繁体）」**，不写「辅行诀原文」。

## 七之二、中间结果必须落盘

**每做完 10–20 页，把这一段的转录写进 `work/` 目录再继续**（如 `work/p0015-0020.md`）。
只放在心里或只留在对话里，上下文一压缩就全丢，要重做。
交件前把 `work/` 各段合并成 `正文.md`，再生成 `交付_{pid}.csv`。`work/` 留在包里无妨。

## 八、回传

- 交到资料库 **「FXJ4回传」**
- 打成 `{pid}.zip`（补交才加 `(r2)`、`(r3)`）
- 包内保留：`交付_{pid}.csv`、`正文.md`、`回执.txt`、`自检输出.txt`（原始终端输出）
- **`原页/` 不用回传**——那是派发方给的，不用还
- **补交必须多写一行 `改动：`**：改了什么、为什么改、影响哪些页。
  例：`改动：p21 主治句「痹」改「脅」（对页影核实）；补 p24 三处 □`
- **做不出来也要交回执**：一页没做也交，覆盖写 0，把卡在哪写进「问题」。
  不交＝失联，派发方只能干等。
- 做到一半跑不完，**在本 session 里接着做完再整包交**，不交半成品。

## 九、拿不准怎么办

**别停下来问，按下面判据自己定，把判断依据写进回执。**

| 情况 | 怎么做 |
|---|---|
| 字模糊、认不出 | `原文字` 写 □，`备注` 写「pXX 第 N 行第 M 字不清」 |
| 双行小字还是正文判不准 | 按正文收，`备注` 写「pXX 疑为注文，按正文收」 |
| 简繁对应判不准 | `简体` 栏照常填，`备注` 写「转写待核」 |
| 整页空白 | `备注` 写「pXX 空白页」，覆盖行照实写 |

**只有三种情况该停手（继续做一定是废件）：**
1. 包内页影不是这本书
2. 任务书两处判据打架
3. 给的是 A 书页，让录 B 书

其余一律「记下来继续做」。
'''


def cvs_template(pid):
    rows = [['原文字', '简体', '页', '位置', '备注']]
    rows.append(['（示例，删掉）朕', '朕', '15', '1-1', '无'])
    return rows


def receipt_template(pid, start, end, npages, span):
    return f'''覆盖：PDF p{start}–p{end}，共 {npages} 页，书内第 {span} 页
方法：（可选：怎么读的、用的什么工具）
未决：（有就写位置与性质，没有写「无」）
问题：（这类活难在哪；没有写「无」）
'''


def build(only=None):
    os.makedirs(OUT, exist_ok=True)
    made = []
    for pid, start, end, span, content in PACKS:
        if only and pid not in only:
            continue
        d = os.path.join(OUT, pid + '_src')
        if os.path.exists(d):
            shutil.rmtree(d)
        os.makedirs(d)
        npages = end - start + 1

        print(f'[{pid}] 抽页 p{start}–p{end} …')
        pages = extract_pages(PDF, start, end, os.path.join(d, '原页'))
        if len(pages) != npages:
            print(f'  ! 页数不符：要 {npages}，得 {len(pages)}')

        # 任务书
        open(os.path.join(d, '任务书.md'), 'w', encoding='utf-8').write(
            taskbook(pid, start, end, span, content, npages))

        # 双栏模板
        with open(os.path.join(d, f'交付_{pid}.csv'), 'w', encoding='utf-8-sig', newline='') as f:
            csv.writer(f).writerows(cvs_template(pid))

        # 回执
        open(os.path.join(d, '回执.txt'), 'w', encoding='utf-8').write(
            receipt_template(pid, start, end, npages, span))

        # 回传须知（五行以内）
        open(os.path.join(d, '回传须知.txt'), 'w', encoding='utf-8').write(
            f'交三样：交付_{pid}.csv ＋ 正文.md ＋ 回执.txt\n'
            f'打成：{pid}.zip（补交才加 (r2)、(r3)）\n'
            f'交到：资料库「FXJ4回传」\n'
            f'范围：PDF p{start}–p{end}（书内 {span}），越界即退\n'
            f'交前先跑：python3 自检.py 交付_{pid}.csv 正文.md\n')

        # 自检器：交付形态是「五列 CSV」，就配一个查五列 CSV 的
        shutil.copy(os.path.join(BASE, '08_tools/自检_b4.py'), os.path.join(d, '自检.py'))

        # 打包
        zpath = os.path.join(OUT, pid + '.zip')
        if os.path.exists(zpath):
            os.remove(zpath)
        with zipfile.ZipFile(zpath, 'w', zipfile.ZIP_DEFLATED) as z:
            for root, dirs, files in os.walk(d):
                for fn in sorted(files):
                    fp = os.path.join(root, fn)
                    rel = os.path.relpath(fp, d)
                    z.write(fp, rel)
        sz = os.path.getsize(zpath)
        nent = len(zipfile.ZipFile(zpath).infolist())
        print(f'  -> {pid}.zip  {sz:,} 字节  {nent} 项  页影 {len(pages)} 张')
        made.append((pid, start, end, npages, sz, nent, len(pages)))

    print('\n=== 汇总 ===')
    for m in made:
        print(f'{m[0]}  p{m[1]}–p{m[2]}  {m[3]}页  包 {m[4]:,}字节  {m[5]}项  页影{m[6]}张')
    return made


if __name__ == '__main__':
    import sys
    only = set(sys.argv[1:]) or None  # 传包号则只重切这几包
    build(only)
