#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""查「原文字」栏简体混入 · 第 4 批 r2 验收机械项

背景：首轮五包全部出现原文字栏混简体（黄/黃、连/連、参/參、姜/薑 并存，
单包 6–19 处），回执却声称「原文字栏保持影印繁体字形」。
本检查把这类问题变成机械判定，不再靠抽字碰运气。

用法：
  python3 查简体混入.py 交付_FXJ0401.csv [更多.csv …] [--verbose]

退出码：
  0  无简体混入
  1  有混入（列出每包计数与前若干样本）

判据：字符在 SIMP 表（简体独有字形，繁体里不这么写）内即命中。
繁简同形字（心、痛、治、味）不在表内，不会误报。
SIMP 表与 自检_b4.py 内嵌表保持同步；包内自检器是独立文件，改这里不影响已发包。
"""
import sys, csv, os

# 与 自检_b4.py 同步维护：只收「简体写法≠繁体写法」的字
SIMP = set('脏汤虚实补泻阳阴气脉证头干呕发热恶风烦关节胆肾难满当归药姜'
           '黄枣术参连胶鸡麦门泽叶苈细蓣'
           '说读论释书记传闻见识认变迁转写录页号数点线图')


def check(path, verbose=False):
    rows = list(csv.reader(open(path, encoding='utf-8-sig')))
    if not rows:
        print(f'{os.path.basename(path)}: 空文件')
        return 0
    head, body = rows[0], [r for r in rows[1:] if any(x.strip() for x in r)]
    if head[:1] != ['原文字']:
        print(f'{os.path.basename(path)}: 表头不是五列双记格式，跳过（首列={head[:1]}）')
        return 0
    hits = []
    for i, r in enumerate(body, 2):
        if not r:
            continue
        yw = r[0].strip()
        for c in yw:
            if c in SIMP:
                pg = r[2].strip() if len(r) > 2 else '?'
                pos = r[3].strip() if len(r) > 3 else '?'
                hits.append((i, pg, pos, c))
    name = os.path.basename(path)
    if not hits:
        print(f'{name}: 无简体混入 ✓')
        return 0
    from collections import Counter
    by = Counter(c for _, _, _, c in hits)
    print(f'{name}: 简体混入 {len(hits)} 处  {" ".join(f"{c}×{n}" for c, n in by.most_common())}')
    if verbose:
        for i, pg, pos, c in hits:
            print(f'    第{i}行  p{pg} {pos}  「{c}」')
    else:
        for i, pg, pos, c in hits[:5]:
            print(f'    样本：第{i}行 p{pg} {pos} 「{c}」')
    return 1


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('-')]
    verbose = '--verbose' in sys.argv or '-v' in sys.argv
    if not args:
        print(__doc__)
        return 2
    bad = 0
    total = 0
    for p in args:
        if not os.path.exists(p):
            print(f'{p}: 不存在')
            bad += 1
            continue
        total += 1
        bad += check(p, verbose)
    print(f'\n共查 {total} 件，{bad} 件有混入' if total else '')
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
