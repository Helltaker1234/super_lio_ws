# FAST-LIVO 카메라 OFF vs Super-LIO 실측 비교

실험일: 2026-11-10. 현재 설치된 프로그램과 설정으로 같은 rosbag을 각각 전체 1회 재생한 결과입니다. 두 프로그램의 내장 단계별 타이머를 켰고, FAST-LIVO는 프레임별 타이밍 로그를, Super-LIO는 종료 시 집계값을 기록합니다. 로그/타이머의 작은 측정 오버헤드가 프로세스 CPU에 포함됩니다.

**Super-LIO의 평균 CPU 사용량은 FAST-LIVO 카메라 OFF 대비 49.6% 감소, 평균 RSS 메모리는 91.2% 감소했습니다.**

| 항목 | FAST-LIVO 카메라 OFF | Super-LIO | Super / FAST 변화 |
|---|---:|---:|---:|
| 평균 CPU (코어 1개=100%) | 92.8 | 46.8 | -49.6% |
| CPU P95 (1초 샘플) | 104.9 | 52.0 | -50.4% |
| 평균 RSS 메모리 (MiB) | 785.8 | 69.3 | -91.2% |
| 최대 RSS 메모리 (MiB) | 1,076.2 | 86.9 | -91.9% |
| odom 1개당 CPU 작업량 (core-ms) | 92.75 | 46.76 | -49.6% |
| 안정 구간 odom 출력률 (Hz) | 10.00 | 10.00 | +0.0% |
| 전체 odom 출력 개수 | 3,115 | 3,109 | -0.2% |
| 수신 LiDAR 스캔 개수 | 3,118 | 3,118 | +0.0% |

![실측 그래프](comparison.png)

## 측정 조건

- 장비: Jetson Orin Nano, RAM 7.43 GiB, 활성 논리 CPU 6개, `nvpmodel` 15W 모드. 전력 모드나 CPU 클럭 설정을 바꾸지 않았습니다.
- rosbag: `/home/zenith/ros2bag/260811_132420_sensor`, 길이 311.886초, LiDAR 3,118개. `/livox/lidar`, `/livox/imu`만 1배속으로 재생했습니다.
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
| 평균 CPU 클럭 (MHz) | 1510 | 1510 |
| 평균 CPU 온도 (°C) | 41.6 | 41.0 |
| 최고 CPU 온도 (°C) | 42.2 | 41.5 |
| 시스템 전체 평균 CPU (%) | 35.2 | 26.6 |
| 비정상 odom 수치 개수 | 0 | 0 |
| 최대 odom 수신 간격 (ms, 초기화 후) | 166.1 | 160.0 |

시스템 전체 CPU는 psutil의 전체 코어 평균(0–100%)이며, 위 프로세스 CPU와 분모가 다릅니다.
`tegrastats.log`의 전력과 GPU 사용률은 시스템 전체 값이어서 각 알고리즘의 단독 전력/GPU 수치로 해석하지 않았습니다.

## 산출물과 재현

- 그래프: `comparison.png`, `comparison.pdf`, `comparison.svg`
- 표 이미지: `table.png`, `table.pdf`
- 표 원본: `summary.csv`, `summary.json`
- 각 프로그램의 원본: `*/samples.csv`, `*/result.json`, `*/trajectory.csv`, `*/backend.log`, `*/player.log`, `*/tegrastats.log`
- 실행 구성/바이너리 SHA-256: `metadata.json`; 사용 YAML은 각 실행 폴더에 복사했습니다.
- 실행: `./run.sh` (약 11분, 결과 파일 덮어씀), 분석: `python3 analyze.py`.
