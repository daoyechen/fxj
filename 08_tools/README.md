# 08_tools · 工具

可执行脚本、编译入口。

**当前状态：已有 OCR 工具链。**

## 职责

项目级可执行入口：编译页面、生成清单、跑自检、出报告。

## 硬规则

- 页面与站点数据只能由编译工具生成，**不手改 `../90_out/`**。
- 执行 CLI 前读帮助。
- 回归入口：`python3 -B -m unittest discover -s tests -v`。
- 规则接口升级后不能只检查语法和哈希，**必须跑错误输入反测**。
- 工具不判版本身份、不判条界。判身份在 `../01_skeleton`，判条界在 `../06_rulings`。

## 本项目已有工具

| 文件 | 用途 |
|---|---|
| `ocr_vision.swift` | macOS Vision 逐页 OCR 源码（`VNRecognizeTextRequest`，zh-Hans／zh-Hant，accurate） |
| `bin/ocr_vision` | 编译产物（`swiftc -O ocr_vision.swift -o bin/ocr_vision`） |
| `ocr_pdf.py` | 驱动：逐页抽最大图 → OCR → 输出 `pages/pNNNN.txt`／`ocr_manifest.csv`／`ocr_run.json` |

`ocr_run.json` 记输入 SHA256、工具版本、参数、时间，可直接当复用键（见 `classical-book-vault` 技能的「判定处理复用」）。

**判定四档必须带着走**：`可用`（≥120 字且关键词命中≥2）／`存疑`／`不可用`（书影、手写体、图版页）／`无字`。

传承集实测：721 页 可用 621／存疑 36／不可用 64。不可用集中在前置书影区（1–39 页）。**不要把单页乱码推广成整本不可 OCR。**

## 可借的现成脚本

`classic-edition-collation` 技能 `scripts/` 下有 8 个可直接用的工具：

| 脚本 | 用途 |
|---|---|
| `check_contracts.py` | 表头、示例语义和文档接口检查 |
| `text_diff.py` | 全差异记录、条件字形对应与派生转换 |
| `probe_doc.py` | 文档探针（**图片对象序号不是书页号**） |
| `verify_sha256.py` | 完整流式 SHA256 |
| `manifest.mjs` | 清单生成与覆盖检查 |
| `id_guard.py` | 已有 SQLite 库的指定结构与 ID 守门 |
| `hanzinum.mjs` | 有明确格式的汉字数词与条号解析 |
| `pack_check.py`、`unzip-cn.mjs` | 可选分发包检查与解包 |

本项目 2026-12-04 的收件箱探测用的是 `probe_doc.py` 的思路加 pypdf（借用 `../伤寒杂病论/.venv-pdf`）。

## 竖排页必须先转正（2026-12-08 加）

`ocr_pdf.py` 新增三个参数：

```
--rotate {0,90,180,270}   整本统一旋转（顺时针）
--binarize THRESH         灰度二值化，常用 170–190
--scale FLOAT             放大倍数
```

**竖排古籍页不转正，Vision 几乎认不出**——每页只出 4 个字（页边页码）。
实测王雪苔本：裸跑 4 字／旋转 270° 后 159 字／再加二值化 185 达 786 字。

**判「不可 OCR」之前必须做三件事：**

1. 抽 3 页，分别跑 0 / 90 / 270 三个角度
2. 取识别字数最多的角度
3. 角度与阈值写进 `ocr_run.json`（已自动记 `config`）

不做这一步就把书判成「不可用」，等于把能做的活推掉。
FX-007 辑校本、FX-023 王雪苔两本就是这样被误判的（2026-12-08 查清并修正）。
