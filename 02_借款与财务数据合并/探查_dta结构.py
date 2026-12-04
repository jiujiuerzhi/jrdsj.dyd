# -*- coding: utf-8 -*-
"""解析 Stata 118 (dta) 文件，提取变量名和证券代码-行业映射。"""
import struct

P = r'D:\ProgramData\上市公司 控制变量_剔除金融剔除ST或PT已缩尾.dta'
with open(P, 'rb') as f:
    raw = f.read()

i0 = raw.index(b'<map>') + len(b'<map>')
i1 = raw.index(b'</map>', i0)
map_bytes = raw[i0:i1]
offs = struct.unpack('<14q', map_bytes[:112])
print('map offsets:', offs)

release = raw[raw.index(b'<release>')+9:raw.index(b'</release>')]
K_raw = raw[raw.index(b'<K>')+3:raw.index(b'</K>')]
N_raw = raw[raw.index(b'<N>')+3:raw.index(b'</N>')]
K = struct.unpack('<h', K_raw[:2])[0]
N = struct.unpack('<q', N_raw[:8])[0]
print('release:', release, 'K:', K, 'N:', N)

def between(tag):
    s = raw.index(('<%s>' % tag).encode()) + len(tag) + 2
    e = raw.index(('</%s>' % tag).encode(), s)
    return raw[s:e]

vtypes_raw = between('variable_types')
varnames_raw = between('varnames')

vtypes = list(struct.unpack('<%dh' % K, vtypes_raw[:K*2]))
varnames = []
for k in range(K):
    b = varnames_raw[k*129:(k+1)*129]
    varnames.append(b.split(b'\x00')[0].decode('utf-8', 'ignore'))
print('变量名:', varnames)
print('类型码:', vtypes)

# Stata 118 类型码: 32768+len=str(len); 负数/大数为数值
def width_of(t):
    if t >= 32768:
        return t - 32768
    return { -127:1, -126:2, -125:4, -124:4, -123:8,
             65409:1, 65410:2, 65411:4, 65412:4, 65413:8 }.get(t, None)

widths = [width_of(t) for t in vtypes]
print('各变量字节宽:', list(zip(varnames, widths)))
row_bytes = sum(w for w in widths if w)
print('每行字节数:', row_bytes)

d0 = raw.index(b'<data>') + len(b'<data>')
d1 = raw.index(b'</data>', d0)
data = raw[d0:d1]
print('data 段长度:', len(data), 'N*row_bytes =', N*row_bytes, '比值:', len(data)/(N*row_bytes) if row_bytes else 0)

# 打印前 3 行原始字节（按列切分）
pos = 0
for r in range(3):
    vals = []
    for k, w in enumerate(widths):
        if w is None:
            vals.append('?')
            continue
        b = data[pos:pos+w]
        pos += w
        if vtypes[k] >= 32768:
            vals.append(b.decode('utf-8','ignore').rstrip('\x00'))
        else:
            vals.append(b.hex())
    print('行', r+1, vals)
print('解析后 pos:', pos)
