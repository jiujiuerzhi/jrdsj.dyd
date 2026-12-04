# -*- coding: utf-8 -*-
"""检查公告日期的年月分布，确认数据截止时间与异常值。"""
import zipfile
import xml.etree.ElementTree as ET
import re
import collections

P = r'C:\Users\dell\AppData\Local\Temp\baiduyunguanjia\onlinedit\cache\b90651e40fc1aef236c60917602661ef\上市公司向银行借款.xlsx'
NS = '{http://schemas.openxmlformats.org/spreadsheetml/2006/main}'
z = zipfile.ZipFile(P)

shared = []
with z.open('xl/sharedStrings.xml') as f:
    for event, elem in ET.iterparse(f, events=('end',)):
        if elem.tag == NS + 'si':
            shared.append(''.join(t.text or '' for t in elem.iter(NS + 't')))
            elem.clear()

ym = collections.Counter()
odd = []
with z.open('xl/worksheets/sheet1.xml') as f:
    for event, elem in ET.iterparse(f, events=('end',)):
        if elem.tag != NS + 'row' or elem.get('r') == '1':
            if elem.tag == NS + 'row':
                elem.clear()
            continue
        for c in elem.iter(NS + 'c'):
            if re.match(r'C\d+$', c.get('r', '')):
                v = c.find(NS + 'v')
                if v is None or v.text is None:
                    date = ''
                elif c.get('t') == 's':
                    date = shared[int(v.text)]
                else:
                    date = v.text
                if len(date) >= 7 and date[:4].isdigit():
                    ym[date[:7]] += 1
                else:
                    odd.append(date[:30])
                break
        elem.clear()

print('--- 2024-2025 月度分布 ---')
for k in sorted(ym):
    if k >= '2024-01':
        print(f'  {k}: {ym[k]}')

print('\n--- 异常日期样本(前20) ---')
for x in odd[:20]:
    print(' ', repr(x))
print('异常日期总数:', len(odd))
print('\n最早月份:', min(ym), '最晚月份:', max(ym))
