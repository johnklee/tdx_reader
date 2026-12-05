#!/usr/bin/env python3
"""Fetch TDX on-street parking segment charge times into typed dataclasses.

API specification:
https://tdx.transportdata.tw/api-service/swagger#/OnStreetParking
Endpoint:
GET /v1/Parking/OnStreet/ParkingSegmentChargeTime/City/{City}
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
    'ParkingSegmentChargeTime/City'
)
DEFAULT_CITY = tdx_odata.DEFAULT_CITY
DEFAULT_TOP = tdx_odata.DEFAULT_TOP
DEFAULT_FORMAT = tdx_odata.DEFAULT_FORMAT

SUPPORTED_CITIES = (
    'Taipei',
    'NewTaipei',
    'Taoyuan',
    'Taichung',
    'Tainan',
    'Kaohsiung',
    'HsinchuCounty',
    'HualienCounty',
    'PingtungCounty',
    'PenghuCounty',
)

RATE_TYPE_LABELS = {
    1: 'FreeRate',
    2: 'FlatRate',
    3: 'HourlyRate',
    4: 'ProgressiveRate',
}


@dataclass
class NameType:
  """Localized segment name (`NameType`)."""

  zh_tw: str | None = None
  en: str | None = None

  @classmethod
  def from_dict(cls, payload: Mapping[str, Any]) -> 'NameType':
    return cls(
        zh_tw=payload.get('Zh_tw'),
        en=payload.get('En'),
    )


@dataclass
class ServiceDay:
  """Operating days flags (`0`: No, `1`: Yes)."""

  service_tag: str | None = None
  monday: int | None = None
  tuesday: int | None = None
  wednesday: int | None = None
  thursday: int | None = None
  friday: int | None = None
  saturday: int | None = None
  sunday: int | None = None
  national_holidays: int | None = None

  @classmethod
  def from_dict(cls, payload: Mapping[str, Any]) -> 'ServiceDay':
    return cls(
        service_tag=payload.get('ServiceTag'),
        monday=payload.get('Monday'),
        tuesday=payload.get('Tuesday'),
        wednesday=payload.get('Wednesday'),
        thursday=payload.get('Thursday'),
        friday=payload.get('Friday'),
        saturday=payload.get('Saturday'),
        sunday=payload.get('Sunday'),
        national_holidays=payload.get('NationalHolidays'),
    )


@dataclass
class ChargeTimeParkingSpot:
  """Individual parking spot ID covered by a rate rule."""

  parking_spot_id: str | None = None

  @classmethod
  def from_dict(cls, payload: Mapping[str, Any]) -> 'ChargeTimeParkingSpot':
    return cls(parking_spot_id=payload.get('ParkingSpotID'))


@dataclass
class ChargeTimesRate:
  """Rate specification bound to a charge time window."""

  rate_type: int | None = None
  rate_id: str | None = None
  parking_spots: list[ChargeTimeParkingSpot] = field(default_factory=list)

  @classmethod
  def from_dict(cls, payload: Mapping[str, Any]) -> 'ChargeTimesRate':
    return cls(
        rate_type=payload.get('RateType'),
        rate_id=payload.get('RateID'),
        parking_spots=tdx_odata.parse_list(
            payload.get('ParkingSpots'), ChargeTimeParkingSpot
        ),
    )


@dataclass
class ChargeTimes:
  """Scheduled charge time window (`StartTime`/`EndTime` in `HH:mm`)."""

  service_day: ServiceDay | None = None
  start_time: str | None = None
  end_time: str | None = None
  rates: list[ChargeTimesRate] = field(default_factory=list)

  @classmethod
  def from_dict(cls, payload: Mapping[str, Any]) -> 'ChargeTimes':
    return cls(
        service_day=tdx_odata.parse_optional(
            payload.get('ServiceDay'), ServiceDay
        ),
        start_time=payload.get('StartTime'),
        end_time=payload.get('EndTime'),
        rates=tdx_odata.parse_list(payload.get('Rates'), ChargeTimesRate),
    )


@dataclass
class NoParkingTime:
  """Restricted no-parking time window for a parking segment."""

  space_type: int | None = None
  service_day: ServiceDay | None = None
  start_time: str | None = None
  end_time: str | None = None

  @classmethod
  def from_dict(cls, payload: Mapping[str, Any]) -> 'NoParkingTime':
    return cls(
        space_type=payload.get('SpaceType'),
        service_day=tdx_odata.parse_optional(
            payload.get('ServiceDay'), ServiceDay
        ),
        start_time=payload.get('StartTime'),
        end_time=payload.get('EndTime'),
    )


@dataclass
class CurbParkingSegmentChargeTime:
  """Charge times and restrictions for one on-street parking segment."""

  parking_segment_id: str | None = None
  parking_segment_name: NameType | None = None
  charge_times: list[ChargeTimes] = field(default_factory=list)
  has_no_parking_time: int | None = None
  no_parking_times: list[NoParkingTime] = field(default_factory=list)

  @classmethod
  def from_dict(
      cls, payload: Mapping[str, Any]
  ) -> 'CurbParkingSegmentChargeTime':
    return cls(
        parking_segment_id=payload.get('ParkingSegmentID'),
        parking_segment_name=tdx_odata.parse_optional(
            payload.get('ParkingSegmentName'), NameType
        ),
        charge_times=tdx_odata.parse_list(
            payload.get('ChargeTimes'), ChargeTimes
        ),
        has_no_parking_time=payload.get('HasNoParkingTime'),
        no_parking_times=tdx_odata.parse_list(
            payload.get('NoParkingTimes'), NoParkingTime
        ),
    )


@dataclass
class ParkingSegmentChargeTimeResponse:
  """Top-level TDX `ParkingWrapper` response for `ParkingSegmentChargeTime`."""

  src_update_time: str | None = None
  src_update_interval: int | None = None
  update_time: str | None = None
  update_interval: int | None = None
  authority_code: str | None = None
  version_id: int | None = None
  curb_parking_segment_charge_times: list[CurbParkingSegmentChargeTime] = field(
      default_factory=list
  )
  count: int | None = None

  @classmethod
  def from_dict(
      cls, payload: Mapping[str, Any]
  ) -> 'ParkingSegmentChargeTimeResponse':
    metadata = tdx_odata.wrapper_metadata_from_dict(payload)
    return cls(
        curb_parking_segment_charge_times=tdx_odata.parse_list(
            payload.get('CurbParkingSegmentChargeTimes'),
            CurbParkingSegmentChargeTime,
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
  """Builds validated OData query parameters for the TDX parking API."""
  return tdx_odata.build_query_params(
      select=select,
      filter_expr=filter_expr,
      order_by=order_by,
      top=top,
      skip=skip,
      count=count,
      output_format=output_format,
  )


def fetch_parking_segment_charge_times(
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
) -> ParkingSegmentChargeTimeResponse:
  """Fetches on-street parking segment charge times and returns dataclasses."""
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
      resource_label='TDX parking request',
  )
  return ParkingSegmentChargeTimeResponse.from_dict(payload)


def build_parser() -> argparse.ArgumentParser:
  """Constructs the CLI argument parser."""
  return tdx_odata.build_odata_parser(
      description=(
          'Fetch TDX on-street parking segment charge times '
          '(ParkingSegmentChargeTime).'
      ),
      supported_cities=SUPPORTED_CITIES,
      select_example='ParkingSegmentID,HasNoParkingTime',
      filter_example='HasNoParkingTime eq 0',
      order_example='ParkingSegmentID desc',
      default_city=DEFAULT_CITY,
      default_top=DEFAULT_TOP,
  )


def main(argv: Sequence[str] | None = None) -> int:
  return tdx_odata.run_odata_cli(
      argv, build_parser(), fetch_parking_segment_charge_times
  )


if __name__ == '__main__':
  sys.exit(main())
