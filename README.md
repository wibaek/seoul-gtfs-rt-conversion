# 서울 열차 스케줄 → GTFS Realtime 변환기

서울 열차 스케줄 JSON 데이터를 GTFS Realtime (General Transit Feed Specification Realtime) 프로토콜 버퍼 형식으로 변환하는 Python 애플리케이션입니다.

## 기능

- 서울 열차 스케줄 JSON 데이터를 GTFS-RT TripUpdate 형식으로 변환
- 도착/출발 시간 정보 처리
- 지연 시간 정보 반영
- 프로토콜 버퍼 직렬화 및 파일 저장

## 설치

Python 3.13 이상이 필요합니다.

### uv 사용 (권장)

```bash
# uv로 의존성 설치 및 실행
uv sync
uv run python main.py
```

또는 한 번에:

```bash
# 의존성 자동 설치 후 실행
uv run python main.py
```

### pip 사용

```bash
# 의존성 설치
pip install -e .
```

또는 직접 설치:

```bash
pip install gtfs-realtime-bindings protobuf
```

## 사용법

### uv로 실행

```bash
uv run python main.py
```

### 일반 Python으로 실행

```bash
python main.py
```

프로그램은 현재 디렉토리의 `example.json` 파일을 읽어서 `seoul_trains.pb` 파일로 변환합니다.

## 입력 데이터 형식

```json
{
  "1": {
    "schedName": "1",
    "weekend": false,
    "trains": {
      "1": {
        "trainnum": "K1",
        "src": "구로",
        "dst": "인천",
        "express": "local",
        "timedata": [
          {
            "staName": "구로",
            "arr": null,
            "dpt": "05:00:00",
            "dptDelay": 75,
            "dptChecked": true
          },
          ...
        ]
      }
    }
  }
}
```

## 출력 형식

GTFS Realtime TripUpdate 프로토콜 버퍼 형식 (`.pb` 파일)

## 생성된 Protobuf 파일 읽기

### Python으로 읽기

```python
from google.transit import gtfs_realtime_pb2

# Protobuf 파일 읽기
feed = gtfs_realtime_pb2.FeedMessage()
with open('seoul_trains.pb', 'rb') as f:
    feed.ParseFromString(f.read())

# 헤더 정보 출력
print(f"GTFS-RT Version: {feed.header.gtfs_realtime_version}")
print(f"Timestamp: {feed.header.timestamp}")
print(f"총 엔티티 수: {len(feed.entity)}")

# 첫 번째 열차 정보 출력
if len(feed.entity) > 0:
    entity = feed.entity[0]
    trip = entity.trip_update
    print(f"\n열차 ID: {trip.trip.trip_id}")
    print(f"차량 번호: {trip.vehicle.id}")
    print(f"정차역 수: {len(trip.stop_time_update)}")
    
    # 첫 몇 개 정차역 정보
    for stop in trip.stop_time_update[:3]:
        print(f"  - {stop.stop_id}: 도착 {stop.arrival.time}, 출발 {stop.departure.time}")
```

### uv로 실행

```bash
# Python 인터프리터에서 직접 실행
uv run python -c "
from google.transit import gtfs_realtime_pb2

feed = gtfs_realtime_pb2.FeedMessage()
with open('seoul_trains.pb', 'rb') as f:
    feed.ParseFromString(f.read())

print(f'총 {len(feed.entity)}개의 열차 정보')
print(f'타임스탬프: {feed.header.timestamp}')
"
```

### 스크립트 파일로 만들기

`read_pb.py` 파일을 만들어서 사용:

```python
from google.transit import gtfs_realtime_pb2
import sys
from datetime import datetime

def read_gtfs_rt(filename):
    feed = gtfs_realtime_pb2.FeedMessage()
    with open(filename, 'rb') as f:
        feed.ParseFromString(f.read())
    
    print(f"📊 GTFS Realtime 피드 정보")
    print(f"버전: {feed.header.gtfs_realtime_version}")
    print(f"타임스탬프: {datetime.fromtimestamp(feed.header.timestamp)}")
    print(f"총 엔티티: {len(feed.entity)}개\n")
    
    for i, entity in enumerate(feed.entity[:5]):  # 처음 5개만
        trip = entity.trip_update
        print(f"{i+1}. Trip ID: {trip.trip.trip_id}")
        print(f"   Vehicle: {trip.vehicle.id}")
        print(f"   정차역: {len(trip.stop_time_update)}개")
        if len(trip.stop_time_update) > 0:
            first_stop = trip.stop_time_update[0]
            last_stop = trip.stop_time_update[-1]
            print(f"   경로: {first_stop.stop_id} → {last_stop.stop_id}\n")

if __name__ == "__main__":
    filename = sys.argv[1] if len(sys.argv) > 1 else "seoul_trains.pb"
    read_gtfs_rt(filename)
```

실행:
```bash
uv run python read_pb.py seoul_trains.pb
```

## 주요 변환 규칙

### trip_id 형식
```
{W/H}_{YYYYMMDD}_{route_id}_{trainnum}
```

**예시**: `W_20251024_1_D_1_K1`

- `W` 또는 `H`: 평일(Weekday) 또는 주말(Holiday)
- `YYYYMMDD`: 서비스 날짜 (예: 20251024)
- `route_id`: routes.csv에서 찾은 노선 ID (예: 1_D_1)
- `trainnum`: 열차 번호 (예: K1)

### 필드 매핑

- `weekend` → trip_id의 W/H
- `src` + `dst` → `route_id` (routes.csv 참조)
- `trainnum` → trip_id 및 `vehicle.id`
- `timedata` → `stop_time_update`
- `arr` / `dpt` → 도착/출발 시간 (POSIX timestamp)
- `arrDelay` / `dptDelay` → 지연 시간 (초 단위)
- `arrChecked` / `dptChecked` → 불확실성 (0 = 확실함, 60 = 약간 불확실함)

### routes.csv 파일

프로젝트 루트에 `routes.csv` 파일이 필요합니다. 이 파일은 출발지-도착지 조합을 route_id로 매핑합니다.

```csv
route_id,agency_id,route_short_name,route_long_name,route_type,route_color,route_text_color
1_D_1,KR,서울 1호선,서울 1호선_D_구로~인천,1,0052A4,FFFFFF
SL_U_1002,KR,신림선,신림선_U_관악산~샛강,1,6789CA,FFFFFF
...
```

프로그램은 `route_long_name`에서 "출발지~도착지" 패턴을 찾아 route_id를 결정합니다.

## GTFS Realtime 사양 준수

이 앱은 **GTFS Realtime v2.0** 사양을 준수합니다:

### ✅ 구현된 필수 필드

**FeedHeader:**
- `gtfs_realtime_version`: "2.0"
- `incrementality`: FULL_DATASET
- `timestamp`: 피드 생성 시간 (POSIX time)

**FeedEntity:**
- `id`: 각 엔티티의 고유 식별자
- `trip_update`: TripUpdate 데이터

**TripUpdate:**
- `trip.trip_id`: 열차 식별자
- `trip.route_id`: 노선 ID
- `trip.schedule_relationship`: SCHEDULED
- `vehicle.id`: 차량 번호
- `timestamp`: 측정 시간

**StopTimeUpdate:**
- `stop_sequence`: 정차 순서
- `stop_id`: 역 ID
- `arrival.time` / `departure.time`: 도착/출발 시간 (POSIX time)
- `arrival.delay` / `departure.delay`: 지연 시간 (초)
- `arrival.uncertainty` / `departure.uncertainty`: 예측 불확실성
- `schedule_relationship`: SCHEDULED

### ⚠️  주의사항

1. **GTFS Static 필요**: 완전한 GTFS-RT 구현을 위해서는 GTFS Static 데이터가 필요합니다
   - `trips.txt`: trip_id 정의
   - `routes.txt`: route_id 정의
   - `stops.txt`: stop_id 정의
   - `stop_times.txt`: 예정된 시간표

2. **현재 제약사항**:
   - `route_id`는 하드코딩되어 있습니다 ("1")
   - `stop_id`는 역 이름을 그대로 사용합니다 (GTFS stop_id와 매핑 필요)
   - `time`과 `delay`를 모두 제공하지만, GTFS Static 없이는 `delay`가 의미가 제한적입니다

3. **검증**: 변환 시 자동으로 GTFS-RT 사양 준수 여부를 검증합니다

### 📋 GTFS-RT 사양 상세

- **time vs delay**:
  - `time`: 절대 시간 (POSIX timestamp) - 우선순위 높음
  - `delay`: 스케줄 대비 지연 (초 단위, 음수 가능) - GTFS Static 필요
  - 둘 다 제공하면 `time`이 우선

- **uncertainty**:
  - `0`: 확실한 예측/측정
  - `60+`: 불확실한 예측 (초 단위)

- **schedule_relationship**:
  - `SCHEDULED`: 정규 스케줄 운행
  - `SKIPPED`: 정차역 통과
  - `NO_DATA`: 실시간 정보 없음
  - `UNSCHEDULED`: 비정규 운행

## 참고 자료

- [GTFS Realtime Reference](https://gtfs.org/realtime/reference/)
- [GTFS Realtime Python Bindings](https://github.com/google/gtfs-realtime-bindings/tree/master/python)

