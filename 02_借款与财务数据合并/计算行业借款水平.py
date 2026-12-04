# -*- coding: utf-8 -*-
"""合并借款 xlsx 与控制变量 dta，计算不同行业上市公司的平均银行借款水平。"""
import zipfile
import xml.etree.ElementTree as ET
import re
import pandas as pd
import json

XLSX = r'C:\Users\dell\AppData\Local\Temp\baiduyunguanjia\onlinedit\cache\b90651e40fc1aef236c60917602661ef\上市公司向银行借款.xlsx'
DTA = r'D:\ProgramData\上市公司 控制变量_剔除金融剔除ST或PT已缩尾.dta'
NS = '{http://schemas.openxmlformats.org/spreadsheetml/2006/main}'

# --- 1) dta: 证券代码 -> 行业 ---
ctrl = pd.read_stata(DTA, convert_categoricals=False)
code2industry = (ctrl[['证券代码', '行业代码']].dropna()
                 .drop_duplicates('证券代码').set_index('证券代码')['行业代码'].to_dict())
print('dta 公司数:', len(code2industry))

# --- 2) xlsx: 流式提取 证券代码(B) + 金额上限(R) ---
z = zipfile.ZipFile(XLSX)
shared = []
with z.open('xl/sharedStrings.xml') as f:
    for event, elem in ET.iterparse(f, events=('end',)):
        if elem.tag == NS + 'si':
            shared.append(''.join(t.text or '' for t in elem.iter(NS + 't')))
            elem.clear()
print('sharedStrings:', len(shared))

from collections import defaultdict
firm_amt = defaultdict(float)     # 每家公司借款金额上限合计（万元）
firm_events = defaultdict(int)    # 借款事件数
rows = 0
with z.open('xl/worksheets/sheet1.xml') as f:
    for event, elem in ET.iterparse(f, events=('end',)):
        if elem.tag != NS + 'row' or elem.get('r') == '1':
            if elem.tag == NS + 'row':
                elem.clear()
            continue
        code, amt = '', 0.0
        for c in elem.iter(NS + 'c'):
            m = re.match(r'([A-Z]+)\d+', c.get('r', ''))
            if not m:
                continue
            col = m.group(1)
            if col not in ('B', 'R'):
                continue
            v = c.find(NS + 'v')
            if v is None or v.text is None:
                continue
            if c.get('t') == 's':
                idx = int(v.text)
                val = shared[idx] if idx < len(shared) else ''
            else:
                val = v.text
            if col == 'B':
                code = str(val).strip().zfill(6) if val else ''
            else:
                try:
                    amt = float(val)
                except ValueError:
                    amt = 0.0
        rows += 1
        if code:
            firm_amt[code] += amt
            firm_events[code] += 1
        elem.clear()
print('xlsx 数据行:', rows, '借款公司数:', len(firm_amt))

# --- 3) 合并 ---
recs = []
matched = 0
for code, amt in firm_amt.items():
    ind = code2industry.get(code)
    if ind:
        matched += 1
        recs.append({'证券代码': code, '行业代码': ind,
                     '借款金额万元': amt, '事件数': firm_events[code]})
print('匹配到行业的公司数:', matched, '匹配率:', round(matched/len(firm_amt)*100, 1), '%')

firm_df = pd.DataFrame(recs)

# 行业层面的描述统计：每家公司在样本期借款金额合计 -> 按行业取平均
industry = (firm_df.groupby('行业代码')
            .agg(公司数=('证券代码', 'nunique'),
                 平均借款万元=('借款金额万元', 'mean'),
                 中位借款万元=('借款金额万元', 'median'),
                 合计借款万元=('借款金额万元', 'sum'))
            .reset_index())
industry['平均借款亿元'] = (industry['平均借款万元'] / 10000).round(2)
industry = industry.sort_values('平均借款亿元', ascending=False)
print('\n行业数:', len(industry))
print(industry.head(30).to_string())

industry.to_csv(r'D:\金融大数据\行业借款水平.csv', index=False, encoding='utf-8-sig')
print('\n已保存 行业借款水平.csv')
