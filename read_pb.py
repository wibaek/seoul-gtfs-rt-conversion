#!/usr/bin/env python3
"""GTFS Realtime Protobuf 파일 읽기 유틸리티"""

import sys
from datetime import datetime
from pathlib import Path
from google.transit import gtfs_realtime_pb2


def read_gtfs_rt(filename: str, verbose: bool = False) -> None:
    """GTFS Realtime protobuf 파일을 읽고 정보를 출력합니다.

    Args:
        filename: 읽을 .pb 파일 경로
        verbose: 상세 정보 출력 여부
    """
    if not Path(filename).exists():
        print(f"❌ 오류: '{filename}' 파일을 찾을 수 없습니다.")
        return

    # Protobuf 파일 읽기
    feed = gtfs_realtime_pb2.FeedMessage()
    with open(filename, "rb") as f:
        feed.ParseFromString(f.read())

    # 헤더 정보 출력
    print(f"📊 GTFS Realtime 피드 정보")
    print(f"=" * 50)
    print(f"파일: {filename}")
    print(f"버전: {feed.header.gtfs_realtime_version}")
    print(f"타임스탬프: {datetime.fromtimestamp(feed.header.timestamp)}")
    print(f"총 엔티티: {len(feed.entity)}개")

    # Incrementality 정보
    if feed.header.incrementality == gtfs_realtime_pb2.FeedHeader.FULL_DATASET:
        print(f"데이터셋 타입: FULL_DATASET")
    elif feed.header.incrementality == gtfs_realtime_pb2.FeedHeader.DIFFERENTIAL:
        print(f"데이터셋 타입: DIFFERENTIAL")

    print()

    # 열차 정보 출력
    display_count = 10 if not verbose else len(feed.entity)
    print(f"🚆 열차 정보 (처음 {min(display_count, len(feed.entity))}개)")
    print("-" * 50)

    for i, entity in enumerate(feed.entity[:display_count]):
        trip = entity.trip_update

        print(f"\n[{i+1}] Entity ID: {entity.id}")
        print(f"    Trip ID: {trip.trip.trip_id}")
        print(f"    Route ID: {trip.trip.route_id}")

        if trip.vehicle.id:
            print(f"    Vehicle ID: {trip.vehicle.id}")

        print(f"    정차역 수: {len(trip.stop_time_update)}개")

        if len(trip.stop_time_update) > 0:
            first_stop = trip.stop_time_update[0]
            last_stop = trip.stop_time_update[-1]
            print(f"    경로: {first_stop.stop_id} → {last_stop.stop_id}")

            if verbose:
                print(f"\n    정차역 상세:")
                for stop in trip.stop_time_update:
                    info = f"      {stop.stop_sequence}. {stop.stop_id}"

                    if stop.HasField("arrival") and stop.arrival.time:
                        arr_time = datetime.fromtimestamp(stop.arrival.time)
                        info += f" | 도착: {arr_time.strftime('%H:%M:%S')}"
                        if stop.arrival.delay:
                            info += f" (지연: {stop.arrival.delay}초)"

                    if stop.HasField("departure") and stop.departure.time:
                        dpt_time = datetime.fromtimestamp(stop.departure.time)
                        info += f" | 출발: {dpt_time.strftime('%H:%M:%S')}"
                        if stop.departure.delay:
                            info += f" (지연: {stop.departure.delay}초)"

                    print(info)

    if len(feed.entity) > display_count:
        print(f"\n... 그 외 {len(feed.entity) - display_count}개 열차")
        print(f"\n💡 모든 정보를 보려면: {sys.argv[0]} {filename} --verbose")


def main():
    """메인 함수"""
    if len(sys.argv) < 2:
        print("사용법: python read_pb.py <파일명.pb> [--verbose]")
        print("\n예제:")
        print("  python read_pb.py seoul_trains.pb")
        print("  python read_pb.py seoul_trains.pb --verbose")
        sys.exit(1)

    filename = sys.argv[1]
    verbose = "--verbose" in sys.argv or "-v" in sys.argv

    try:
        read_gtfs_rt(filename, verbose)
    except Exception as e:
        print(f"❌ 오류 발생: {e}")
        raise


if __name__ == "__main__":
    main()
