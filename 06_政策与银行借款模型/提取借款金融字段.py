# -*- coding: utf-8 -*-
"""流式读取247MB借款明细xlsx，提取金融字段并聚合到公司-年层面。
用 openpyxl read_only 模式，避免 pandas 全量读入超时。
输出：借款金融变量_公司年.csv
"""
import openpyxl
import numpy as np
import pandas as pd
from collections import defaultdict

SRC = r'D:\上市公司向银行借款.xlsx'
OUT = r'D:\金融大数据\借款金融变量_公司年.csv'

wb = openpyxl.load_workbook(SRC, read_only=True, data_only=True)
ws = wb['Sheet1']

# 表头映射
hdr = [c.value for c in next(ws.iter_rows(min_row=1, max_row=1))]
idx = {name: i for i, name in enumerate(hdr)}
need = ['证券代码', '公告日期', '贷款金额上限/万元', '贷款期限/年', '续借期限/年',
        '贷款利率(%)', '基准利率(%)', '贷款浮动利率', '是否有抵押质押物',
        '是否银团', '贷款银行', '贷款类型编码']
print('列索引:', {k: idx.get(k) for k in need})

# 公司-年聚合容器
agg = defaultdict(lambda: {
    'n': 0, 'amt': [], 'term': [], 'rate': [], 'spread': [],
    'secured': 0, 'syndicate': 0, 'bank_n': [],
})
rows = 0
for r in ws.iter_rows(min_row=2, values_only=True):
    rows += 1
    code = r[idx['证券代码']]
    date = r[idx['公告日期']]
    if code is None or date is None:
        continue
    # 年份
    if hasattr(date, 'year'):
        yr = date.year
    else:
        s = str(date)
        if len(s) >= 4 and s[:4].isdigit():
            yr = int(s[:4])
        else:
            continue
    key = (int(float(code)), yr)
    a = agg[key]
    a['n'] += 1

    amt = r[idx['贷款金额上限/万元']]
    if amt is not None:
        try:
            a['amt'].append(float(amt))
        except (ValueError, TypeError):
            pass
    term = r[idx['贷款期限/年']]
    if term is not None:
        try:
            t = float(term)
            if 0 < t < 50:
                a['term'].append(t)
        except (ValueError, TypeError):
            pass
    rate = r[idx['贷款利率(%)']]
    base = r[idx['基准利率(%)']]
    if rate is not None:
        try:
            a['rate'].append(float(rate))
        except (ValueError, TypeError):
            pass
    if rate is not None and base is not None:
        try:
            a['spread'].append(float(rate) - float(base))
        except (ValueError, TypeError):
            pass
    sec = r[idx['是否有抵押质押物']]
    if sec is not None and str(sec).strip() not in ('0', '否', 'NaN', 'nan', ''):
        a['secured'] += 1
    syn = r[idx['是否银团']]
    if syn is not None and str(syn).strip() not in ('0', '否', 'NaN', 'nan', ''):
        a['syndicate'] += 1
    bn = r[idx['贷款银行']]
    if bn is not None:
        a['bank_n'].append(1)

    if rows % 50000 == 0:
        print(f'已读 {rows} 行...')

wb.close()
print(f'共读 {rows} 行，公司-年观测 {len(agg)} 个')

# 构造DataFrame
records = []
for (code, yr), a in agg.items():
    rec = {'stkcd': code, 'year': yr,
           'loan_n': a['n'],
           'loan_amt_sum': np.sum(a['amt']) if a['amt'] else np.nan,
           'loan_term_mean': np.mean(a['term']) if a['term'] else np.nan,
           'loan_rate_mean': np.mean(a['rate']) if a['rate'] else np.nan,
           'loan_spread_mean': np.mean(a['spread']) if a['spread'] else np.nan,
           'loan_secured_ratio': a['secured'] / a['n'],
           'loan_syndicate_ratio': a['syndicate'] / a['n'],
           'loan_bank_n': len(a['bank_n'])}
    records.append(rec)
out = pd.DataFrame(records)
out.to_csv(OUT, index=False, encoding='utf-8-sig')
print('已输出:', OUT, out.shape)
print('\n金融变量覆盖率:')
for c in ['loan_term_mean', 'loan_rate_mean', 'loan_spread_mean', 'loan_secured_ratio', 'loan_syndicate_ratio']:
    print(f'  {c:22s} 非空 {out[c].notna().sum():6d} ({out[c].notna().mean()*100:5.1f}%)')
print('\n示例:')
print(out.head(10).to_string(index=False))
