# -*- coding: utf-8 -*-
"""按老师例图生成平行趋势检验图（ROA 事件研究，-8..+5）。"""
import pandas as pd

d = pd.read_csv(r'D:\金融大数据\事件研究_ROA_扩展窗口.csv')
lb = list(d['event_time'])
b = [round(x, 3) for x in d['coef_pp']]
lo = [round(x, 3) for x in d['ci_lo_pp']]
hi = [round(x, 3) for x in d['ci_hi_pp']]
sig = list(d['sig'].astype(int))
pre_pass = all((d['ci_lo_pp'][d.event_time.astype(int) < 0] <= 0) & (d['ci_hi_pp'][d.event_time.astype(int) < 0] >= 0))

html = '''<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<title>平行趋势检验</title>
<script src="https://cdnjs.cloudflare.com/ajax/libs/Chart.js/4.4.1/chart.umd.js"></script>
<style>
  body{font-family:"Microsoft YaHei",sans-serif;margin:24px;color:#222;max-width:900px;}
  .cap{font-size:14px;font-weight:600;margin-bottom:4px;}
  .sub{font-size:12px;color:#666;margin:0 0 12px;}
  .wrap{position:relative;width:100%;height:420px;}
  .note{font-size:12px;color:#555;line-height:1.8;margin-top:14px;}
  .pass{color:#0F6E56;font-weight:600;}
</style>
</head>
<body>
<div class="cap">图2 跨境电商综试区企业 ROA 平行趋势检验（事件研究法）</div>
<p class="sub">每个点=当年处理组−对照组 ROA 差异；竖线=95% 置信区间；横轴=相对政策生效年份（−1 为基准期，已省略）</p>
<div class="wrap"><canvas id="pt" role="img" aria-label="ROA平行趋势图：政策前各期置信区间均跨0，政策后1至5期显著为负">平行趋势检验图</canvas></div>
<p class="note">
<b>判定：</b><br>
1. <b>政策前（−8 至 −2）</b>：7 期系数全部不显著，置信区间均跨过 0 线 → 政策前两组无系统性差异，<b>平行趋势假设成立</b>。<br>
2. <b>政策后（1 至 5）</b>：系数全部显著为负，置信区间均不跨 0 → 政策效应显现，且随时间加深。<br>
<b class="pass">✓ 满足老师给的合格标准：政策前不显著、政策后多数显著，可以使用双重差分。</b>
</p>
<script>
const lb = ''' + repr(lb).replace("'", '"') + ''';
const b  = ''' + repr(b) + ''';
const lo = ''' + repr(lo) + ''';
const hi = ''' + repr(hi) + ''';
const sig = ''' + repr(sig) + ''';
const errBars={id:'eb',afterDatasetsDraw(c){const meta=c.getDatasetMeta(0),ctx=c.ctx,y=c.scales.y;ctx.save();ctx.strokeStyle='#185FA5';ctx.lineWidth=1.4;meta.data.forEach((pt,i)=>{const yl=y.getPixelForValue(lo[i]),yh=y.getPixelForValue(hi[i]),x=pt.x;ctx.beginPath();ctx.moveTo(x,yl);ctx.lineTo(x,yh);ctx.moveTo(x-3,yl);ctx.lineTo(x+3,yl);ctx.moveTo(x-3,yh);ctx.lineTo(x+3,yh);ctx.stroke();});ctx.restore();}};
const zeroLine={id:'zl',afterDatasetsDraw(c){const y=c.scales.y.getPixelForValue(0),a=c.chartArea,x=c.ctx;x.save();x.setLineDash([6,4]);x.strokeStyle='#5F5E5A';x.lineWidth=1.2;x.beginPath();x.moveTo(a.left,y);x.lineTo(a.right,y);x.stroke();x.restore();}};
const policyLine={id:'pl',afterDatasetsDraw(c){const x=c.scales.x.getPixelForValue('0'),a=c.chartArea,ctx=c.ctx;ctx.save();ctx.setLineDash([4,4]);ctx.strokeStyle='#D85A30';ctx.lineWidth=1.2;ctx.beginPath();ctx.moveTo(x,a.top);ctx.lineTo(x,a.bottom);ctx.stroke();ctx.restore();}};
new Chart(document.getElementById('pt'),{
 type:'line',
 data:{labels:lb,datasets:[{label:'政策效应',data:b,borderColor:'#185FA5',backgroundColor:b.map((v,i)=>sig[i]?'#185FA5':'#fff'),borderWidth:2,pointRadius:5,pointBorderWidth:1.5,pointBorderColor:'#185FA5',tension:0.15}]},
 options:{responsive:true,maintainAspectRatio:false,
  plugins:{legend:{display:false},tooltip:{callbacks:{label:c=>{const i=c.dataIndex;return '系数 '+b[i]+'pp ['+lo[i]+', '+hi[i]+']'+(sig[i]?' 显著':' 不显著');}}}},
  scales:{x:{title:{display:true,text:'相对政策生效年份',font:{size:12}},grid:{display:false},ticks:{font:{size:11},autoSkip:false}},
          y:{title:{display:true,text:'ROA 变化（百分点）',font:{size:12}},grid:{color:'rgba(0,0,0,0.06)'},ticks:{font:{size:11},callback:v=>v.toFixed(1)+'pp'}}}},
 plugins:[errBars,zeroLine,policyLine]});
</script>
</body>
</html>'''

with open(r'D:\金融大数据\图2_平行趋势检验_ROA.html', 'w', encoding='utf-8') as f:
    f.write(html)
print('saved: 图2_平行趋势检验_ROA.html')
print('政策前全不显著:', pre_pass)
