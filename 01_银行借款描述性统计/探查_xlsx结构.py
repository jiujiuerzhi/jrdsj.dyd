# -*- coding: utf-8 -*-
"""流式探查大型 xlsx 的表头与前几行，避免整表载入内存。"""
import zipfile
import re

P = r'C:\Users\dell\AppData\Local\Temp\baiduyunguanjia\onlinedit\cache\b90651e40fc1aef236c60917602661ef\上市公司向银行借款.xlsx'

z = zipfile.ZipFile(P)

# 1) 流式读取 sharedStrings 的前 800 条（表头 + 前几行足够）
shared = []
with z.open('xl/sharedStrings.xml') as f:
    buf = ''
    for chunk in iter(lambda: f.read(1 << 20), b''):
        buf += chunk.decode('utf-8', 'ignore')
        for m in re.finditer(r'<si\b[^>]*>(.*?)</si>', buf, re.S):
            parts = re.findall(r'<t[^>]*>(.*?)</t>', m.group(1), re.S)
            val = ''.join(parts)
            val = (val.replace('&amp;', '&').replace('&lt;', '<')
                      .replace('&gt;', '>').replace('&#10;', '\n'))
            shared.append(val)
        # 只保留最后一个 </si> 之后的未闭合残片
        last = buf.rfind('</si>')
        buf = buf[last + 5:] if last >= 0 else buf
        if len(shared) >= 800:
            break
print('已读取 sharedStrings 条数:', len(shared))
print('--- 前 60 条 sharedStrings ---')
for i, s in enumerate(shared[:60]):
    print(f'  [{i}] {s}')

# 2) 流式读取 sheet1 前 6 行
rows = []
with z.open('xl/worksheets/sheet1.xml') as f:
    data = f.read(2 << 20).decode('utf-8', 'ignore')

def unescape(s):
    return (s.replace('&amp;', '&').replace('&lt;', '<')
             .replace('&gt;', '>').replace('&#10;', '\n'))

for m in re.finditer(r'<row\b([^>]*)>(.*?)</row>', data, re.S):
    attrs, body = m.group(1), m.group(2)
    rn_m = re.search(r'\br="(\d+)"', attrs)
    if not rn_m:
        continue
    rn = int(rn_m.group(1))
    if rn > 6:
        break
    cells = {}
    for cm in re.finditer(r'<c\b([^>]*)>(.*?)</c>', body, re.S):
        cattrs, inner = cm.group(1), cm.group(2)
        col_m = re.search(r'\br="([A-Z]+)\d+"', cattrs)
        if not col_m:
            continue
        col = col_m.group(1)
        is_s = re.search(r'\bt="s"', cattrs) is not None
        vm = re.search(r'<v>(.*?)</v>', inner, re.S)
        if not vm:
            cells[col] = ''
            continue
        v = vm.group(1)
        if is_s:
            idx = int(v)
            cells[col] = unescape(shared[idx]) if idx < len(shared) else f'<ss#{idx}>'
        else:
            cells[col] = v if not is_s else unescape(v)
    rows.append((rn, cells))

for rn, cells in rows:
    print(f'--- 第 {rn} 行 ({len(cells)} 列) ---')
    for col in sorted(cells, key=lambda c: (len(c), c)):
        print(f'  {col}: {cells[col]}')
