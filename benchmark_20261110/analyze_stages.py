#!/usr/bin/env python3
"""Native wall-time scopes plus source-grounded explanation; no CPU attribution by subtraction."""
from pathlib import Path
import csv, json, re
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
R=Path(__file__).resolve().parent
summary=json.loads((R/'summary.json').read_text())
a,b=summary['results']
fast_text=(R/'fast_livo_no_camera/backend.log').read_text()
super_text=(R/'super_lio/backend.log').read_text()
pat=r'LIO timing: downsample=([\d.eE+-]+) s, ICP=([\d.eE+-]+) s, map_update=([\d.eE+-]+) s, total=([\d.eE+-]+) s, average=([\d.eE+-]+) s'
records=np.array([[float(v)*1000 for v in row] for row in re.findall(pat,fast_text)])
if len(records)<3000:raise RuntimeError(f'Incomplete FAST native timer: {len(records)} records')
super_records={name:{'mean_ms':float(t),'count':int(n)} for name,t,n in re.findall(r'>\s*\[\s*\[(\w+)\]\s*\]\s*average time usage:\s*([\d.eE+-]+)\s*ms\s*,\s*called times:\s*(\d+)',super_text)}
if not all(k in super_records and super_records[k]['count']>=3000 for k in ['DownSample','Observe','UpdateMap','Undistort']):raise RuntimeError(f'Incomplete Super timer: {super_records}')
rows=[]
for col,(label,key) in enumerate([('Downsampling','DownSample'),('Matching + state update','Observe'),('Map update','UpdateMap')]):
 fm=float(np.mean(records[:,col]));sm=super_records[key]['mean_ms']
 rows.append({'stage':label,'fast_mean_ms':fm,'fast_p95_ms':float(np.percentile(records[:,col],95)),'super_mean_ms':sm,'super_p95_ms':None,'saved_wall_ms':fm-sm,'reduction_pct':(1-sm/fm)*100,'fast_over_super_ratio':fm/sm,'fast_count':len(records),'super_count':super_records[key]['count']})
payload={'common_stages':rows,'super_undistort':super_records['Undistort'],'fast_native_total_mean_ms':float(np.mean(records[:,3])),'scope_note':'Native timed normal frames over entire bag, not the CPU-summary 10–310s window. Durations are stage wall-clock times, not summed-thread CPU time. FAST native ICP = StateEstimation; Super Observe = matching + ESKF. FAST map_update includes covariance propagation before UpdateVoxelMap; Super UpdateMap includes point transformation + insertion. FAST IMU/deskew, mapSliding and some output are outside native total; Super Output and callbacks are outside its four timers. Native total scopes differ: do not compare their totals or allocate overall CPU savings from these durations.'}
(R/'stages.json').write_text(json.dumps(payload,indent=2)+'\n')
with (R/'stages.csv').open('w') as f:
 w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
with (R/'fast_livo_no_camera/stage_frames.csv').open('w') as f:
 w=csv.writer(f);w.writerow(['downsample_ms','match_state_ms','map_update_ms','native_total_ms','native_running_mean_ms']);w.writerows(records)
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'axes.spines.top':False,'axes.spines.right':False,'savefig.facecolor':'white'})
fig,axs=plt.subplots(1,2,figsize=(13.5,5.2),layout='constrained')
x=np.arange(3);width=.34
fvals=[r['fast_mean_ms'] for r in rows];svals=[r['super_mean_ms'] for r in rows]
for offs,vals,color,label in [(-width/2,fvals,'#2871B7','FAST-LIVO (camera off)'),(width/2,svals,'#E37A2D','Super-LIO')]:
 bars=axs[0].bar(x+offs,vals,width,color=color,label=label)
 for rect,val in zip(bars,vals):axs[0].annotate(f'{val:.2f}',(rect.get_x()+rect.get_width()/2,val),xytext=(0,5),textcoords='offset points',ha='center',fontsize=9)
axs[0].set_xticks(x,['Downsampling','Matching +\nstate update','Map update']);axs[0].set_ylabel('Native stage wall time (ms / timed scan)');axs[0].set_ylim(0,max(fvals+svals)*1.3);axs[0].set_title('Measured phase durations');axs[0].legend(frameon=False,fontsize=9);axs[0].grid(axis='y',alpha=.2);axs[0].set_axisbelow(True)
savings=[r['saved_wall_ms'] for r in rows];y=np.arange(3)
axs[1].barh(y,savings,color=['#637A8F','#2871B7','#E37A2D']);axs[1].set_yticks(y,[r['stage'] for r in rows]);axs[1].invert_yaxis();axs[1].axvline(0,color='#83919F',lw=.8);axs[1].set_xlabel('FAST mean − Super mean (wall-ms / timed scan)');axs[1].set_title('Where measured stage time is saved');axs[1].grid(axis='x',alpha=.2);axs[1].set_axisbelow(True)
for i,r in enumerate(rows):axs[1].annotate(f"{r['saved_wall_ms']:+.2f} ms ({r['reduction_pct']:+.1f}% less)",(savings[i],i),xytext=(5,0),textcoords='offset points',va='center',fontsize=9)
lo=min(0,min(savings))*1.2;hi=max(savings)*1.7 if max(savings)>0 else 1
axs[1].set_xlim(lo,hi)
fig.suptitle('Native stage profiling | Jetson Orin Nano, 15 W | 2026-11-10',fontsize=15,weight='bold')
fig.supxlabel('Full bag, regular timed frames; native scopes are similar categories, not identical operations.\nWall-time differences do not apportion the summed-thread CPU savings. FAST IMU/deskew and map sliding are not covered.',fontsize=9,color='#536272')
for ext in ['png','pdf','svg']:fig.savefig(R/f'stages.{ext}',dpi=200)
plt.close(fig)
labels=['다운샘플링','매칭 + 상태 추정','지도 갱신']
md=['| 단계 | FAST-LIVO 평균 ms | Super-LIO 평균 ms | 시간 감소 | FAST / Super |','|---|---:|---:|---:|---:|']
for label,r in zip(labels,rows):md.append(f"| {label} | {r['fast_mean_ms']:.3f} | {r['super_mean_ms']:.3f} | {r['reduction_pct']:.1f}% | {r['fast_over_super_ratio']:.2f}배 |")
sorted_stages=sorted(rows,key=lambda r:r['saved_wall_ms'],reverse=True)
report=f'''# FAST-LIVO 카메라 OFF vs Super-LIO: 재측정과 연산 이득 분석

실험일: 2026-11-10. 동일한 `/home/zenith/ros2bag/260811_132420_sensor`를 1배속으로 각각 전체 1회 재생했습니다. 현재 장비 식별 정보는 **{summary['metadata']['device']}**, 15W, 활성 CPU 6개입니다. Salon, RViz와 외부 변환기는 제외했습니다.

**평균 프로세스 CPU: {a['cpu_mean_pct']:.2f}% → {b['cpu_mean_pct']:.2f}% ({(1-b['cpu_mean_pct']/a['cpu_mean_pct'])*100:.1f}% 감소). 평균 RSS: {a['rss_mean_mib']:.1f} → {b['rss_mean_mib']:.1f} MiB ({(1-b['rss_mean_mib']/a['rss_mean_mib'])*100:.1f}% 감소). 두 알고리즘 모두 안정 구간 약 10Hz.**

## 전체 자원 사용량

| 항목 | FAST-LIVO 카메라 OFF | Super-LIO |
|---|---:|---:|
| 평균 CPU (코어 1개=100%) | {a['cpu_mean_pct']:.2f}% | {b['cpu_mean_pct']:.2f}% |
| CPU P95 (1초 샘플) | {a['cpu_p95_pct']:.2f}% | {b['cpu_p95_pct']:.2f}% |
| 평균 RSS (MiB) | {a['rss_mean_mib']:.2f} | {b['rss_mean_mib']:.2f} |
| 최대 관측 RSS (MiB) | {a['rss_peak_mib']:.2f} | {b['rss_peak_mib']:.2f} |
| odom당 CPU 작업량 (core-ms) | {a['cpu_core_ms_per_odom']:.2f} | {b['cpu_core_ms_per_odom']:.2f} |
| 안정 구간 출력률 (Hz) | {a['steady_odom_hz']:.3f} | {b['steady_odom_hz']:.3f} |
| 전체 odom / 입력 스캔 | {a['total_odom']} / {a['total_lidar']} | {b['total_odom']} / {b['total_lidar']} |

CPU와 평균 메모리는 bag 10–310초의 공통 구간입니다. CPU는 모든 스레드 시간을 합산하며, `core-ms`는 단일 프레임 지연이 아닙니다. 초기화/구독 시작으로 전체 출력 개수는 차이가 있을 수 있습니다. 입력 개수는 독립 모니터 집계이며, 노드 내부 처리 카운터가 아닙니다.

![전체 자원 비교](comparison.png)

## 단계별 직접 측정

{chr(10).join(md)}

FAST의 native 타이밍 로그 {len(records):,}개와 Super의 정상 처리 타이머 {super_records['Observe']['count']:,}개를 사용했습니다. 단계별 수치는 **전체 bag의 정상 처리 프레임 평균 벽시계 시간**으로, 위의 10–310초 프로세스 CPU 표와 집계 범위/시간 단위가 다릅니다. Super의 IMU 전파+deskew는 별도로 평균 **{super_records['Undistort']['mean_ms']:.3f} ms**였지만, FAST 내장 타이머가 그 구간을 재지 않으므로 두 구현의 IMU/deskew 이득은 수치로 판단하지 않았습니다.

시간 절감이 가장 큰 계측 구간은 **{sorted_stages[0]['stage']}**, 평균 **{sorted_stages[0]['saved_wall_ms']:.3f} ms/scan** 차이입니다. 나머지 단계와 비교할 때에는 위 표의 부호와 절대 ms를 함께 읽어야 합니다.

![단계별 시간 비교](stages.png)

### 타이머 범위: 중요한 해석 한계

- FAST `ICP`는 [StateEstimation](/home/zenith/fast_ws/src/FAST-LIVO2/src/voxel_map.cpp:368) 전체로, 점 공분산 준비·매칭·잔차/가중치·Jacobian·필터 갱신이 묶여 있습니다. Super [Observe](/home/zenith/super_lio_ws/src/super_lio/src/lio/super_lio.cpp:442)는 매칭·평면 추정·축약행렬 누적·ESKF 갱신을 묶습니다. 표는 의미가 비슷한 구간을 비교하며 내부 작업이 완전히 같다는 뜻은 아닙니다.
- FAST `map_update`는 좌표 변환과 점 공분산 전파 후 `UpdateVoxelMap`까지입니다. `mapSliding`은 타이머 뒤에 있어 제외됩니다. Super `UpdateMap`은 좌표 변환과 삽입을 포함합니다.
- FAST의 내장 total은 IMU/deskew, mapSliding 및 일부 출력을 제외합니다. Super의 네 타이머는 IMU/deskew를 포함하고 `Output`/콜백을 제외합니다. 따라서 **서로 다른 total을 합쳐 속도 배율을 만들지 않았고, 이 단계의 ms 차이를 전체 CPU 절감률에 대한 기여율로 환산하지 않았습니다.**
- Super 타이머는 종료 시 평균/개수만 출력하므로 해당 단계 P95는 알 수 없습니다. FAST 단계별 P95는 `stages.csv`에 있습니다. 타이머와 FAST의 10Hz 로그 기록 오버헤드는 이번 프로세스 측정에 포함됩니다.

## 코드에서 확인되는 이득의 원인

### 1. 가벼운 지도 표현과 갱신

FAST는 [VoxelOctoTree](/home/zenith/fast_ws/src/FAST-LIVO2/include/voxel_map.h:129)에 자식 포인터 8개, `VoxelPlane`, `pointWithVar` 배열 등을 유지합니다. [init_plane](/home/zenith/fast_ws/src/FAST-LIVO2/src/voxel_map.cpp:85)은 공분산과 고유값 분해, 평면의 6×6 불확실성 행렬을 계산하며, 새 점이 쌓이면 평면을 다시 갱신합니다. [handleLIO 지도 갱신](/home/zenith/fast_ws/src/FAST-LIVO2/src/LIVMapper.cpp:523)에서도 모든 downsample 점의 3×3 공분산을 전파합니다.

Super [OctVox](/home/zenith/super_lio_ws/src/super_lio/include/OctVoxMap/OctVoxMap.hpp:90)는 셀 안에 대표점 8개와 카운터 8개를 고정 배열로 둡니다. subvoxel별 대표점은 평균으로 갱신하고, 갱신 횟수/거리 조건으로 추가 작업을 제한합니다. [insert](/home/zenith/super_lio_ws/src/super_lio/include/OctVoxMap/OctVoxMap.hpp:265)는 hash 조회·대표점 갱신·LRU 처리가 중심이며, 지도에 점/평면의 공분산을 보관·전파하지 않습니다. 평면은 관측 매칭 때 가까운 점에서 구합니다.

따라서 지도 저장 내용과 갱신 작업량이 다릅니다. 평면 공분산 `6×6 double`만 원소 데이터 288바이트이고, Super 대표점 8개의 좌표 데이터는 `8×3×4=96`바이트입니다. 이는 개별 필드의 원소 크기 예시이며 실제 객체 sizeof/heap 할당 크기나 전체 RSS 비율을 계산한 값은 아닙니다. 측정한 RSS 차이는 라이브러리·버퍼·allocator 등도 포함하므로 전부 지도 메모리라고 단정하지 않았습니다.

### 2. 매칭과 잔차 구성의 차이

두 구현 모두 voxel/hash 기반입니다. FAST [build_single_residual](/home/zenith/fast_ws/src/FAST-LIVO2/src/voxel_map.cpp:736)은 다층 노드를 순회하며 평면·점 공분산으로 확률을 계산하고, `StateEstimation`에서도 점별 가중치를 계산합니다.

Super [getTopK](/home/zenith/super_lio_ws/src/super_lio/include/OctVoxMap/OctVoxMap.hpp:306)는 미리 정한 이웃 순서·고정 K=5·거리 하한에 따른 조기 종료를 사용합니다. [Observe](/home/zenith/super_lio_ws/src/super_lio/src/lio/super_lio.cpp:461)에서는 뒤쪽 반복에서 평면/대응을 재사용하고, 유효 후보 인덱스를 좁힙니다. 잔차 누적에는 고정 가중치 1000을 사용합니다. 이 구조는 FAST의 점별 불확실성 가중과 다른 측정 모델이므로, 절감이 동일한 확률 모델에서의 무료 최적화라는 뜻은 아닙니다.

### 3. 큰 중간 Jacobian 행렬 대신 작은 행렬에 직접 누적

FAST는 매 반복 `N×6` Jacobian과 `6×N` 가중 Jacobian, `N` 잔차를 구성합니다. Super는 [ThreadACC](/home/zenith/super_lio_ws/src/super_lio/src/lio/super_lio.cpp:435)의 스레드별 `6×6`, `6×1`에 `JᵀWJ`, `JᵀWr`를 직접 더한 뒤 합칩니다. 두 방법의 비용 차이는 잔차 구성·메모리 접근·행렬 연산을 포함하지만, native `Observe/ICP` 계측만으로 검색과 행렬 구성 각각의 기여율을 분리할 수는 없습니다.

### 4. 수치형, 반복 상한과 입력 범위도 함께 작용

Super의 기본 `scalar`는 [float](/home/zenith/super_lio_ws/src/basic/include/basic/alias.h:143)이며 지도 좌표도 float입니다. 다만 `ThreadACC`는 double 누적이므로 모든 계산이 float인 것은 아닙니다. FAST의 지도/공분산에는 double 행렬이 많습니다. 자료형과 저장 구조는 메모리 사용 및 연산에 영향을 줄 수 있지만 캐시 미스·메모리 대역폭을 직접 측정하지 않아 그 기여율은 추정하지 않았습니다.

현재 최대 반복은 FAST 5회, Super 4회이고, Super 입력 거리는 60m, FAST YAML에는 같은 상한이 명시되지 않았습니다. 종료 조건과 타이머 주기도 서로 다릅니다. **이번 결과는 현재 실행 구성 전체의 차이**이며, 각 설정을 하나씩 바꾸는 ablation 실험을 수행한 결과는 아닙니다. 더 가벼운 계산 모델이 정확도·견고성에 미치는 영향은 정답 궤적/다른 환경으로 따로 검증해야 합니다.

### 5. 같은 0.1m 설정이어도 내부 점군은 완전히 같지 않음

Super의 [VoxelGridClosest](/home/zenith/super_lio_ws/src/super_lio/include/OctVoxMap/VoxelGridFilter.h:44)는 격자 중심에 가장 가까운 실제 점을 hash로 고릅니다. FAST는 PCL VoxelGrid를 사용합니다. 대표점 선택과 격자 구성 방식이 달라 같은 0.1m 설정이 동일한 내부 점 개수를 보장하지 않습니다. 이 차이도 다운샘플 및 이후 매칭 시간을 바꿀 수 있습니다. 내부 유효 점 개수와 실제 반복 횟수를 동일하게 고정하거나 계수하지 않았으므로, 관측된 속도 차이를 전부 점 하나당 처리 효율이라고 해석하지 않았습니다.

## 이전 결과와의 관계

2026-11-03 기록은 Orin NX / kernel 5.15.185로, 현재는 Orin Nano / kernel 5.15.199로 보고됩니다. 이번 실행은 이전과 순서를 바꿔 Super → FAST로 진행했고 두 코드의 내장 타이머를 켰습니다. Super `salon_max_z`도 1.0에서 1.5m로 바뀌었습니다. 따라서 날짜별 절대 수치 변화에 특정 코드 변경의 원인을 부여하지 않았습니다. 장비 식별·바이너리 SHA-256·설정 원본은 `metadata.json`과 각 실행 폴더에 저장했습니다.

## 산출물

- 전체 자원 그래프: `comparison.png`, `comparison.pdf`, `comparison.svg`
- 단계별 그래프: `stages.png`, `stages.pdf`, `stages.svg`
- 자원 표: `summary.csv`, `summary.json`, `table.png`, `table.pdf`
- 단계별 표: `stages.csv`, `stages.json`; FAST 프레임별 타이밍: `fast_livo_no_camera/stage_frames.csv`
- 원본 로그: 각 실행 폴더의 `backend.log`, `samples.csv`, `tegrastats.log`, `result.json`
- CPU 정규화·측정 창·상세 설정: `report.md`; 재현 스크립트: `run.sh`, `analyze.py`, `analyze_stages.py`

각 알고리즘 전체 bag 1회 측정이며 신뢰구간을 산출한 반복 실험은 아닙니다. 기존 백그라운드 앱, OS 캐시와 DVFS 영향을 완전히 제거하지 않았습니다. 하드웨어 카운터/FLOPs/정확도는 측정하지 않았습니다.
'''
(R/'analysis_report.md').write_text(report)
print(json.dumps(payload,indent=2))
