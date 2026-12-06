#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""独立验收器：不复用 make_pack.py 的任何函数，从 OCR 原始页重新算一遍，与交付包对照。

三遍检查：
  第 1 遍 · 覆盖与结构   — 页段是否齐、页是否缺、包内文件是否齐、ZIP 是否完整
  第 2 遍 · 字数与守恒   — 从原始 OCR 重算字数，核对「源 = 写入 + 图表排除 + 页眉页脚」
  第 3 遍 · 内容与洁净   — 逐行回查：正文每一行是否真能在 OCR 原页找到；有无残留页眉页脚

用法：python3 08_tools/verify_packs.py [--packs P01 P02 ...]
退出码：0 全通过；1 有 FAIL
"""
import os, re, sys, csv, json, io, zipfile, hashlib, unicodedata

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAGES = os.path.join(BASE, '04_packages/ocr/FX-022_传承集/pages')
PACKDIR = os.path.join(BASE, '40_return/41_return_tmp/packs')

# 独立定义，不 import make_pack —— 这是独立的第二实现
RANGES = {
    'P01': (100, 118), 'P02': (119, 131), 'P03': (132, 153), 'P04': (154, 169),
    'P05': (170, 190), 'P06': (191, 210), 'P07': (211, 231), 'P08': (232, 257),
    'P09': (258, 272), 'P10': (273, 275), 'P11': (276, 304), 'P12': (305, 320),
    'P13': (321, 339), 'P14': (340, 364), 'P15': (365, 381), 'P16': (382, 402),
    'P17': (403, 412), 'P18': (413, 430), 'P19': (431, 460), 'P20': (461, 478),
    'P21': (479, 494),
}

# 页眉页脚特征词：正文里出现即判 FAIL（除非是户籍式的引用行）
JUNK = ['唐以前中医经典', '上篇传承诸本', '上篇 传承诸本', '下篇 相关论文',
        '辅行诀五脏用药法要 传承集', '《辅行诀五脏用药法要》传承集']

def norm(s):
    """只做 NFKC + 去首尾空白，不去标点、不去空格之外的任何东西。"""
    return unicodedata.normalize('NFKC', s).strip()

def norm_loose(s):
    """宽松：去所有空白。用于行匹配。"""
    return re.sub(r'\s+', '', norm(s))

def count_chars(s):
    """计字数：只去空白，不做 NFKC。
    理由：NFKC 会把「…」（U+2026）展开成「...」，一个字变三个，导致字数虚增。
    生成器也是只去空白计数的，两边口径必须一致。"""
    return len(re.sub(r'\s+', '', s))

def read_page(n):
    p = os.path.join(PAGES, f'p{n:04d}.txt')
    if not os.path.exists(p):
        return None
    return open(p, encoding='utf-8').read()

def main():
    todo = sorted(RANGES)
    if '--packs' in sys.argv:
        i = sys.argv.index('--packs')
        todo = sys.argv[i + 1:]
    results = []
    for pk in todo:
        s, e = RANGES[pk]
        res = {'pack': pk, 'range': f'{s}-{e}', 'fails': [], 'warns': []}

        # ---------- 第 1 遍：覆盖与结构 ----------
        zips = [f for f in os.listdir(PACKDIR)
                if f.startswith(f'FXJ_B01_{pk}_') and f.endswith('.zip')]
        if len(zips) != 1:
            res['fails'].append(f'第1遍: zip 数量 {len(zips)}，应为 1')
            results.append(res); continue
        zp = os.path.join(PACKDIR, zips[0])
        res['zip'] = zips[0]
        res['zip_sha256'] = hashlib.sha256(open(zp, 'rb').read()).hexdigest()

        try:
            zf = zipfile.ZipFile(zp)
        except Exception as ex:
            res['fails'].append(f'第1遍: ZIP 打不开 {ex}')
            results.append(res); continue
        if zf.testzip() is not None:
            res['fails'].append('第1遍: ZIP CRC 校验失败')
        names = set(zf.namelist())
        need = {'回传须知.txt', '任务书.md', '正文.md', '校验.tsv', '回执.txt'}
        miss = need - names
        if miss:
            res['fails'].append(f'第1遍: 缺文件 {sorted(miss)}')
            results.append(res); continue
        extra = names - need
        if extra:
            res['warns'].append(f'第1遍: 多出文件 {sorted(extra)}')

        md = zf.read('正文.md').decode('utf-8')
        tsv = zf.read('校验.tsv').decode('utf-8-sig')
        task = zf.read('任务书.md').decode('utf-8')
        hui = zf.read('回执.txt').decode('utf-8')

        # 页段声明核对
        m = re.search(r'PDF p(\d+)–p(\d+)（共 (\d+) 页）', md)
        if not m:
            res['fails'].append('第1遍: 正文头缺页段声明')
        else:
            ds, de, dn = int(m.group(1)), int(m.group(2)), int(m.group(3))
            if (ds, de) != (s, e):
                res['fails'].append(f'第1遍: 声明页段 p{ds}-p{de} ≠ 应派 p{s}-p{e}')
            if dn != e - s + 1:
                res['fails'].append(f'第1遍: 声明页数 {dn} ≠ {e-s+1}')

        # 回执覆盖行
        mh = re.search(r'覆盖：p(\d+)–p(\d+) 全部 (\d+) 页', hui)
        if not mh:
            res['fails'].append('第1遍: 回执缺覆盖声明')
        else:
            if (int(mh.group(1)), int(mh.group(2)), int(mh.group(3))) != (s, e, e - s + 1):
                res['fails'].append('第1遍: 回执覆盖与应派不符')

        # 任务书包号与本包一致
        if f'FXJ_B01_{pk}_' not in task:
            res['fails'].append('第1遍: 任务书包号与本包不符')
        if f'p{s}–p{e}' not in task:
            res['fails'].append('第1遍: 任务书页段与本包不符')

        # 缺页
        missing = [n for n in range(s, e + 1) if read_page(n) is None]
        if missing:
            res['fails'].append(f'第1遍: OCR 源缺页 {missing}')

        # ---------- 第 2 遍：字数与守恒 ----------
        # 原始 OCR 全字（未清洗）
        raw_chars = 0
        for n in range(s, e + 1):
            t = read_page(n)
            if t:
                raw_chars += count_chars(t)

        rows = list(csv.reader(io.StringIO(tsv), delimiter='\t'))
        hdr = rows[0] if rows else []
        if hdr[:6] != ['篇名', '起始PDF页', '源字数', '成文字数', '插入字数', '删除字数']:
            res['fails'].append(f'第2遍: 校验表头不对 {hdr[:6]}')

        def val(key):
            for r in rows:
                if len(r) > 2 and r[1] == key:
                    return r[2]
            return None

        v_del = val('删除字数')
        v_wr = val('写入正文')
        v_dk = val('磁盘实读正文')
        v_x = val('图表段（按包界排除）')
        v_drop = val('卷首目录块（已弃）')
        if v_del != '0':
            res['fails'].append(f'第2遍: 删除字数 = {v_del}，应为 0')
        if v_wr is None or v_dk is None or v_wr != v_dk:
            res['fails'].append(f'第2遍: 写入 {v_wr} ≠ 磁盘回读 {v_dk}')

        # 独立重算：正文段字数（从 md 直接数，排除标题/引用/分隔）
        body = md.split('\n---\n', 1)[1] if '\n---\n' in md else md
        body = body.split('## 已按包界排除的图表', 1)[0]
        cnt = 0
        for ln in body.split('\n'):
            t = ln.strip()
            if not t or t.startswith('## ') or t.startswith('>') or t == '---':
                continue
            cnt += count_chars(t)
        try:
            if int(v_wr) != cnt:
                res['fails'].append(f'第2遍: 校验表写入 {v_wr} ≠ 独立重数 {cnt}')
        except (TypeError, ValueError):
            res['fails'].append('第2遍: 写入正文字段非数字')

        # 守恒：raw = 写入 + 图表排除 + 目录块 + 页眉页脚清除量
        try:
            accounted = int(v_wr) + int(v_x or 0) + int(v_drop or 0)
        except ValueError:
            accounted = -1
        cleared = raw_chars - accounted
        res['raw'] = raw_chars
        res['written'] = cnt
        res['cleared'] = cleared
        if cleared < 0:
            res['fails'].append(f'第2遍: 守恒为负（raw {raw_chars} < 记账 {accounted}），说明多写了字')
        # 页眉页脚清除量应远小于原文，超过 12% 说明清过头了
        if raw_chars and cleared > raw_chars * 0.12:
            res['fails'].append(f'第2遍: 清除量 {cleared} 占原文 {cleared/raw_chars:.1%}，超过 12%，疑清过头')

        # ---------- 第 3 遍：内容与洁净 ----------
        # 3a 每条正文行必须能在本包页段内的原始 OCR 中找到
        pool = []
        for n in range(s, e + 1):
            t = read_page(n)
            if t:
                pool.extend(t.split('\n'))
        poolset = set(norm_loose(x) for x in pool if x.strip())

        orphans = []
        body2 = body.split('## 已按包界排除的图表', 1)[0]
        for ln in body2.split('\n'):
            t = ln.strip()
            if not t or t.startswith('## ') or t.startswith('>') or t == '---':
                continue
            if norm_loose(t) not in poolset:
                orphans.append(t)
        if orphans:
            res['fails'].append(f'第3遍: {len(orphans)} 行在 OCR 原页中找不到，如 {orphans[:2]}')

        # 3b 页眉页脚残留
        junk = []
        for ln in body.split('## 已按包界排除的图表', 1)[0].split('\n'):
            t = ln.strip()
            if t.startswith('## ') or t.startswith('>'):
                continue
            for k in JUNK:
                if k in t:
                    junk.append(t)
                    break
        if junk:
            res['fails'].append(f'第3遍: 残留页眉页脚 {len(junk)} 行，如 {junk[:2]}')

        # 3c 空段与孤标题
        secs = re.findall(r'^## (.+)$', md, flags=re.M)
        for i, h in enumerate(secs):
            seg = md.split(f'## {h}', 1)[1].split('\n## ', 1)[0]
            lines = [x for x in seg.split('\n')
                     if x.strip() and not x.strip().startswith('>')]
            if not lines and '图表类' not in seg:
                res['warns'].append(f'第3遍: 段「{h}」无正文')

        results.append(res)

    # ---------- 汇总 ----------
    print(f"{'包':5s} {'页段':10s} {'原文':>7s} {'正文':>7s} {'清除':>6s} {'清除率':>6s} {'判定'}")
    print('-' * 66)
    fails = 0
    for r in results:
        if 'raw' in r:
            rate = f"{r['cleared']/r['raw']:.1%}" if r['raw'] else '-'
            ok = not r['fails']
            if not ok:
                fails += 1
            print(f"{r['pack']:5s} {r['range']:10s} {r['raw']:7d} {r['written']:7d} "
                  f"{r['cleared']:6d} {rate:>6s} {'PASS' if ok else 'FAIL'}")
        else:
            fails += 1
            print(f"{r['pack']:5s} {r['range']:10s} {'-':>7s} {'-':>7s} {'-':>6s} {'-':>6s} FAIL")
        for w in r['warns']:
            print(f'      warn: {w}')
        for f in r['fails']:
            print(f'      FAIL: {f}')

    print('-' * 66)
    print(f'合计 {len(results)} 包，FAIL {fails} 包')
    return 1 if fails else 0

if __name__ == '__main__':
    sys.exit(main())
