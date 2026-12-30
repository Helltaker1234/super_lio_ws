#!/usr/bin/env python3
import csv, html, json, re
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.ticker import MaxNLocator

ROOT=Path(__file__).resolve().parent
keys=['fast_livo_no_camera','super_lio']
names=['FAST-LIVO (camera off)','Super-LIO']
colors=['#2871B7','#E37A2D']
meta=json.loads((ROOT/'metadata.json').read_text())
all_data=[];summaries=[]
for key,name in zip(keys,names):
 folder=ROOT/key
 rows=list(csv.DictReader((folder/'samples.csv').open()))
 fields=rows[0].keys()
 d={k:np.array([float(row[k]) if row[k] not in ('','None') else np.nan for row in rows]) for k in fields}
 r=json.loads((folder/'result.json').read_text())
 mask=np.isfinite(d['bag_s']) & (d['bag_s']>=10)&(d['bag_s']<=310)
 def at(field,t):
  valid=np.isfinite(d['bag_s']) & np.isfinite(d[field])
  return float(np.interp(t,d['bag_s'][valid],d[field][valid]))
 wall=at('wall_s',310)-at('wall_s',10)
 cpu=at('cpu_s',310)-at('cpu_s',10)
 odom=at('odom_count',310)-at('odom_count',10)
 lidar=at('lidar_count',310)-at('lidar_count',10)
 s={'backend':key,'name':name,'cpu_mean_pct':cpu/wall*100,'cpu_p95_pct':float(np.percentile(d['cpu_pct'][mask],95)),'cpu_peak_pct':float(np.max(d['cpu_pct'][mask])),'rss_mean_mib':float(np.mean(d['rss_mib'][mask])),'rss_peak_mib':float(np.max(d['rss_mib'])),'cpu_core_ms_per_odom':cpu/odom*1000,'cpu_core_ms_per_input':cpu/lidar*1000,'steady_cpu_seconds':cpu,'steady_wall_seconds':wall,'steady_odom_hz':odom/wall,'steady_input_hz':lidar/wall,'steady_odom_outputs':odom,'total_cpu_seconds':r['total_cpu_s'],'total_odom':r['received_odom'],'total_lidar':r['received_lidar'],'invalid_odom':r['invalid_odom'],'max_odom_gap_ms':r['max_odom_arrival_gap_s']*1000,'system_cpu_mean_pct':float(np.mean(d['system_cpu_pct'][mask])),'cpu_clock_mean_mhz':float(np.mean(d['cpu_freq_mhz'][mask])),'cpu_temp_mean_c':float(np.mean(d['cpu_temp_c'][mask])),'cpu_temp_peak_c':float(np.max(d['cpu_temp_c'][mask])),'threads_peak':float(np.max(d['threads']))}
 summaries.append(s);all_data.append(d)
a,b=summaries
change={k:(b[k]/a[k]-1)*100 for k in ['cpu_mean_pct','rss_mean_mib','rss_peak_mib','cpu_core_ms_per_odom']}
(ROOT/'summary.json').write_text(json.dumps({'metadata':meta,'results':summaries,'super_vs_fast_change_pct':change},indent=2)+'\n')
with (ROOT/'summary.csv').open('w') as f:
 w=csv.DictWriter(f,fieldnames=list(a));w.writeheader();w.writerows(summaries)
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'axes.spines.top':False,'axes.spines.right':False,'axes.titleweight':'bold','axes.labelcolor':'#394553','text.color':'#172738','axes.edgecolor':'#A6AFB8','grid.color':'#DCE3E9','grid.alpha':.7,'savefig.facecolor':'white'})
fig,axs=plt.subplots(2,2,figsize=(13.5,8.2),layout='constrained')
for d,name,col in zip(all_data,names,colors):
 mask=(d['bag_s']>=0)&(d['bag_s']<=312)
 t=d['bag_s'][mask];c=d['cpu_pct'][mask];mem=d['rss_mib'][mask]
 axs[0,0].plot(t,c,color=col,alpha=.24,lw=.8)
 if len(c)>=5:axs[0,0].plot(t[2:-2],np.convolve(c,np.ones(5)/5,mode='valid'),color=col,lw=1.8,label=name)
 axs[0,1].plot(t,mem,color=col,lw=1.8,label=name)
for ax in axs[0]:
 ax.set_xlim(0,312);ax.set_xlabel('Bag time (s)');ax.grid(True,axis='y');ax.set_axisbelow(True)
axs[0,0].set_title('CPU usage over the full replay');axs[0,0].set_ylabel('Process CPU (%) | 100% = one core');axs[0,0].set_ylim(bottom=0);axs[0,0].legend(frameon=False,fontsize=9)
axs[0,1].set_title('Resident process memory');axs[0,1].set_ylabel('RSS (MiB)');axs[0,1].set_ylim(bottom=0);axs[0,1].legend(frameon=False,fontsize=9)
for ax,field,title,ylabel in [(axs[1,0],'cpu_mean_pct','Mean CPU: steady interval 10–310 s','CPU (%)'),(axs[1,1],'cpu_core_ms_per_odom','CPU work per odometry output','Core-ms / output (not latency)')]:
 vals=[s[field] for s in summaries]
 bars=ax.bar([0,1],vals,color=colors,width=.52)
 ax.set_xticks([0,1],['FAST-LIVO\n(camera off)','Super-LIO']);ax.set_title(title);ax.set_ylabel(ylabel);ax.grid(True,axis='y');ax.set_axisbelow(True);ax.set_ylim(0,max(vals)*1.25)
 for rect,v in zip(bars,vals):ax.text(rect.get_x()+rect.get_width()/2,v+max(vals)*.025,f'{v:.2f}',ha='center',weight='bold')
fig.suptitle('FAST-LIVO vs Super-LIO | Measured on Jetson Orin Nano, 15 W',fontsize=16,weight='bold')
fig.supxlabel('Same 311.886 s sensor bag at 1× · one replay/backend · process CPU and RSS · Salon/RViz excluded\nCPU trace: faint = 1 s samples, solid = 5-sample moving mean. Current configurations; not a FLOP or accuracy comparison.',fontsize=9,color='#566273')
for ext in ['png','pdf','svg']:fig.savefig(ROOT/f'comparison.{ext}',dpi=200)
plt.close(fig)
metrics=[('Mean CPU (%)','cpu_mean_pct',1),('P95 CPU (%)','cpu_p95_pct',1),('Mean RSS (MiB)','rss_mean_mib',1),('Peak RSS (MiB)','rss_peak_mib',1),('CPU work / output (core-ms)','cpu_core_ms_per_odom',2),('Steady odometry rate (Hz)','steady_odom_hz',2),('Total odometry outputs','total_odom',0),('Input LiDAR scans','total_lidar',0)]
cell_text=[]
for label,k,digits in metrics:
 vals=[f'{s[k]:,.{digits}f}' for s in summaries]
 delta=f'{(b[k]/a[k]-1)*100:+.1f}%' if a[k] else '—'
 cell_text.append([label,*vals,delta])
fig,ax=plt.subplots(figsize=(12,4.8));ax.axis('off')
table=ax.table(cellText=cell_text,colLabels=['Metric','FAST-LIVO (camera off)','Super-LIO','Super vs FAST'],cellLoc='center',loc='center',colWidths=[.37,.24,.19,.20])
table.auto_set_font_size(False);table.set_fontsize(10);table.scale(1,1.85)
for (row,col),cell in table.get_celld().items():
 cell.set_edgecolor('#D8E0E7')
 if row==0:cell.set_facecolor('#203A53');cell.get_text().set_color('white');cell.get_text().set_weight('bold')
 else:cell.set_facecolor('#F2F6FA' if row%2 else 'white')
 if col==0 and row:cell.get_text().set_ha('left')
ax.set_title('Resource comparison | same bag, 1× playback',pad=14,fontsize=15,weight='bold')
fig.text(.5,.025,'Steady metrics: bag 10–310 s. Peak RSS / counts: entire replay. 100% CPU = one core. One run/backend.',ha='center',fontsize=9,color='#566273')
fig.tight_layout(rect=[0,.04,1,1]);fig.savefig(ROOT/'table.png',dpi=200);fig.savefig(ROOT/'table.pdf');plt.close(fig)
rows_md=['| 항목 | FAST-LIVO 카메라 OFF | Super-LIO | Super / FAST 변화 |','|---|---:|---:|---:|']
labels=['평균 CPU (코어 1개=100%)','CPU P95 (1초 샘플)','평균 RSS 메모리 (MiB)','최대 RSS 메모리 (MiB)','odom 1개당 CPU 작업량 (core-ms)','안정 구간 odom 출력률 (Hz)','전체 odom 출력 개수','수신 LiDAR 스캔 개수']
for label,row in zip(labels,cell_text):rows_md.append('| '+' | '.join([label,*row[1:]])+' |')
table_md='\n'.join(rows_md)
cpu_reduction=-change['cpu_mean_pct'];mem_reduction=-change['rss_mean_mib']
word=lambda pct:'감소' if pct>=0 else '증가'
report=f'''# FAST-LIVO 카메라 OFF vs Super-LIO 실측 비교

실험일: 2026-11-10. 현재 설치된 프로그램과 설정으로 같은 rosbag을 각각 전체 1회 재생한 결과입니다. 두 프로그램의 내장 단계별 타이머를 켰고, FAST-LIVO는 프레임별 타이밍 로그를, Super-LIO는 종료 시 집계값을 기록합니다. 로그/타이머의 작은 측정 오버헤드가 프로세스 CPU에 포함됩니다.

**Super-LIO의 평균 CPU 사용량은 FAST-LIVO 카메라 OFF 대비 {abs(cpu_reduction):.1f}% {word(cpu_reduction)}, 평균 RSS 메모리는 {abs(mem_reduction):.1f}% {word(mem_reduction)}했습니다.**

{table_md}

![실측 그래프](comparison.png)

## 측정 조건

- 장비: Jetson Orin Nano, RAM {meta['physical_memory_bytes']/2**30:.2f} GiB, 활성 논리 CPU {meta['logical_cpus']}개, `nvpmodel` 15W 모드. 전력 모드나 CPU 클럭 설정을 바꾸지 않았습니다.
- rosbag: `{meta['bag']}`, 길이 {meta['bag_duration_s']:.3f}초, LiDAR 3,118개. `/livox/lidar`, `/livox/imu`만 1배속으로 재생했습니다.
- 실행 순서: Super-LIO → FAST-LIVO, 각 1회. 동시에 실행하지 않았습니다. ROS 도메인 72에서 실제 로봇 토픽과 분리했습니다.
- FAST-LIVO는 `rough_260623.yaml`, `common.img_en=0`, `use_sim_time=true`; Super-LIO는 `salon_260811.yaml`을 사용했습니다. 이미지 입력·Salon·DINO·costmap·RViz·외부 점군 변환기는 실행하지 않았습니다.
- 실제 odometry 실행 프로세스 PID의 모든 스레드를 합산한 CPU 시간/사용률과 RSS를 1초 간격으로 측정했습니다. bag player와 측정 스크립트의 자원 사용량은 프로세스 수치에서 제외했습니다.
- 시작 초기화를 제외한 **bag 10–310초**의 같은 구간으로 평균 CPU와 odom 출력률을 비교했습니다. 누적 CPU/시간/개수의 경계값을 선형 보간했습니다. P95와 평균 메모리는 그 구간의 1초 샘플 기준입니다. 최대 RSS와 전체 개수는 전체 재생 기준입니다. 최대 RSS는 1초 샘플에서 관측한 최대값입니다.

## 주요 설정 차이

| 설정 | FAST-LIVO 카메라 OFF | Super-LIO |
|---|---|---|
| LiDAR / IMU | `/livox/lidar`, `/livox/imu` | 동일 |
| blind / 포인트 간격 / 다운샘플 크기 | 0.8m / 3 / 0.1m | 동일 |
| LiDAR→IMU 외부 보정 | 기존 rough_260623 설정 | 동일 |
| 최대 solver 반복 | 5 | 4 |
| 최대 입력 거리 | 해당 YAML에 별도 상한 없음 | 60m |
| 지도 관리 | sliding map, half_map_size=80 | hash_capacity=2,000,000 |
| 처리 타이머 | 1,000Hz | 500Hz |
| 지도 voxel 설정 | 0.5m, 다층 voxel map | 0.5m, OctVoxMap |

구체적인 전체 설정과 실행 인자는 실행 폴더의 YAML과 `result.json`에 저장했습니다.

## 해석

- CPU 100%는 코어 하나를 모두 쓰는 수준입니다. 이 장비의 활성 코어 6개를 모두 쓰면 약 600%입니다.
- `core-ms/output`은 모든 스레드가 소비한 CPU 시간의 합을 odom 출력 개수로 나눈 값입니다. 예를 들어 30 core-ms는 스레드 CPU 작업 합계가 30ms라는 뜻으로, **단일 스캔 처리 지연 시간이나 최대 처리 속도가 아닙니다.**
- 1배속으로 입력을 제한했으므로 약 10Hz라는 출력률만으로 어느 쪽의 최대 처리 성능이 몇 배인지 판단할 수 없습니다. CPU/메모리 절감량으로 읽어야 합니다.
- 각 알고리즘의 현재 실행 구성을 비교했습니다. 공통 입력·외부 보정값·0.8m blind·3포인트마다 샘플링·0.1m 다운샘플링은 맞지만, 지도 구조·노이즈·반복 횟수·map 관리 범위·컴파일 옵션은 서로 다릅니다. FAST-LIVO는 5회, Super-LIO는 4회 최대 반복입니다. 이 결과는 동일 정확도에서의 이론적 연산량/FLOPs 비교가 아닙니다.
- Super-LIO는 Salon 호환용 filtered cloud도 자체 발행합니다. FAST-LIVO의 외부 `zf` 변환기는 제외했습니다. 현재 backend 프로세스 전체 비용을 비교하므로 이 출력 차이도 포함됩니다. 구독자가 없는 출력은 FAST-LIVO 코드에서 생략될 수 있습니다.
- 단일 장비에서 각 1회 측정한 결과입니다. 반복 실험에 따른 표준편차나 통계적 유의성을 제공하지 않으며, 순서·OS 캐시·백그라운드 앱·DVFS의 영향을 완전히 제거하지 않았습니다. 기존 앱은 종료하지 않았습니다.
- 전체 odom 개수에는 초기화와 구독 연결 시작 시점의 영향도 들어갑니다. 두 실행의 총 출력 개수가 다르더라도, 안정 구간 출력률과 별도로 해석해야 합니다. 입력 개수는 독립 모니터에서 집계한 수신 개수이며 backend 내부 처리 개수 카운터가 아닙니다.
- 정답 궤적이 없어 정확도 우열은 평가하지 않았습니다. 두 실행 모두 odom의 수치 유효성을 검사했습니다.

## 환경 및 처리 상태

| 항목 | FAST-LIVO | Super-LIO |
|---|---:|---:|
| 평균 CPU 클럭 (MHz) | {a['cpu_clock_mean_mhz']:.0f} | {b['cpu_clock_mean_mhz']:.0f} |
| 평균 CPU 온도 (°C) | {a['cpu_temp_mean_c']:.1f} | {b['cpu_temp_mean_c']:.1f} |
| 최고 CPU 온도 (°C) | {a['cpu_temp_peak_c']:.1f} | {b['cpu_temp_peak_c']:.1f} |
| 시스템 전체 평균 CPU (%) | {a['system_cpu_mean_pct']:.1f} | {b['system_cpu_mean_pct']:.1f} |
| 비정상 odom 수치 개수 | {a['invalid_odom']} | {b['invalid_odom']} |
| 최대 odom 수신 간격 (ms, 초기화 후) | {a['max_odom_gap_ms']:.1f} | {b['max_odom_gap_ms']:.1f} |

시스템 전체 CPU는 psutil의 전체 코어 평균(0–100%)이며, 위 프로세스 CPU와 분모가 다릅니다.
`tegrastats.log`의 전력과 GPU 사용률은 시스템 전체 값이어서 각 알고리즘의 단독 전력/GPU 수치로 해석하지 않았습니다.

## 산출물과 재현

- 그래프: `comparison.png`, `comparison.pdf`, `comparison.svg`
- 표 이미지: `table.png`, `table.pdf`
- 표 원본: `summary.csv`, `summary.json`
- 각 프로그램의 원본: `*/samples.csv`, `*/result.json`, `*/trajectory.csv`, `*/backend.log`, `*/player.log`, `*/tegrastats.log`
- 실행 구성/바이너리 SHA-256: `metadata.json`; 사용 YAML은 각 실행 폴더에 복사했습니다.
- 실행: `./run.sh` (약 11분, 결과 파일 덮어씀), 분석: `python3 analyze.py`.
'''
(ROOT/'report.md').write_text(report)
# Self-contained browser report: embedded images and summary table.
import base64
img=base64.b64encode((ROOT/'comparison.png').read_bytes()).decode()
htrows=''.join('<tr>'+''.join('<td>'+html.escape(c)+'</td>' for c in [label,*row[1:]])+'</tr>' for label,row in zip(labels,cell_text))
page=f'''<!doctype html><html lang="ko"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>LIO 연산 비용 실측</title><style>body{{font:16px/1.65 system-ui,sans-serif;color:#172738;background:#f4f7fa;max-width:1160px;margin:40px auto;padding:0 24px}}article{{background:white;padding:28px;border-radius:14px}}h1{{font-size:28px}}table{{border-collapse:collapse;width:100%;font-size:15px}}td,th{{padding:12px;border-bottom:1px solid #dde4eb;text-align:right}}th:first-child,td:first-child{{text-align:left}}th{{background:#203a53;color:white}}img{{width:100%}}small{{color:#526477}}</style><article><h1>FAST-LIVO 카메라 OFF vs Super-LIO</h1><p>Jetson Orin Nano · 15W · 동일한 311.886초 rosbag · 1배속 · 각 1회</p><p><strong>Super-LIO 평균 CPU {abs(cpu_reduction):.1f}% {word(cpu_reduction)}, 평균 RSS {abs(mem_reduction):.1f}% {word(mem_reduction)}</strong></p><table><thead><tr><th>항목</th><th>FAST-LIVO 카메라 OFF</th><th>Super-LIO</th><th>Super / FAST 변화</th></tr></thead><tbody>{htrows}</tbody></table><img alt="CPU와 메모리 비교 그래프" src="data:image/png;base64,{img}"><p>CPU 100% = 코어 하나. 평균 비교 구간은 bag 10–310초, 메모리 최대값과 총 개수는 전체 재생 기준입니다. CPU 작업량(core-ms)은 모든 스레드의 CPU 시간 합계로, 스캔 지연 시간이 아닙니다.</p><p>Salon/RViz/player는 프로세스 사용량에서 제외했습니다. 현재 설치된 서로 다른 지도·반복·출력 설정을 비교한 단일 실행 실험으로, 동일 정확도나 최대 속도/FLOPs 비교가 아닙니다. OS 캐시, 백그라운드 앱, DVFS 및 실행 순서 영향을 완전히 통제하지 않았습니다.</p><p><small>상세 방법·제약·재현 명령: 같은 폴더의 report.md. 원본 데이터: summary.csv 및 각 실행 폴더 samples.csv.</small></p></article></html>'''
(ROOT/'report.html').write_text(page)
print(json.dumps({'results':summaries,'super_vs_fast_change_pct':change},indent=2))
