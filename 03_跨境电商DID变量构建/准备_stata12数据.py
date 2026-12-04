# -*- coding: utf-8 -*-
"""
为 Stata 12 准备数据：
- Stata 12 读不了 release 118 的 dta，且不支持中文变量名。
- 方案：导出 GBK 编码 CSV，列名全部改为英文，城市值保留中文（GBK 下可匹配）。
"""
import re
import pandas as pd

DTA = r'D:\ProgramData\上市公司 控制变量_剔除金融剔除ST或PT已缩尾.dta'
FIRM_CSV = r'D:\金融大数据\财务面板_stata12.csv'
PILOT_CSV = r'D:\金融大数据\试点城市_stata12.csv'

# ---------- 1. 财务面板 ----------
df = pd.read_stata(DTA, convert_categoricals=False)
rename = {
    '证券代码': 'stkcdstr', '行业代码': 'indcd', '省份': 'province',
    '所属城市': 'city', '企业区域': 'region', '管制行业': 'regind',
    'Industry': 'industry', '知行数据分析': 'note',
    '是否发生ST或ST或PT': 'stflag',
}
df = df.rename(columns=rename)
# 去掉无意义的广告长文本列
df = df.drop(columns=['note'], errors='ignore')
# 列名兜底：确保全为 ASCII
bad = [c for c in df.columns if not c.isascii()]
print('剩余非 ASCII 列名:', bad)
df.to_csv(FIRM_CSV, index=False, encoding='gbk')
print('财务面板 CSV 已生成:', FIRM_CSV, df.shape)
print('列名:', list(df.columns))

# ---------- 2. 试点城市表 ----------
TXT = r'D:\金融大数据\试验地点.txt'
text = open(TXT, encoding='utf-8').read()
lines = [l.strip() for l in text.splitlines() if l.strip()]
batches, cur_label, cur_body = [], None, ''
for line in lines:
    m = re.match(r'(第[一二三四五六七八九十]+批)', line)
    if m:
        if cur_label:
            batches.append((cur_label, cur_body))
        cur_label = m.group(1)
        cur_body = line[len(m.group(1)):]
    else:
        cur_body += ' ' + line
if cur_label:
    batches.append((cur_label, cur_body))

cn2num = {'一':1,'二':2,'三':3,'四':4,'五':5,'六':6,'七':7,'八':8,'九':9,'十':10}
records = []
for label, body in batches:
    dm = re.search(r'(\d{4})年(\d{1,2})月(\d{1,2})日', body)
    if not dm:
        continue
    year, month = int(dm.group(1)), int(dm.group(2))
    eff = year if month <= 6 else year + 1
    bn = cn2num.get(label[1], 0)
    seg = body[dm.end():]
    m2 = re.search(r'(?:同意|决定)，?(?:在|设立|同意在)(.*)', seg)
    core = m2.group(1) if m2 else seg
    core = re.split(r'等\d+|这\d+|设立跨境|设第|跨境电子商务综合试验区', core)[0]
    paren = re.findall(r'[（(]([^）)]+)[）)]', body)
    cities = [p.strip() for p in paren] if paren else [c.strip() for c in re.split(r'[、,，]', core) if c.strip()]
    for c in cities:
        c = c.strip()
        if not c or '海南全岛' in c:
            continue
        if not re.search(r'(市|地区|自治州|自治县|盟|新区)$', c):
            c += '市'
        records.append((c, bn, eff))

pilot = pd.DataFrame(records, columns=['city', 'batch', 'eff_year']).drop_duplicates('city').reset_index(drop=True)
pilot.to_csv(PILOT_CSV, index=False, encoding='gbk')
print('试点城市 CSV 已生成:', PILOT_CSV, pilot.shape)
print('前5行:')
print(pilot.head().to_string(index=False))
