import json
import time
import csv
from datetime import datetime, timedelta
from pathlib import Path
from google.transit import gtfs_realtime_pb2

"""
    https://gtfs.org/documentation/realtime/language-bindings/python/
"""


def load_routes(routes_file: str = "routes.csv") -> dict:
    """routes.csv 파일을 읽어서 route 정보를 로드합니다.

    Args:
        routes_file: routes.csv 파일 경로

    Returns:
        route_id를 키로 하는 route 정보 딕셔너리
    """
    routes = {}
    routes_path = Path(routes_file)

    if not routes_path.exists():
        print(f"⚠️  경고: '{routes_file}' 파일을 찾을 수 없습니다.")
        print(f"⚠️  기본 route_id를 사용합니다.")
        return {}

    try:
        with open(routes_path, "r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                route_id = row["route_id"]
                routes[route_id] = {
                    "agency_id": row["agency_id"],
                    "route_short_name": row["route_short_name"],
                    "route_long_name": row["route_long_name"],
                    "route_type": row["route_type"],
                    "route_color": row["route_color"],
                    "route_text_color": row["route_text_color"],
                }
        print(f"✅ {len(routes)}개의 route 정보를 로드했습니다.")
        return routes
    except Exception as e:
        print(f"⚠️  routes.csv 로딩 오류: {e}")
        return {}


def load_stops(stops_file: str = "stops.csv") -> dict:
    """stops.csv 파일을 읽어서 정류장 정보를 로드합니다.

    Args:
        stops_file: stops.csv 파일 경로

    Returns:
        (stop_name, platform_code)를 키로 하는 stop_id 딕셔너리
    """
    stops = {}
    stops_path = Path(stops_file)

    if not stops_path.exists():
        print(f"⚠️  경고: '{stops_file}' 파일을 찾을 수 없습니다.")
        print(f"⚠️  역 이름을 stop_id로 사용합니다.")
        return {}

    try:
        with open(stops_path, "r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                stop_name = row["stop_name"]
                platform_code = row["platform_code"]
                stop_id = row["stop_id"]

                # (역 이름, 플랫폼 코드) 튜플을 키로 사용
                stops[(stop_name, platform_code)] = stop_id

                # 역 이름만으로도 조회 가능하도록 (첫 번째 발견된 것 사용)
                if stop_name not in stops:
                    stops[stop_name] = stop_id

        print(
            f"✅ {len([k for k in stops.keys() if isinstance(k, tuple)])}개의 정류장 정보를 로드했습니다."
        )
        return stops
    except Exception as e:
        print(f"⚠️  stops.csv 로딩 오류: {e}")
        return {}


def find_stop_id(sta_name: str, platform_code: str = None, stops: dict = None) -> str:
    """역 이름과 플랫폼 코드로 stop_id를 찾습니다.

    Args:
        sta_name: 역 이름
        platform_code: 플랫폼 코드 (D, U, RD, RU 등)
        stops: stops 정보 딕셔너리

    Returns:
        매칭되는 stop_id, 없으면 역 이름 반환
    """
    if not stops:
        return sta_name

    # 플랫폼 코드가 있으면 정확한 매칭 시도
    if platform_code:
        stop_id = stops.get((sta_name, platform_code))
        if stop_id:
            return stop_id

    # 플랫폼 코드가 없거나 찾지 못한 경우 역 이름만으로 찾기
    stop_id = stops.get(sta_name)
    if stop_id:
        return stop_id

    # 찾지 못한 경우 역 이름 반환
    return sta_name


def find_route_id(src: str, dst: str, routes: dict) -> str:
    """출발지와 목적지를 기반으로 route_id를 찾습니다.

    Args:
        src: 출발지
        dst: 목적지
        routes: route 정보 딕셔너리

    Returns:
        매칭되는 route_id, 없으면 "UNKNOWN"
    """
    # route_long_name에서 src~dst 패턴 찾기
    src_dst_pattern = f"{src}~{dst}"

    for route_id, route_info in routes.items():
        route_long = route_info["route_long_name"]
        # 예: "서울 1호선_D_구로~인천"
        if src_dst_pattern in route_long:
            print(f"✅ {src}~{dst}에 해당하는 route_id: {route_id}")
            return route_id

    # 찾지 못한 경우 기본값
    print(f"⚠️  경고: {src}~{dst}에 해당하는 route를 찾을 수 없습니다.")
    return "UNKNOWN"


def parse_time(time_str: str, base_date: datetime = None) -> int:
    """시간 문자열을 POSIX timestamp로 변환합니다.

    Args:
        time_str: "HH:MM:SS" 형식의 시간 문자열
        base_date: 기준 날짜 (None이면 오늘 날짜 사용)

    Returns:
        POSIX timestamp (초 단위)
    """
    if time_str is None:
        return None

    if base_date is None:
        base_date = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)

    hours, minutes, seconds = map(int, time_str.split(":"))

    # 24시간이 넘어가는 경우 처리 (심야 운행)
    if hours >= 24:
        hours -= 24
        base_date += timedelta(days=1)

    time_obj = base_date.replace(hour=hours, minute=minutes, second=seconds)
    return int(time_obj.timestamp())


def convert_to_gtfs_rt(
    json_data: dict, output_file: str = "output.pb", service_date: str = None
) -> None:
    """서울 열차 스케줄 JSON을 GTFS Realtime TripUpdate로 변환합니다.

    Args:
        json_data: 입력 JSON 데이터
        output_file: 출력 파일 경로
        service_date: 서비스 날짜 (YYYYMMDD), None이면 오늘 날짜 사용
    """
    # routes 정보 로드
    routes = load_routes()

    # stops 정보 로드
    stops = load_stops()

    """
        FeedMessage {
            FeedHeader header {
                gtfs_realtime_version: "2.0"
                incrementality: FULL_DATASET
                timestamp: int(time.time())
            }
            FeedEntity entity {
                TripUpdate trip_update{
                    TripDescriptor trip {
                        trip_id:
                        schedule_relationship: ScheduleRelationship.SCHEDULED
                    }
                    VehicleDescriptor vehicle {
                        id: // trainnum
                    }
                    timestamp: int(time.time())
                    StopTimeUpdate stop_time_update {
                        stop_sequence: // 설정 해야함
                        stop_id: // 설정 해야함
                        StopTimeEvent arrival {
                            delay: arrDelay 값
                        }
                        StopTimeEvent departure {
                            delay: dptDelay 값
                        }
                        schedule_relationship: ScheduleRelationship.SCHEDULED
                    }
                }
            }
        }    
    """

    # 서비스 날짜 설정
    if service_date is None:
        service_date = datetime.now().strftime("%Y%m%d")

    # GTFS Realtime FeedMessage 생성
    feed = gtfs_realtime_pb2.FeedMessage()

    # FeedHeader 설정
    feed.header.gtfs_realtime_version = "2.0"
    feed.header.incrementality = gtfs_realtime_pb2.FeedHeader.FULL_DATASET
    feed.header.timestamp = int(time.time())

    # 각 스케줄과 열차를 처리
    for schedule_id, schedule_data in json_data.items():
        if not isinstance(schedule_data, dict):
            continue

        # 평일/주말 구분
        is_weekend = schedule_data.get("weekend", False)
        day_type = "H" if is_weekend else "W"

        trains = schedule_data.get("trains", {})

        for train_id, train_data in trains.items():
            # trainnum 추출
            trainnum = train_data.get("trainnum", train_id)

            # src, dst 정보로 route_id 찾기
            src = train_data.get("src", "")
            dst = train_data.get("dst", "")
            route_id = find_route_id(src, dst, routes) if routes else "UNKNOWN"

            # trip_id 생성: {W/H}_{YYYYMMDD}_{route_id}_{trainnum}
            trip_id = f"{day_type}_{service_date}_{route_id}_{trainnum}"

            # FeedEntity 생성
            entity = feed.entity.add()
            entity.id = trip_id

            # TripUpdate 생성
            trip_update = entity.trip_update

            # Trip 정보 설정
            trip_update.trip.trip_id = trip_id
            # trip_update.trip.route_id = route_id # route_id는 안해도 됨

            # schedule_relationship 설정
            # SCHEDULED: GTFS Schedule에 정의된 trip (기본값)
            # 주의: GTFS Static이 없다면 실제로는 이 값을 사용하면 안되지만,
            # 데모/개발 목적으로는 사용 가능합니다.
            trip_update.trip.schedule_relationship = (
                gtfs_realtime_pb2.TripDescriptor.SCHEDULED
            )

            # 열차 번호를 vehicle_id로 사용
            if "trainnum" in train_data:
                trip_update.vehicle.id = train_data["trainnum"]

            # timestamp: 차량의 실시간 진행 상황이 측정된 최근 시점
            trip_update.timestamp = int(time.time())

            ##
            # 시간표 데이터 처리
            timedata = train_data.get("timedata", [])
            for stop_idx, stop_data in enumerate(timedata):
                stop_time_update = trip_update.stop_time_update.add()

                # 정차 순서
                stop_time_update.stop_sequence = stop_idx + 1

                # 역 이름과 플랫폼 코드로 stop_id 찾기
                sta_name = stop_data.get("staName", "")
                platform_code = stop_data.get("platform")  # JSON에 플랫폼 정보가 있다면
                stop_id = find_stop_id(sta_name, platform_code, stops)
                stop_time_update.stop_id = stop_id

                # 도착 시간 처리
                if stop_data.get("arr") is not None:
                    arrival_time = parse_time(stop_data["arr"])
                    if arrival_time is not None:
                        stop_time_update.arrival.time = arrival_time

                        # 지연 시간 처리 (delay는 초 단위, 음수 가능)
                        # time이 제공되면 delay는 참고용이며, time이 우선됩니다
                        if "arrDelay" in stop_data:
                            stop_time_update.arrival.delay = stop_data["arrDelay"]

                # 출발 시간 처리
                if stop_data.get("dpt") is not None:
                    departure_time = parse_time(stop_data["dpt"])
                    if departure_time is not None:
                        stop_time_update.departure.time = departure_time

                        # 지연 시간 처리
                        if "dptDelay" in stop_data:
                            stop_time_update.departure.delay = stop_data["dptDelay"]

                # SCHEDULED: 정규 스케줄에 따라 운행 (기본값)
                stop_time_update.schedule_relationship = (
                    gtfs_realtime_pb2.TripUpdate.StopTimeUpdate.SCHEDULED
                )

    # 프로토콜 버퍼로 직렬화하여 파일로 저장
    with open(output_file, "wb") as f:
        f.write(feed.SerializeToString())

    print(f"\n✅ GTFS Realtime 피드가 '{output_file}'에 저장되었습니다.")
    print(f"📊 총 {len(feed.entity)}개의 열차 정보가 변환되었습니다.")

    # 피드 통계
    total_stops = sum(len(e.trip_update.stop_time_update) for e in feed.entity)
    print(f"📍 총 정차역 업데이트: {total_stops}개")


def main():
    """메인 함수"""
    print("🚆 서울 열차 스케줄 → GTFS Realtime 변환기")
    print("=" * 50)

    # example.json 파일 읽기
    input_file = Path("example.json")

    if not input_file.exists():
        print(f"❌ 오류: '{input_file}' 파일을 찾을 수 없습니다.")
        return

    print(f"📖 '{input_file}' 파일을 읽는 중...")

    try:
        with open(input_file, "r", encoding="utf-8") as f:
            json_data = json.load(f)

        print(f"✅ JSON 파일 로드 완료")

        # GTFS Realtime으로 변환
        print("🔄 GTFS Realtime 형식으로 변환 중...")
        convert_to_gtfs_rt(json_data, "seoul_trains.pb")

        print("\n✨ 변환 완료!")

    except json.JSONDecodeError as e:
        print(f"❌ JSON 파싱 오류: {e}")
    except Exception as e:
        print(f"❌ 오류 발생: {e}")
        raise


if __name__ == "__main__":
    main()
