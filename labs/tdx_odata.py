"""Shared OData URL, query, response parsing, and CLI helpers for TDX APIs."""

import argparse
from collections.abc import Callable, Mapping, Sequence
from dataclasses import asdict
import json
from pprint import pprint
import sys
from typing import Any, Protocol, TypeVar
from urllib.parse import quote
import requests

try:
  from . import auth_tdx
except ImportError:
  import auth_tdx

DEFAULT_CITY = 'Taipei'
DEFAULT_TOP = 30
DEFAULT_FORMAT = 'JSON'


class _FromDictModel(Protocol):
  """Protocol for dataclasses constructible from an API dictionary."""

  @classmethod
  def from_dict(cls, payload: Mapping[str, Any]) -> Any: ...


_ModelT = TypeVar('_ModelT', bound=_FromDictModel)
_ResponseT = TypeVar('_ResponseT')


def parse_optional(raw: Any, model_cls: type[_ModelT]) -> _ModelT | None:
  """Converts a mapping into `model_cls` or returns `None`."""
  if isinstance(raw, Mapping):
    return model_cls.from_dict(raw)
  return None


def parse_list(raw: Any, model_cls: type[_ModelT]) -> list[_ModelT]:
  """Converts a list of mappings into a list of `model_cls` instances."""
  if not isinstance(raw, list):
    return []
  return [model_cls.from_dict(item) for item in raw if isinstance(item, Mapping)]


def wrapper_metadata_from_dict(payload: Mapping[str, Any]) -> dict[str, Any]:
  """Extracts common TDX `ParkingWrapper` metadata fields."""
  return {
      'src_update_time': payload.get('SrcUpdateTime'),
      'src_update_interval': payload.get('SrcUpdateInterval'),
      'update_time': payload.get('UpdateTime'),
      'update_interval': payload.get('UpdateInterval'),
      'authority_code': payload.get('AuthorityCode'),
      'version_id': payload.get('VersionID'),
      'count': payload.get('Count'),
  }


def build_city_url(base_url: str, city: str = DEFAULT_CITY) -> str:
  """Builds a city-scoped TDX endpoint URL with basic path safety checks."""
  city_clean = city.strip()
  if not city_clean:
    raise ValueError('city must not be empty.')
  if '/' in city_clean or '\\' in city_clean:
    raise ValueError(f'Invalid city path value: {city!r}')
  return f"{base_url.rstrip('/')}/{quote(city_clean, safe='')}"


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
  """Builds validated OData query parameters for TDX REST APIs."""
  params: dict[str, str | int] = {'$format': output_format}
  text_options = (
      ('$select', select),
      ('$filter', filter_expr),
      ('$orderby', order_by),
  )
  for key, value in text_options:
    if value is not None and value.strip():
      params[key] = value.strip()

  if top is not None:
    if top < 0:
      raise ValueError('top must be non-negative.')
    params['$top'] = top

  if skip is not None:
    if skip < 0:
      raise ValueError('skip must be non-negative.')
    params['$skip'] = skip

  if count is not None:
    params['$count'] = 'true' if count else 'false'

  return params


def fetch_tdx_json(
    url: str,
    *,
    params: Mapping[str, str | int],
    access_token: str | None = None,
    log_key: bool = True,
    resource_label: str = 'TDX request',
) -> Mapping[str, Any]:
  """Executes an authenticated GET request to TDX and validates a JSON object."""
  token = access_token or auth_tdx.authenticate_from_env(log_key=log_key)
  headers = auth_tdx.Data(token).get_data_header(accept='application/json')

  response = requests.get(
      url,
      headers=headers,
      params=params,
      timeout=auth_tdx.REQUEST_TIMEOUT_SECONDS,
  )
  if not response.ok:
    detail = auth_tdx.extract_error_detail(response)
    raise RuntimeError(
        f'{resource_label} failed ({response.status_code}): {detail}'
    )

  try:
    payload = response.json()
  except ValueError as exc:
    raise RuntimeError(
        f'{resource_label} returned non-JSON response ({response.status_code}).'
    ) from exc

  if not isinstance(payload, Mapping):
    raise RuntimeError(
        f'Unexpected {resource_label} payload type: expected JSON object.'
    )
  return payload


def _non_negative_int(raw: str) -> int:
  value = int(raw)
  if value < 0:
    raise argparse.ArgumentTypeError(f'must be non-negative, got {raw}')
  return value


def build_odata_parser(
    *,
    description: str,
    supported_cities: Sequence[str],
    select_example: str,
    filter_example: str,
    order_example: str,
    default_city: str = DEFAULT_CITY,
    default_top: int = DEFAULT_TOP,
) -> argparse.ArgumentParser:
  """Constructs a standard CLI parser for city-scoped TDX OData APIs."""
  parser = argparse.ArgumentParser(description=description)
  parser.add_argument(
      '--city',
      default=default_city,
      help=(
          f'Target city path parameter (default: {default_city}). '
          f"Swagger cities: {', '.join(supported_cities)}."
      ),
  )
  parser.add_argument(
      '--select',
      default=None,
      help=f'OData $select field projection (e.g. {select_example}).',
  )
  parser.add_argument(
      '--filter',
      dest='filter_expr',
      default=None,
      help=f'OData $filter expression (e.g. "{filter_example}").',
  )
  parser.add_argument(
      '--order',
      '--orderby',
      dest='order_by',
      default=None,
      help=f'OData $orderby expression (e.g. "{order_example}").',
  )
  parser.add_argument(
      '--top',
      type=_non_negative_int,
      default=default_top,
      help=f'OData $top maximum number of records (default: {default_top}).',
  )
  parser.add_argument(
      '--skip',
      type=_non_negative_int,
      default=None,
      help='OData $skip number of records to omit.',
  )
  parser.add_argument(
      '--count',
      action=argparse.BooleanOptionalAction,
      default=None,
      help='Include total record count via OData $count=true/--no-count.',
  )
  parser.add_argument(
      '--json',
      action='store_true',
      dest='as_json',
      help='Output parsed dataclasses serialized as JSON instead of pprint.',
  )
  return parser


def run_odata_cli(
    argv: Sequence[str] | None,
    parser: argparse.ArgumentParser,
    fetch_fn: Callable[..., _ResponseT],
) -> int:
  """Parses OData CLI arguments, invokes `fetch_fn`, and formats output."""
  args = parser.parse_args(argv)
  try:
    result = fetch_fn(
        city=args.city,
        select=args.select,
        filter_expr=args.filter_expr,
        order_by=args.order_by,
        top=args.top,
        skip=args.skip,
        count=args.count,
        log_key=not args.as_json,
    )
  except (ValueError, RuntimeError, requests.RequestException) as exc:
    print(f'Error: {exc}', file=sys.stderr)
    return 1

  try:
    if args.as_json:
      print(json.dumps(asdict(result), ensure_ascii=False, indent=2))
    else:
      pprint(result)
  except BrokenPipeError:
    return 0
  return 0
