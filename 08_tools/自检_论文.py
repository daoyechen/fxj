#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""论文转录自检器（第 5 批）：正文.md + 篇目.csv

用法：
  python3 自检.py 正文.md 篇目_FXJ0501.csv <起页> <止页>

退出码：0 全过 / 1 有错 / 3 有提示
检查项：
  1 CSV：UTF-8 BOM、表头六列、篇序连续、起止页为数字且在区间内、起≤止、备注非空
  2 正文：每篇一个 `## 篇N` 节，与 CSV 行一一对应；节内 `### pNNNN` 页标记
  3 覆盖：区间内每个页号都要有 `### pNNNN` 段或「图版页」标记
  4 篇体量：每篇正文汉字 ≥ 100（防篇题空壳）
"""
import sys, csv, re, os


def nchars(s):
    return len(re.findall(r'[\u4e00-\u9fff]', s))


def main():
    if len(sys.argv) < 5:
        print(__doc__)
        return 2
    md_path, csv_path, start, end = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4])
    errs, warns = [], []

    raw = open(csv_path, 'rb').read()
    if not raw.startswith(b'\xef\xbb\xbf'):
        errs.append('篇目.csv 缺 UTF-8 BOM')
    rows = list(csv.reader(open(csv_path, encoding='utf-8-sig')))
    if not rows:
        errs.append('篇目.csv 为空')
        return report(errs, warns)
    head, body = rows[0], [r for r in rows[1:] if any(x.strip() for x in r)]
    want = ['篇序', '篇题', '作者', '起页', '止页', '备注']
    if head != want:
        errs.append(f'篇目表头不符：要 {want}，得 {head}')
    if any('示例' in c for r in body for c in r):
        warns.append('篇目.csv 还留着「示例，删掉」行')
    seqs, ok_rows = [], []
    for i, r in enumerate(body, 2):
        if len(r) < 6:
            errs.append(f'篇目第{i}行列数不足 6')
            continue
        seq, title, author, sp, ep, note = [x.strip() for x in r[:6]]
        try:
            seq = int(seq); sp = int(sp); ep = int(ep)
        except ValueError:
            errs.append(f'篇目第{i}行 篇序/起页/止页 不是数字')
            continue
        if not title:
            errs.append(f'篇目第{i}行 篇题空')
        if sp > ep:
            errs.append(f'篇目第{i}行 起页>止页（{sp}>{ep}）')
        if sp < start or ep > end:
            errs.append(f'篇目第{i}行 页码越界（{sp}-{ep}，包范围 {start}-{end}）')
        if not note:
            errs.append(f'篇目第{i}行 备注空（没有写「无」）')
        seqs.append(seq); ok_rows.append((seq, title, sp, ep))
    if seqs and sorted(seqs) != list(range(1, len(seqs) + 1)):
        errs.append(f'篇序不连续：{sorted(seqs)}')

    md = open(md_path, encoding='utf-8').read() if os.path.exists(md_path) else ''
    if not md:
        errs.append('正文.md 缺失或为空')
        return report(errs, warns)

    secs = re.split(r'^##\s+篇', md, flags=re.M)[1:]
    if len(secs) != len(ok_rows):
        errs.append(f'正文篇节数 {len(secs)} ≠ 篇目行数 {len(ok_rows)}')

    pages_in_md = set(int(p) for p in re.findall(r'^###\s*p?(\d{3,4})', md, flags=re.M))
    need = set(range(start, end + 1))
    missing = sorted(need - pages_in_md)
    if missing:
        errs.append(f'正文缺这些页的段落：{missing[:12]}{"…" if len(missing) > 12 else ""}')

    for sec in secs:
        n = nchars(sec)
        m = re.match(r'\s*(\d+)\s+(.{0,40})', sec)
        if n < 100:
            warns.append(f'篇「{m.group(2) if m else "?"}」正文仅 {n} 字，查是否空壳')

    return report(errs, warns)


def report(errs, warns):
    if errs:
        print('✗ 错误（必须改）：')
        for e in errs:
            print('   -', e)
    if warns:
        print('⚠ 提示（不改也能交，但要在回执说明）：')
        for w in warns:
            print('   -', w)
    if errs:
        print('\n结论：不通过')
        return 1
    if warns:
        print('\n结论：通过（有提示项）')
        return 3
    print('\n结论：全项通过')
    return 0


if __name__ == '__main__':
    sys.exit(main())
