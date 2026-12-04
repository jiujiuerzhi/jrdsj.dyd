# 上市公司银行借款与财务数据合并说明

## TL;DR

能作为合并桥梁的是借款表中的**证券代码**（配合由“公告日期”提取的年份）——它与财务 DTA 中的“证券代码”口径完全一致；合并方式是把借款事件先按“公司—年”聚合，再左连接到财务面板，最终得到一个 59,241 行、50 列的公司—年度面板数据。

## 一、先厘清一个前提：两份文件各自的身份

您提到“两份 DTA”，实际提供的文件中只有一份是 DTA，另一份是 Excel：

- 财务数据：`上市公司 控制变量_剔除金融剔除ST或PT已缩尾.dta`（Stata 格式，即“我们之前使用的上市公司财务数据”）。
- 借款数据：`上市公司向银行借款.xlsx`（Excel 格式，借款事件明细）。

所以问题准确的表述是：**借款表里哪个变量能与财务 DTA 合并、为什么**。答案见下一节。

## 二、结论：用哪个变量做合并键

借款表共有 43 个变量，逐一看过之后，只有 **证券代码（B 列）** 能够充当与财务 DTA 合并的桥梁：

- 借款表的“证券代码”是 6 位字符串（如 `000022`），财务 DTA 的“证券代码”同样是 6 位字符串（如 `000002`），两者口径完全一致，可以精确匹配。DTA 里还有数值型的 `stkcd`（如 `2`），本质同一个代码，但它丢失了前导零，不如字符串列稳妥，故不用它。
- 借款表没有独立的“年份”变量，但有“公告日期（C 列）”，形如 `2012-04-26`。从中提取前四位作为年份，与 DTA 的 `year` 组成复合键（证券代码 + 年份），才能满足面板数据“一个公司一年一行”的粒度。
- 借款表其余变量——贷款金额、贷款银行、贷款期限、利率、公告标题与正文、是否签约、是否终止等——都是某笔借款事件的属性，不是公司标识，无法作为合并键；它们只能作为“合并后带过来的指标”。

一句话：**以“证券代码 + 由公告日期提取的年份”为键，把借款事件汇总到公司—年层面，再连接到财务面板。**

## 三、理由：为什么必须这样合并

### 1. 两份数据的粒度不同，不能直接拼

财务 DTA 是“公司—年度面板”：一个公司一年只有一行，共 59,241 行、46 列，主键（证券代码 + year）无重复，年份覆盖 2001—2024。借款表是“借款事件明细”：一笔借款一行，共 238,846 行，年份覆盖 2012—2025。一个公司一年可能有多笔借款，如果直接按证券代码连接，会产生“一对多”的重复膨胀，破坏财务面板的结构。

### 2. 先聚合、后连接，才能保持面板整洁

正确顺序是先把 238,846 条借款事件按（证券代码，年份）分组汇总成“每个公司每年一行”的借款指标，再与财务面板做一对一连接。这样合并后仍是 59,241 行，财务变量一行不少，借款指标补进来即可。

### 3. 以财务面板为主表做左连接

财务 DTA 是已经“剔除金融、剔除 ST/PT、已缩尾”的干净样本，是实证研究的标准分析样本。以它为主表做左连接（`how="left"`），可以完整保留这 59,241 个公司—年观测；没有借款记录的公司—年（例如 2001—2011 年本就无借款数据），借款指标填 0，表示“当年没有借款”。

## 四、合并的完整代码（带注释）

以下代码已保存为 `合并_借款与财务数据.py`，可直接运行。

```python
# -*- coding: utf-8 -*-
"""
上市公司银行借款数据 与 上市公司财务/控制变量数据 的合并

合并键：证券代码 + 年份（年份由借款表的“公告日期”提取）
合并方式：借款事件先按公司-年聚合，再左连接到财务面板
"""

import re
import zipfile
import xml.etree.ElementTree as ET
from collections import defaultdict
import pandas as pd

# ---------- 路径配置 ----------
DTA_PATH = r"D:\ProgramData\上市公司 控制变量_剔除金融剔除ST或PT已缩尾.dta"
XLSX_PATH = (
    r"C:\Users\dell\AppData\Local\Temp\baiduyunguanjia\onlinedit\cache"
    r"\b90651e40fc1aef236c60917602661ef\上市公司向银行借款.xlsx"
)
OUT_CSV = r"D:\金融大数据\合并后数据.csv"
OUT_DTA = r"D:\金融大数据\合并后数据.dta"

NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"

# ========== 第 1 步：读取财务 DTA 主表 ==========
# convert_categoricals=False：保留行业代码等原始编码，避免合并键变形
fin = pd.read_stata(DTA_PATH, convert_categoricals=False)
fin["证券代码"] = fin["证券代码"].astype(str).str.strip().str.zfill(6)
fin["year"] = fin["year"].astype(int)
print(f"[1] 财务面板：{fin.shape[0]} 行 × {fin.shape[1]} 列")

# ========== 第 2 步：流式读取借款 XLSX ==========
# 文件约 259MB，不能整表载入内存。
# 先用 ElementTree 流式读共享字符串表，再逐行解析，只取 3 列：
#   B=证券代码、C=公告日期、R=贷款金额上限/万元
z = zipfile.ZipFile(XLSX_PATH)

# 2.1 读共享字符串表（文本单元格存的是索引，需按索引还原文本）
shared = []
with z.open("xl/sharedStrings.xml") as f:
    for event, elem in ET.iterparse(f, events=("end",)):
        if elem.tag == NS + "si":
            shared.append("".join(t.text or "" for t in elem.iter(NS + "t")))
            elem.clear()

# 2.2 逐行提取 证券代码 / 公告日期 / 金额上限
recs = []
with z.open("xl/worksheets/sheet1.xml") as f:
    for event, elem in ET.iterparse(f, events=("end",)):
        if elem.tag != NS + "row" or elem.get("r") == "1":
            if elem.tag == NS + "row":
                elem.clear()
            continue
        code, date, amt = "", "", 0.0
        for c in elem.iter(NS + "c"):
            m = re.match(r"([A-Z]+)\d+", c.get("r", ""))
            if not m:
                continue
            col = m.group(1)
            if col not in ("B", "C", "R"):
                continue
            v = c.find(NS + "v")
            if v is None or v.text is None:
                continue
            # t="s" 表示文本，按索引取共享字符串；否则是数值/日期
            val = shared[int(v.text)] if c.get("t") == "s" else v.text
            if col == "B":
                code = str(val).strip().zfill(6)
            elif col == "C":
                date = str(val).strip()
            elif col == "R":
                try:
                    amt = float(val)
                except ValueError:
                    amt = 0.0
        elem.clear()
        # 公告日期形如 2012-04-26，取前 4 位为年份；异常记录跳过
        year_m = re.match(r"(\d{4})", date)
        if code and year_m:
            recs.append((code, int(year_m.group(1)), amt))

# ========== 第 3 步：借款事件 聚合到 公司-年 ==========
loan = pd.DataFrame(recs, columns=["证券代码", "year", "amt"])
g = loan.groupby(["证券代码", "year"])["amt"]
agg = g.agg(
    loan_count="count",          # 当年借款笔数
    loan_amount_sum="sum",       # 当年借款金额合计（万元）
    loan_amount_mean="mean",     # 当年单笔借款金额均值（万元）
).reset_index()
agg["loan_has"] = 1              # 有借款记录 -> 虚拟变量置 1

# ========== 第 4 步：左连接合并 ==========
# 以财务面板为主表，保证 59,241 行一行不少；未匹配到的借款指标填 0
merged = fin.merge(agg, on=["证券代码", "year"], how="left")
for col in ["loan_count", "loan_amount_sum", "loan_amount_mean", "loan_has"]:
    merged[col] = merged[col].fillna(0)
merged["loan_count"] = merged["loan_count"].astype(int)
merged["loan_has"] = merged["loan_has"].astype(int)

# ========== 第 5 步：保存 ==========
merged.to_csv(OUT_CSV, index=False, encoding="utf-8-sig")
merged.to_stata(OUT_DTA, write_index=False, version=118)
print(f"合并完成：{merged.shape[0]} 行 × {merged.shape[1]} 列")
```

## 五、合并是怎么完成的：五步详解

| 步骤 | 做了什么 | 关键点 |
|------|----------|--------|
| 1. 读财务主表 | 用 pandas 读入 DTA，得到 59,241 行公司—年面板 | 证券代码统一为 6 位字符串，与借款表对齐 |
| 2. 流式读借款表 | 逐行解析 259MB 的 xlsx，只取证券代码、公告日期、金额上限三列 | 用 XML 流式解析避免内存溢出；从公告日期提取年份 |
| 3. 按公司—年聚合 | 把 23.9 万条借款事件汇总成 36,484 个“公司—年”组合 | 生成借款笔数、金额合计、单笔均值、是否有借款 4 个指标 |
| 4. 左连接 | 以财务面板为主表，按（证券代码，year）连接借款指标 | 缺失值填 0，表示该年无借款；面板行数不变 |
| 5. 保存 | 导出 CSV 与 DTA 两种格式 | 便于 Stata、Python、Excel 后续分析 |

合并后新增的四个借款指标：

- `loan_count`：当年借款事件数（笔）。
- `loan_amount_sum`：当年贷款金额上限合计（万元）。
- `loan_amount_mean`：当年单笔贷款金额上限均值（万元）。
- `loan_has`：当年是否发生借款（1 为有、0 为无），可直接作为实证模型中的虚拟变量。

## 六、合并结果与核验

- 合并后数据：59,241 行 × 50 列（原 46 列财务变量 + 4 列借款指标）。
- 有借款记录的公司—年：30,832 个，占 52.0%。
- 年份范围：2001—2024（与财务面板一致）。
- 抽查验证：例如证券代码 000002，2012 年 2 笔借款、金额合计 128,000 万元；2016 年 13 笔、合计 1,731,075 万元，与原始借款明细一致。
- 输出文件：`合并后数据.csv` 与 `合并后数据.dta`，均在项目目录中。

## 七、注意事项与使用建议

1. 年份区间要对齐：财务面板是 2001—2024，借款表是 2012—2025 且 2025 年仅到 5 月。合并后保留到 2024 年，重叠分析区间为 2012—2024；2025 年数据不完整，不建议纳入回归。
2. 金额字段的选择：代码用“贷款金额上限/万元”，因为它在原始表中填报最完整。若研究更看重实际放款额，可把第 2 步的列从 R 改为 T（最新贷款金额）后重跑，但要注意 T 列缺失更多。
3. 极端值处理：借款金额存在少数超大额记录，做均值分析前建议按研究惯例缩尾或取对数；财务 DTA 本身已缩尾，借款指标尚未缩尾。
4. 缺失即“无借款”：借款指标填 0 代表当年没有借款记录。若担心是“未披露”而非“无借款”，可改用 `loan_has` 做稳健性检验，或限定在有披露的样本内分析。

## 元信息

- 目标读者：使用 Stata / Python 做公司金融实证研究的初学者
- 前置知识：面板数据的基本概念、pandas 的 merge 操作、XML 基础
- 技术栈版本：Python 3.13、pandas 3.1.1、Stata 118（dta 格式）
- 预计阅读时间：8 分钟
