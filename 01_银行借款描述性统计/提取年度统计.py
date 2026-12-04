# -*- coding: utf-8 -*-
"""流式提取 xlsx 关键列，按年份聚合成描述性统计。"""
import zipfile
import xml.etree.ElementTree as ET
import re
import collections
import json

P = r'C:\Users\dell\AppData\Local\Temp\baiduyunguanjia\onlinedit\cache\b90651e40fc1aef236c60917602661ef\上市公司向银行借款.xlsx'
NS = '{http://schemas.openxmlformats.org/spreadsheetml/2006/main}'
z = zipfile.ZipFile(P)

# 1) 流式读取 sharedStrings
shared = []
with z.open('xl/sharedStrings.xml') as f:
    for event, elem in ET.iterparse(f, events=('end',)):
        if elem.tag == NS + 'si':
            shared.append(''.join(t.text or '' for t in elem.iter(NS + 't')))
            elem.clear()
print('sharedStrings 总数:', len(shared))

# 表头映射
header = {}
need = {'B': '证券代码', 'C': '公告日期', 'R': '贷款金额上限/万元',
        'T': '最新贷款金额/万元', 'U': '累计贷款金额/万元'}
with z.open('xl/worksheets/sheet1.xml') as f:
    for event, elem in ET.iterparse(f, events=('end',)):
        if elem.tag == NS + 'row' and elem.get('r') == '1':
            for c in elem.iter(NS + 'c'):
                ref = c.get('r', '')
                m = re.match(r'([A-Z]+)\d+', ref)
                if not m:
                    continue
                col = m.group(1)
                v = c.find(NS + 'v')
                if v is not None and v.text is not None:
                    header[col] = shared[int(v.text)] if c.get('t') == 's' else v.text
            elem.clear()
            break
print('关键列表头:', {c: header.get(c) for c in need})

# 2) 流式提取数据行
by_year = collections.defaultdict(lambda: {
    'events': 0, 'firms': set(), 'amount': 0.0, 'amount_n': 0,
    'amount_missing': 0,
})
total_rows = 0
with z.open('xl/worksheets/sheet1.xml') as f:
    for event, elem in ET.iterparse(f, events=('end',)):
        if elem.tag != NS + 'row':
            continue
        if elem.get('r') == '1':
            elem.clear()
            continue
        rec = {}
        for c in elem.iter(NS + 'c'):
            m = re.match(r'([A-Z]+)\d+', c.get('r', ''))
            if not m:
                continue
            col = m.group(1)
            if col not in need:
                continue
            v = c.find(NS + 'v')
            if v is None or v.text is None:
                rec[col] = ''
            elif c.get('t') == 's':
                idx = int(v.text)
                rec[col] = shared[idx] if idx < len(shared) else ''
            else:
                rec[col] = v.text
        total_rows += 1
        date = rec.get('C', '')
        y = date[:4] if len(date) >= 4 else ''
        if y.isdigit():
            yr = by_year[y]
            yr['events'] += 1
            if rec.get('B'):
                yr['firms'].add(rec['B'])
            amt = rec.get('R', '')
            if amt:
                try:
                    yr['amount'] += float(amt)
                    yr['amount_n'] += 1
                except ValueError:
                    yr['amount_missing'] += 1
            else:
                yr['amount_missing'] += 1
        elem.clear()

print('数据行数:', total_rows)
print('年份数:', len(by_year))

# 3) 输出年度统计
result = []
for y in sorted(by_year):
    d = by_year[y]
    result.append({
        'year': y,
        'events': d['events'],
        'firms': len(d['firms']),
        'amount_wan': round(d['amount'], 2),
        'amount_yi': round(d['amount'] / 10000, 2),
        'amount_n': d['amount_n'],
        'amount_missing': d['amount_missing'],
    })
print('\n--- 年度统计 ---')
print(f"{'年份':<6}{'事件数':>8}{'公司数':>8}{'金额(亿元)':>14}{'有金额记录':>10}{'缺失金额':>10}")
for r in result:
    print(f"{r['year']:<6}{r['events']:>8}{r['firms']:>8}{r['amount_yi']:>14.2f}{r['amount_n']:>10}{r['amount_missing']:>10}")

with open(r'D:\金融大数据\年度统计.json', 'w', encoding='utf-8') as f:
    json.dump(result, f, ensure_ascii=False, indent=2)
print('\n已保存: D:\\金融大数据\\年度统计.json')
