#!/usr/bin/env python3
"""Fetch TDX on-street curb parking spot master data into typed dataclasses.

API specification:
https://tdx.transportdata.tw/api-service/swagger#/OnStreetParking/ParkingApi_ParkingCurbParkingSpot
Endpoint:
GET /v1/Parking/OnStreet/ParkingSpot/City/{City}
"""

import argparse
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
import sys
from typing import Any
import requests

try:
  from . import tdx_odata
except ImportError:
  import tdx_odata

BASE_URL = (
    'https://tdx.transportdata.tw/api/basic/v1/Parking/OnStreet/'
    'ParkingSpot/City'
)
DEFAULT_CITY = tdx_odata.DEFAULT_CITY
DEFAULT_TOP = tdx_odata.DEFAULT_TOP
DEFAULT_FORMAT = tdx_odata.DEFAULT_FORMAT

SUPPORTED_CITIES = (
    'Taipei',
    'NewTaipei',
    'Taichung',
    'Tainan',
    'Kaohsiung',
    'HsinchuCounty',
    'PingtungCounty',
    'HualienCounty',
)

SPACE_TYPE_LABELS = {
    0: '所有停車位類型',
    1: '自小客車位',
    2: '機車位',
    3: '重型機車位',
    4: '腳踏車位',
    5: '大型車位',
    6: '小型巴士位',
    7: '孕婦及親子專用車位',
    8: '婦女車位',
    9: '身心障礙汽車車位',
    10: '身心障礙機車位',
    11: '電動汽車車位',
    12: '電動機車位',
    13: '復康巴士',
    14: '月租機車位',
    15: '月租汽車位',
    16: '季租機車位',
    17: '季租汽車位',
    18: '半年租機車位',
    19: '半年租汽車位',
    20: '年租機車位',
    21: '年租汽車位',
    22: '租賃機車位',
    23: '租賃汽車位',
    24: '卸貨車位',
    25: '計程車位',
    26: '夜間安心停車位',
    27: '臨時停車',
    28: '專用停車',
    29: '預約停車',
    254: '其他',
    255: '未知',
}


@dataclass
class PointType:
  """WGS84 geographic coordinate point (`PointType`)."""

  position_lat: float | None = None
  position_lon: float | None = None

  @classmethod
  def from_dict(cls, payload: Mapping[str, Any]) -> 'PointType':
    return cls(
        position_lat=payload.get('PositionLat'),
        position_lon=payload.get('PositionLon'),
    )


@dataclass
class ParkingSegmentSpot:
  """Basic metadata for one on-street curb parking spot."""

  parking_segment_id: str | None = None
  parking_spot_id: str | None = None
  position: PointType | None = None
  space_type: int | None = None
  has_charging_point: int | None = None
  geometry: str | None = None
  length: float | None = None
  width: float | None = None
  link_id: str | None = None

  @classmethod
  def from_dict(cls, payload: Mapping[str, Any]) -> 'ParkingSegmentSpot':
    return cls(
        parking_segment_id=payload.get('ParkingSegmentID'),
        parking_spot_id=payload.get('ParkingSpotID'),
        position=tdx_odata.parse_optional(payload.get('Position'), PointType),
        space_type=payload.get('SpaceType'),
        has_charging_point=payload.get('HasChargingPoint'),
        geometry=payload.get('Geometry'),
        length=payload.get('Length'),
        width=payload.get('Width'),
        link_id=payload.get('LinkID'),
    )


@dataclass
class ParkingSegmentSpotResponse:
  """Top-level TDX `ParkingWrapper` response for `ParkingSpot`."""

  src_update_time: str | None = None
  src_update_interval: int | None = None
  update_time: str | None = None
  update_interval: int | None = None
  authority_code: str | None = None
  version_id: int | None = None
  parking_segment_spots: list[ParkingSegmentSpot] = field(default_factory=list)
  count: int | None = None

  @classmethod
  def from_dict(cls, payload: Mapping[str, Any]) -> 'ParkingSegmentSpotResponse':
    metadata = tdx_odata.wrapper_metadata_from_dict(payload)
    return cls(
        parking_segment_spots=tdx_odata.parse_list(
            payload.get('ParkingSegmentSpots'), ParkingSegmentSpot
        ),
        **metadata,
    )


def build_url(city: str = DEFAULT_CITY) -> str:
  """Builds the endpoint URL for the specified city."""
  return tdx_odata.build_city_url(BASE_URL, city)


def build_query_params(
    *,
    select: str | None = None,
    filter_expr: str | None = None,
    order_by: str | None = None,
    top: int | None = DEFAULT_TOP,
    skip: int | None = None,
    count: bool | None = None,
    output_format: str = DEFAULT_FORMAT,
) -> dict[str, str | int]:
  """Builds validated OData query parameters for the TDX parking spot API."""
  return tdx_odata.build_query_params(
      select=select,
      filter_expr=filter_expr,
      order_by=order_by,
      top=top,
      skip=skip,
      count=count,
      output_format=output_format,
  )


def fetch_curb_parking_spots(
    city: str = DEFAULT_CITY,
    *,
    select: str | None = None,
    filter_expr: str | None = None,
    order_by: str | None = None,
    top: int | None = DEFAULT_TOP,
    skip: int | None = None,
    count: bool | None = None,
    access_token: str | None = None,
    log_key: bool = True,
) -> ParkingSegmentSpotResponse:
  """Fetches on-street curb parking spot data and returns dataclasses."""
  url = build_url(city)
  params = build_query_params(
      select=select,
      filter_expr=filter_expr,
      order_by=order_by,
      top=top,
      skip=skip,
      count=count,
  )
  payload = tdx_odata.fetch_tdx_json(
      url,
      params=params,
      access_token=access_token,
      log_key=log_key,
      resource_label='TDX parking spot request',
  )
  return ParkingSegmentSpotResponse.from_dict(payload)


def build_parser() -> argparse.ArgumentParser:
  """Constructs the CLI argument parser."""
  return tdx_odata.build_odata_parser(
      description=(
          'Fetch TDX on-street curb parking spot data (ParkingSegmentSpot).'
      ),
      supported_cities=SUPPORTED_CITIES,
      select_example='ParkingSegmentID,ParkingSpotID,SpaceType',
      filter_example='SpaceType eq 1 and HasChargingPoint eq 1',
      order_example='ParkingSpotID desc',
      default_city=DEFAULT_CITY,
      default_top=DEFAULT_TOP,
  )


def main(argv: Sequence[str] | None = None) -> int:
  return tdx_odata.run_odata_cli(argv, build_parser(), fetch_curb_parking_spots)


if __name__ == '__main__':
  sys.exit(main())
