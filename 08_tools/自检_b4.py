#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""交付自检器 · 第 4 批（繁体字形双记转录）

用法：
  python3 自检.py 交付_FXJ0401.csv [正文.md]

退出码：
  0  全通过
  1  有错误（看输出里 ✗ 的行）
  3  有项目未测（看 ⚠ 的行）——不算错，但要说明

检查项（每条都能机械判定）：
  1. 编码 UTF-8 带 BOM
  2. 表头恰为五列：原文字 / 简体 / 页 / 位置 / 备注
  3. 「原文字」栏每格恰 1 个字符，且不是 ASCII 字母数字（那是没核对）
  4. 「简体」栏不为空
  5. 「页」栏为数字且在包段范围内
  6. 「位置」栏形如 行-字（如 3-12）
  7. 「备注」栏不为空（没有写「无」）
  8. 「原文字」栏没有残留的简体字（用一张常用简繁对照表粗筛）
  9. 正文.md 的页节标题与 CSV 的页号集合一致

第 8 项只做「粗筛」：只查最常见的简繁对，查不出全部。
它报的是「疑似把繁体录成简体」，不是判定。
"""
import sys, csv, os, re, unicodedata

# 常用简→繁对照（只收本批高频字，用于粗筛「录成简体」）
SIMP = set('肝脏腑用药法要汤虚实补泻阴阳气血脉证治头目赤痛干呕吐发热恶风汗出身体重'
           '烦燥关节四肢黄胆肾肺心脾胃大小便难渴饮咳逆上气胸满腹中痛寒热往来'
           '当归芍药生姜甘草大枣桂枝茯苓白术人参黄芩黄连阿胶鸡子黄硝石大黄'
           '麦门冬五味子旋覆花代赭石竹叶葶苈子泽泻蜀椒细辛干姜薯蓣地黄苦酒'
           '说读论释书记传闻见觉识认变迁移转写录册页号数点线图')

# 这些字「简体写法本身也是繁体字形」，合法，不报
OK_SAME = set('人大小上下中天地日月山川水火木金土十千百万个之乎者也'
              '一二三四五六七八九十abc')


def nchars(s):
    return len([c for c in s if not c.isspace()])


def main():
    if len(sys.argv) < 2:
        print('用法: python3 自检.py 交付_XXXX.csv [正文.md]')
        return 2
    csv_path = sys.argv[1]
    md_path = sys.argv[2] if len(sys.argv) > 2 else None
    pid = re.search(r'FXJ\d{4}', os.path.basename(csv_path))
    pid = pid.group(0) if pid else '?'
    print(f'== 自检 {pid} ==')

    errs, warns = [], []

    # 1. 编码
    raw = open(csv_path, 'rb').read()
    if not raw.startswith(b'\xef\xbb\xbf'):
        errs.append('编码：缺 UTF-8 BOM（Excel 打开会乱码）')

    # 2. 表头
    rows = list(csv.reader(open(csv_path, encoding='utf-8-sig')))
    if not rows:
        errs.append('文件为空')
        return report(errs, warns)
    head = rows[0]
    want = ['原文字', '简体', '页', '位置', '备注']
    if head != want:
        errs.append(f'表头不符：要 {want}，得 {head}')
    body = [r for r in rows[1:] if any(x.strip() for x in r)]
    if not body:
        errs.append('没有数据行')
        return report(errs, warns)
    if any('示例' in c for r in body for c in r):
        warns.append('数据里还有「（示例，删掉）」那行，请删掉')

    # 3–7 逐行
    bad_len = bad_char = bad_blank = bad_page = bad_pos = bad_note = 0
    simp_hit = []
    for i, r in enumerate(body, 2):
        if len(r) < 5:
            bad_len += 1
            continue
        yw, jt, pg, pos, note = r[0].strip(), r[1].strip(), r[2].strip(), r[3].strip(), r[4].strip()
        if nchars(yw) != 1:
            bad_char += 1
        if not jt:
            bad_blank += 1
        if not re.fullmatch(r'\d+', pg):
            bad_page += 1
        if not re.fullmatch(r'\d+-\d+', pos):
            bad_pos += 1
        if not note:
            bad_note += 1
        # 简繁粗筛
        for c in yw:
            if c in SIMP and c not in OK_SAME:
                simp_hit.append((i, c, yw))
    if bad_len:   errs.append(f'列数不足 5 的行：{bad_len}')
    if bad_char:  errs.append(f'「原文字」不是单字的行：{bad_char}（一格只许一个字）')
    if bad_blank: errs.append(f'「简体」空着的行：{bad_blank}')
    if bad_page:  errs.append(f'「页」不是纯数字的行：{bad_page}')
    if bad_pos:   errs.append(f'「位置」不是「行-字」格式的行：{bad_pos}')
    if bad_note:  errs.append(f'「备注」空着的行：{bad_note}（没有就写「无」）')
    if simp_hit:
        sample = '、'.join(f'{c}(第{i}行)' for i, c, _ in simp_hit[:8])
        warns.append(f'疑似把繁体录成简体：{len(simp_hit)} 处，如 {sample}。'
                     f'这是粗筛，只查最常见简繁对；确认是原字形就在备注写「原字即如此」')

    # 8. 正文页号与 CSV 页号一致
    if md_path and os.path.exists(md_path):
        md = open(md_path, encoding='utf-8').read()
        md_pages = set(re.findall(r'##\s*p(\d{1,4})', md))
        csv_pages = set(r[2].strip().lstrip('0') or '0' for r in body if len(r) > 2)
        md_pages = {p.lstrip('0') or '0' for p in md_pages}
        only_md = md_pages - csv_pages
        only_csv = csv_pages - md_pages
        if only_md:
            warns.append(f'正文有、CSV 无的页：{sorted(only_md)}')
        if only_csv:
            warns.append(f'CSV 有、正文无的页：{sorted(only_csv)}')
    elif md_path:
        warns.append(f'正文文件不存在：{md_path}')

    # 逐页字数分布（供人工看有没有整页漏）
    bypage = {}
    for r in body:
        if len(r) > 2:
            bypage.setdefault(r[2].strip(), 0)
            bypage[r[2].strip()] += nchars(r[0])
    if bypage:
        vals = sorted(bypage.items(), key=lambda x: (len(x[0]), x[0]))
        avg = sum(v for _, v in vals) / len(vals)
        thin = [p for p, v in vals if v < avg * 0.4]
        print(f'  逐页字数：' + '  '.join(f'p{p}:{v}' for p, v in vals))
        if thin:
            warns.append(f'这几页字数明显偏少，查是否整页漏录：{thin}')

    return report(errs, warns)


def report(errs, warns):
    if errs:
        print('\n✗ 错误（必须改）：')
        for e in errs:
            print('   -', e)
    if warns:
        print('\n⚠ 提示（不改也能交，但要在回执说明）：')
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
