# -*- coding: utf-8 -*-
"""
解析 试验地点.txt，生成「城市 -> 政策生效年份」映射。
规则：上半年(1-6月)生效年=当年；下半年(7-12月)生效年=下一年。
并验证与 DTA 的「所属城市」字段匹配情况。
"""
import re
import pandas as pd

TXT = r'D:\金融大数据\试验地点.txt'
DTA = r'D:\ProgramData\上市公司 控制变量_剔除金融剔除ST或PT已缩尾.dta'

text = open(TXT, encoding='utf-8').read()

# 按批次切分：每行通常以「第X批」开头，第八批日期在下一行
batches = []
lines = [l.strip() for l in text.splitlines() if l.strip()]
cur_label, cur_body = None, ''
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

print('识别批次:', [b[0] for b in batches])

city_year = {}   # 城市名 -> 生效年份
detail = []

for label, body in batches:
    # 提取日期
    dm = re.search(r'(\d{4})年(\d{1,2})月(\d{1,2})日', body)
    if not dm:
        print('!! 未找到日期:', label, body[:60])
        continue
    year, month, day = int(dm.group(1)), int(dm.group(2)), int(dm.group(3))
    eff = year if month <= 6 else year + 1

    # 提取城市列表：取「在」之后、到「等N个」/「这N个」/「设立」之前
    seg = body[dm.end():]
    # 去掉引导语
    m2 = re.search(r'(?:同意|决定)，?(?:在|设立|同意在)(.*)', seg)
    core = m2.group(1) if m2 else seg
    # 截到「等N个」「这N个」「设立跨境」「设第」
    core = re.split(r'等\d+|这\d+|设立跨境|设第|跨境电子商务综合试验区', core)[0]
    # 第一批括号里的杭州
    paren = re.findall(r'[（(]([^）)]+)[）)]', body)
    if paren:
        cities = [p.strip() for p in paren]
    else:
        cities = [c.strip() for c in re.split(r'[、,，]', core) if c.strip()]

    # 规范化城市名
    norm = []
    for c in cities:
        c = c.strip()
        if not c or '海南全岛' in c:
            continue
        # 已有行政后缀则保留，否则补「市」
        if not re.search(r'(市|地区|自治州|自治县|盟|新区)$', c):
            c = c + '市'
        norm.append(c)

    for c in norm:
        city_year[c] = eff
    detail.append((label, f'{year}-{month:02d}-{day:02d}', eff, norm))
    print(f'{label}: 日期 {year}-{month:02d}-{day:02d} | 生效 {eff} | 城市数 {len(norm)}')
    print('   ', '、'.join(norm))

print('\n去重后城市总数:', len(city_year))

# 验证与 DTA 匹配
dta = pd.read_stata(DTA, convert_categoricals=False, columns=['year', '所属城市'])
dta_cities = set(dta['所属城市'].dropna().astype(str).unique())
pilot_cities = set(city_year.keys())
matched = pilot_cities & dta_cities
unmatched = pilot_cities - dta_cities
print('\nDTA 城市数:', len(dta_cities))
print('试点城市能在 DTA 中匹配到:', len(matched))
print('试点城市未在 DTA 中出现:', len(unmatched))
print('未匹配清单:', sorted(unmatched))

# 保存映射供 do 文件使用
out = pd.DataFrame(sorted(city_year.items(), key=lambda x: (x[1], x[0])), columns=['city', 'eff_year'])
out.to_csv(r'D:\金融大数据\试点城市_生效年份.csv', index=False, encoding='utf-8-sig')
print('\n已保存: 试点城市_生效年份.csv')
