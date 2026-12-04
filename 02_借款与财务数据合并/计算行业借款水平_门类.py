# -*- coding: utf-8 -*-
"""按行业门类(Industry)计算上市公司平均银行借款水平，用于柱状图。"""
import zipfile
import xml.etree.ElementTree as ET
import re
import pandas as pd

XLSX = r'C:\Users\dell\AppData\Local\Temp\baiduyunguanjia\onlinedit\cache\b90651e40fc1aef236c60917602661ef\上市公司向银行借款.xlsx'
DTA = r'D:\ProgramData\上市公司 控制变量_剔除金融剔除ST或PT已缩尾.dta'
NS = '{http://schemas.openxmlformats.org/spreadsheetml/2006/main}'

IND_NAME = {
    'A': '农、林、牧、渔业', 'B': '采矿业', 'C1': '制造业(农副/食品/纺织)',
    'C2': '制造业(石化/医药/橡胶)', 'C3': '制造业(金属/机械/电子)',
    'C4': '制造业(其他)', 'D': '电力热力燃气及水生产供应', 'E': '建筑业',
    'F': '批发和零售业', 'G': '交通运输仓储和邮政', 'H': '住宿和餐饮业',
    'I': '信息传输/软件信息技术服务', 'K': '房地产业', 'L': '租赁和商务服务业',
    'M': '科学研究和技术服务业', 'N': '水利环境公共设施管理', 'O': '居民服务修理',
    'P': '教育', 'Q': '卫生和社会工作', 'R': '文化体育娱乐业', 'S': '综合',
}

# --- dta: 证券代码 -> 行业门类 ---
ctrl = pd.read_stata(DTA, convert_categoricals=False)
code2ind = (ctrl[['证券代码', 'Industry']].dropna()
            .drop_duplicates('证券代码').set_index('证券代码')['Industry'].to_dict())

# --- xlsx: 流式提取 ---
z = zipfile.ZipFile(XLSX)
shared = []
with z.open('xl/sharedStrings.xml') as f:
    for event, elem in ET.iterparse(f, events=('end',)):
        if elem.tag == NS + 'si':
            shared.append(''.join(t.text or '' for t in elem.iter(NS + 't')))
            elem.clear()

from collections import defaultdict
firm_amt = defaultdict(float)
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
            val = shared[int(v.text)] if c.get('t') == 's' else v.text
            if col == 'B':
                code = str(val).strip().zfill(6) if val else ''
            else:
                try:
                    amt = float(val)
                except ValueError:
                    pass
        if code:
            firm_amt[code] += amt
        elem.clear()

recs = [{'code': c, 'ind': code2ind[c], 'amt': a}
        for c, a in firm_amt.items() if c in code2ind]
firm_df = pd.DataFrame(recs)
print('匹配公司数:', len(firm_df))

ind = (firm_df.groupby('ind')
       .agg(公司数=('code', 'nunique'), 平均借款亿元=('amt', lambda s: round(s.mean()/10000, 2)),
            中位借款亿元=('amt', lambda s: round(s.median()/10000, 2)),
            合计借款亿元=('amt', lambda s: round(s.sum()/10000, 2)))
       .reset_index())
ind['行业名称'] = ind['ind'].map(IND_NAME).fillna(ind['ind'])
ind = ind.sort_values('平均借款亿元', ascending=False)
print('\n行业门类描述统计:')
print(ind[['ind','行业名称','公司数','平均借款亿元','中位借款亿元']].to_string(index=False))

ind.to_csv(r'D:\金融大数据\行业门类借款水平.csv', index=False, encoding='utf-8-sig')
print('\n已保存 行业门类借款水平.csv')
