#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""PDF 逐页 OCR 驱动（macOS Vision）。

用法：
  python3 08_tools/ocr_pdf.py <pdf> <输出目录> [--start N] [--end M] [--dpi-width 1944]

产出（每个输出目录）：
  pages/FXB_xxxx.txt      逐页文本（页码补零四位）
  ocr_manifest.csv        逐页清单：页号/图片尺寸/字数/关键词命中/判定
  ocr_run.json            运行记录：输入 SHA256、工具版本、参数、时间

判定口径（重要，写进产物，不能省）：
  可用     字数 ≥ 120 且关键词命中 ≥ 2 → 印刷体，可直接用于比对
  存疑     字数 ≥ 60 但关键词命中 < 2，或字数 60–119 → 目录/图表/半页，需目视
  不可用   字数 < 60 且图片为手写体页 → 手抄影印，OCR 无意义，必须目视转录
  无字     页面无可提取图片或纯图版

为什么分四档：任何一本里都会混着书影、手写体、图版页，OCR 出来是噪音。
不做这层分类，下游会把噪音当文本用。
注意：不要把「某页 OCR 乱码」推广成「整本不可 OCR」——先看全量比例再下结论。
"""
import sys, os, csv, json, hashlib, subprocess, tempfile, datetime, argparse

KEYWORDS = ['辅行诀', '陶弘景', '五脏', '脏腑', '用药', '法要', '汤液',
            '汤', '药', '方', '肝', '心', '脾', '肺', '肾', '补', '泻']

def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('pdf')
    ap.add_argument('outdir')
    ap.add_argument('--start', type=int, default=1)
    ap.add_argument('--end', type=int, default=0)
    ap.add_argument('--tag', default='')
    # 竖排页必须转成横排再 OCR：Vision 对竖排直读几乎全丢（实测 4 字 vs 110 字）
    ap.add_argument('--rotate', type=int, default=0, choices=[0, 90, 180, 270],
                    help='整本统一旋转角度（顺时针）。竖排古籍页多为 90 或 270')
    # 二值化能提识别率，但会吃掉淡墨与印痕，默认关
    ap.add_argument('--binarize', type=int, default=0, metavar='THRESH',
                    help='灰度阈值二值化（0=不二值化，常用 150–180）')
    ap.add_argument('--scale', type=float, default=1.0, help='放大倍数，默认 1.0')
    a = ap.parse_args()

    try:
        import pypdf
        from PIL import Image
    except ImportError as e:
        sys.exit(f'需要 pypdf 与 pillow：{e}')

    pdf = os.path.abspath(a.pdf)
    out = os.path.abspath(a.outdir)
    os.makedirs(os.path.join(out, 'pages'), exist_ok=True)

    reader = pypdf.PdfReader(pdf)
    n = len(reader.pages)
    end = a.end or n
    ocr_bin = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'bin', 'ocr_vision')
    if not os.path.exists(ocr_bin):
        sys.exit(f'缺 OCR 二进制：{ocr_bin}（先 swiftc -O 08_tools/ocr_vision.swift -o 08_tools/bin/ocr_vision）')

    rows = []
    import io
    for i in range(a.start - 1, min(end, n)):
        page = reader.pages[i]
        imgs = list(page.images)
        if not imgs:
            rows.append((i + 1, '0x0', 0, 0, '无字', '页面无可提取图片'))
            continue
        imgs.sort(key=lambda im: len(im.data), reverse=True)
        img = Image.open(io.BytesIO(imgs[0].data)).convert('L')
        # 竖排页：先转正再 OCR。不转则 Vision 只能认出页边页脚几个数字。
        if a.rotate:
            img = img.rotate(-a.rotate, expand=True)
        if a.scale != 1.0:
            img = img.resize((int(img.width * a.scale), int(img.height * a.scale)), Image.LANCZOS)
        if a.binarize:
            img = img.point(lambda x: 0 if x < a.binarize else 255)
        w, h = img.size
        with tempfile.NamedTemporaryFile(suffix='.png', delete=False) as tf:
            png = tf.name
        img.save(png)
        txt = os.path.join(out, 'pages', f'p{i+1:04d}.txt')
        try:
            r = subprocess.run([ocr_bin, png, txt], capture_output=True, timeout=120)
            if r.returncode != 0:
                rows.append((i + 1, f'{w}x{h}', 0, 0, '失败', r.stderr.decode('utf-8', 'ignore')[:60]))
                continue
            s = open(txt, encoding='utf-8').read()
            c = len(s.strip())
            hit = sum(1 for k in KEYWORDS if k in s)
            if c >= 120 and hit >= 2:
                verdict = '可用'
            elif c >= 60:
                verdict = '存疑'
            else:
                verdict = '不可用'
            rows.append((i + 1, f'{w}x{h}', c, hit, verdict, ''))
        finally:
            os.unlink(png)

    with open(os.path.join(out, 'ocr_manifest.csv'), 'w', encoding='utf-8-sig', newline='') as f:
        w = csv.writer(f)
        w.writerow(['页号', '图片尺寸', '字数', '关键词命中', '判定', '备注'])
        w.writerows(rows)

    rec = {
        'input': pdf,
        'input_sha256': sha256(pdf),
        'stage': 'ocr',
        'tool': 'vision-ocr (macOS VNRecognizeTextRequest)',
        'tool_version': subprocess.run(['sw_vers', '-productVersion'], capture_output=True).stdout.decode().strip(),
        'config': {'recognitionLanguages': ['zh-Hans', 'zh-Hant'], 'recognitionLevel': 'accurate',
                   'usesLanguageCorrection': False, 'grayscale': True,
                   'rotate_clockwise': a.rotate, 'binarize': a.binarize, 'scale': a.scale},
        'pages': f'{a.start}-{min(end, n)}',
        'total_pages': n,
        'run_at': datetime.datetime.now().astimezone().isoformat(timespec='seconds'),
        'tag': a.tag,
        'summary': {v: sum(1 for r in rows if r[4] == v) for v in ('可用', '存疑', '不可用', '无字', '失败')},
    }
    with open(os.path.join(out, 'ocr_run.json'), 'w', encoding='utf-8') as f:
        json.dump(rec, f, ensure_ascii=False, indent=1)
    print(json.dumps(rec['summary'], ensure_ascii=False))
    print('输出:', out)

if __name__ == '__main__':
    main()
