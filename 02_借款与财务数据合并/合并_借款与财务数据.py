# -*- coding: utf-8 -*-
"""
=============================================================================
程序名称：上市公司银行借款数据 与 上市公司财务/控制变量数据 的合并
=============================================================================

一、两份文件的角色与粒度（为什么要先聚合再合并）
-----------------------------------------------------------------------------
1) 财务数据（DTA）：上市公司 控制变量_剔除金融剔除ST或PT已缩尾.dta
   - 粒度：公司-年度面板（一个公司一年 = 一行），共 59,241 行、46 列
   - 主键：证券代码 + year（已验证无重复）
   - 年份：2001—2024
   - 含 Size / Lev / ROA / ROE / TobinQ / Growth / SOE 等财务与控制变量
   - 角色：这是"被解释变量要放进去"的基准面板，合并时作为【主表(left)】

2) 借款数据（XLSX）：上市公司向银行借款.xlsx
   - 粒度：借款事件明细（一笔借款 = 一行），共 238,846 行、43 列
   - 年份：2012—2025（2025 仅到 5 月，不完整）
   - 角色：提供"借款"相关指标，合并时作为【从表(right)】

二、用哪个变量做合并键（回答"哪一份能跟财务数据合并"）
-----------------------------------------------------------------------------
借款表 43 个变量中，只有【证券代码(B列)】能充当与财务 DTA 合并的桥梁：
  - 借款表"证券代码"是 6 位字符串（如 000022），DTA"证券代码"也是 6 位字符串
    （如 000002），口径完全一致，可直接精确匹配。
  - 借款表没有独立的"年份"列，但有【公告日期(C列)】，从中提取年份后，
    与 DTA 的 year 组成复合键（证券代码 + 年份），才能做面板数据的合并。
  - 其余变量（金额、银行、期限、利率、公告标题/内容等）都是借款事件的属性，
    不是公司标识，无法作为合并键；它们只能作为"合并后带过来的指标"。
结论：以"证券代码 + 由公告日期提取的年份"为键，把借款事件聚合到公司-年层面，
      再左连接到财务面板。这样既保留了 DTA 的全部样本，又补上了借款指标。

三、合并产出
-----------------------------------------------------------------------------
- 合并后数据.csv / 合并后数据.dta：公司-年面板，DTA 原 46 列 + 借款指标 4 列
  借款指标：
    loan_count        当年借款事件数（笔）
    loan_amount_sum   当年贷款金额上限合计（万元）
    loan_amount_mean  当年单笔贷款金额上限均值（万元）
    loan_has          当年是否发生借款（1=有，0=无；虚拟变量）
- 未匹配到借款的公司-年（如 2001—2011 全区间）：计数与金额填 0，loan_has 填 0。

四、注意事项
-----------------------------------------------------------------------------
- 财务面板覆盖 2001—2024，借款覆盖 2012—2025，重叠区间为 2012—2024；
  2025 借款因不完整，合并后仅保留到 2024（与 DTA 对齐）。
- 借款"金额"字段存在极端值与缺失，这里用"贷款金额上限/万元"(R列)，
  因其填报最完整；如研究需要可改用"最新贷款金额/万元"重跑。
=============================================================================
"""

import re
import zipfile
import xml.etree.ElementTree as ET
from collections import defaultdict

import pandas as pd

# ---------------------------- 路径配置 ----------------------------
DTA_PATH = r"D:\ProgramData\上市公司 控制变量_剔除金融剔除ST或PT已缩尾.dta"
XLSX_PATH = (
    r"C:\Users\dell\AppData\Local\Temp\baiduyunguanjia\onlinedit\cache"
    r"\b90651e40fc1aef236c60917602661ef\上市公司向银行借款.xlsx"
)
OUT_CSV = r"D:\金融大数据\合并后数据.csv"
OUT_DTA = r"D:\金融大数据\合并后数据.dta"

NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"


# ============================ 第 1 步：读取财务 DTA 主表 ============================
# convert_categoricals=False：保留行业代码等原始编码，不转成中文标签，避免合并键变形
fin = pd.read_stata(DTA_PATH, convert_categoricals=False)
fin["证券代码"] = fin["证券代码"].astype(str).str.strip().str.zfill(6)
fin["year"] = fin["year"].astype(int)
print(f"[1] 财务面板读取完成：{fin.shape[0]} 行 × {fin.shape[1]} 列")


# ============================ 第 2 步：流式读取借款 XLSX ============================
# 文件约 259MB、解压后 XML 达 326MB，不能整表读入内存。
# 策略：先用 ElementTree 流式读共享字符串表(sharedStrings)，再逐行解析 worksheet，
#       只取合并所需的 3 列：B=证券代码、C=公告日期、R=贷款金额上限/万元。
z = zipfile.ZipFile(XLSX_PATH)

# 2.1 读共享字符串表（文本单元格存的是索引，需按索引还原文本）
shared = []
with z.open("xl/sharedStrings.xml") as f:
    for event, elem in ET.iterparse(f, events=("end",)):
        if elem.tag == NS + "si":
            shared.append("".join(t.text or "" for t in elem.iter(NS + "t")))
            elem.clear()
print(f"[2.1] 共享字符串表读取完成：{len(shared)} 条")

# 2.2 逐行提取 证券代码 / 公告日期 / 金额上限
recs = []  # 暂存 (证券代码, 年份, 金额)；约 24 万行，内存可承受
with z.open("xl/worksheets/sheet1.xml") as f:
    for event, elem in ET.iterparse(f, events=("end",)):
        if elem.tag != NS + "row" or elem.get("r") == "1":  # 跳过表头
            if elem.tag == NS + "row":
                elem.clear()
            continue
        code, date, amt = "", "", 0.0
        for c in elem.iter(NS + "c"):
            m = re.match(r"([A-Z]+)\d+", c.get("r", ""))
            if not m:
                continue
            col = m.group(1)
            if col not in ("B", "C", "R"):  # 只取需要的三列
                continue
            v = c.find(NS + "v")
            if v is None or v.text is None:
                continue
            # t="s" 表示文本，按索引去共享字符串表里取；否则是数值/日期序列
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
        # 公告日期形如 "2012-04-26"，取前 4 位作年份；异常记录直接跳过
        year_m = re.match(r"(\d{4})", date)
        if code and year_m:
            recs.append((code, int(year_m.group(1)), amt))
print(f"[2.2] 借款事件提取完成：{len(recs)} 条有效记录")


# ============================ 第 3 步：借款事件 聚合到 公司-年 ============================
loan = pd.DataFrame(recs, columns=["证券代码", "year", "amt"])
g = loan.groupby(["证券代码", "year"])["amt"]
agg = g.agg(loan_count="count",           # 当年借款笔数
            loan_amount_sum="sum",        # 当年借款金额合计（万元）
            loan_amount_mean="mean").reset_index()  # 当年单笔均值（万元）
agg["loan_has"] = 1                       # 有借款记录 -> 虚拟变量置 1
print(f"[3] 借款聚合完成：{agg.shape[0]} 个公司-年组合")


# ============================ 第 4 步：左连接合并 ============================
# 以财务面板为主表，保证 59,241 行一行不少；未匹配到借款的公司-年，借款指标填 0
merged = fin.merge(agg, on=["证券代码", "year"], how="left")
indicator_cols = ["loan_count", "loan_amount_sum", "loan_amount_mean", "loan_has"]
merged[indicator_cols] = merged[indicator_cols].fillna(0)
merged["loan_count"] = merged["loan_count"].astype(int)
merged["loan_has"] = merged["loan_has"].astype(int)
print(f"[4] 合并完成：{merged.shape[0]} 行 × {merged.shape[1]} 列")
print(f"    有借款的公司-年：{int(merged['loan_has'].sum())} "
      f"({merged['loan_has'].mean()*100:.1f}%)")


# ============================ 第 5 步：保存 ============================
merged.to_csv(OUT_CSV, index=False, encoding="utf-8-sig")
try:
    merged.to_stata(OUT_DTA, write_index=False, version=118)
    print(f"[5] 已保存：{OUT_CSV} 和 {OUT_DTA}")
except Exception as e:
    print(f"[5] CSV 已保存：{OUT_CSV}；DTA 保存失败（{e}），可用 CSV 转 dta")

print("\n合并后前 5 行（关键列）：")
print(merged[["证券代码", "year", "Size", "Lev",
              "loan_count", "loan_amount_sum", "loan_has"]].head().to_string(index=False))
