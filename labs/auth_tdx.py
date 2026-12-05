#!/usr/bin/env python3
"""Fetch sample TRA live train delay data from TDX using OIDC client credentials."""

import json
import os
from pprint import pprint
import sys
import requests

AUTH_URL = (
    'https://tdx.transportdata.tw/auth/realms/TDXConnect/'
    'protocol/openid-connect/token'
)
DATA_URL = (
    'https://tdx.transportdata.tw/api/basic/v2/Rail/TRA/'
    'LiveTrainDelay?$top=30&$format=JSON'
)
REQUEST_TIMEOUT_SECONDS = 30


class Auth:
  """Handles TDX OIDC client-credentials token requests."""

  def __init__(self, app_id: str, app_key: str, *, log_key: bool = True) -> None:
    self.app_id = app_id
    self.app_key = app_key
    if log_key:
      mask_app_id = '*' * len(app_id)
      mask_key = '*' * len(app_key)
      print(f'API key: {mask_key} ({mask_app_id})')

  def get_auth_headers(self) -> dict[str, str]:
    """Returns HTTP headers required by the TDX token endpoint."""
    return {'content-type': 'application/x-www-form-urlencoded'}

  def get_auth_data(self) -> dict[str, str]:
    """Returns form parameters for the OIDC client-credentials grant."""
    return {
        'grant_type': 'client_credentials',
        'client_id': self.app_id,
        'client_secret': self.app_key,
    }

  def get_access_token(self) -> str:
    """Requests an OIDC access token from TDX and validates the response."""
    auth_response = requests.post(
        AUTH_URL,
        headers=self.get_auth_headers(),
        data=self.get_auth_data(),
        timeout=REQUEST_TIMEOUT_SECONDS,
    )
    if not auth_response.ok:
      detail = extract_error_detail(auth_response)
      hint = (
          ' Verify TDX_APP_ID (Client Id) and TDX_APP_KEY (Client Secret) at'
          ' https://tdx.transportdata.tw/user/dataservice/key.'
          if auth_response.status_code in (400, 401)
          else ''
      )
      raise RuntimeError(
          f'TDX authentication failed ({auth_response.status_code}): '
          f'{detail}.{hint}'
      )

    try:
      auth_json = auth_response.json()
    except ValueError as exc:
      raise RuntimeError(
          'TDX authentication returned non-JSON response '
          f'({auth_response.status_code}).'
      ) from exc

    access_token = auth_json.get('access_token') if isinstance(auth_json, dict) else None
    if not isinstance(access_token, str) or not access_token:
      raise RuntimeError(
          'TDX authentication succeeded but response did not include '
          'access_token.'
      )
    return access_token


class Data:
  """Builds authenticated TDX API request headers."""

  def __init__(self, access_token: str) -> None:
    self.access_token = access_token

  def get_data_header(self, accept: str | None = None) -> dict[str, str]:
    """Returns HTTP headers with bearer authorization and gzip support."""
    headers = {
        'authorization': f'Bearer {self.access_token}',
        'Accept-Encoding': 'gzip',
    }
    if accept:
      headers['accept'] = accept
    return headers


def extract_error_detail(response: requests.Response) -> str:
  """Extracts a readable error description from an HTTP error response."""
  try:
    payload = response.json()
  except ValueError:
    return response.text.strip() or '<empty response>'

  if isinstance(payload, dict):
    error = payload.get('error')
    description = payload.get('error_description')
    if error and description:
      return f'{error}: {description}'
    if error:
      return str(error)
  return json.dumps(payload, ensure_ascii=False)


def load_credentials() -> tuple[str, str]:
  """Loads and validates TDX_APP_ID and TDX_APP_KEY from the environment."""
  app_id = os.environ.get('TDX_APP_ID', '').strip()
  app_key = os.environ.get('TDX_APP_KEY', '').strip()
  missing = [
      name
      for name, value in (('TDX_APP_ID', app_id), ('TDX_APP_KEY', app_key))
      if not value
  ]
  if missing:
    raise ValueError(
        f"Missing required environment variable(s): {', '.join(missing)}. "
        'See README.md for setup.'
    )
  return app_id, app_key


def authenticate_from_env(*, log_key: bool = True) -> str:
  """Loads credentials from environment variables and fetches an access token."""
  app_id, app_key = load_credentials()
  return Auth(app_id, app_key, log_key=log_key).get_access_token()


def main() -> int:
  try:
    access_token = authenticate_from_env()
    data = Data(access_token)
    data_response = requests.get(
        DATA_URL,
        headers=data.get_data_header(),
        timeout=REQUEST_TIMEOUT_SECONDS,
    )
    if not data_response.ok:
      detail = extract_error_detail(data_response)
      raise RuntimeError(
          f'TDX data request failed ({data_response.status_code}): {detail}'
      )
  except (ValueError, RuntimeError, requests.RequestException) as exc:
    print(f'Error: {exc}', file=sys.stderr)
    return 1

  print(data_response)
  try:
    pprint(data_response.json())
  except ValueError:
    pprint(data_response.text)
  return 0


if __name__ == '__main__':
  sys.exit(main())
