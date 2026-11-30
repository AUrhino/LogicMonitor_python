#!/usr/bin/env python3
"""Create a LogicMonitor device using REST API v3 and LMv1 authentication."""
import argparse
import base64
import hashlib
import hmac
import json
import os
import shlex
import sys
import time

import requests
from dotenv import load_dotenv

__version__ = "1.0.0"
RESOURCE_PATH = "/device/devices"


def positive_int(value):
    try:
        result = int(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("Must be an integer.") from exc
    if result <= 0:
        raise argparse.ArgumentTypeError("Must be a positive integer.")
    return result


def nonnegative_int(value):
    try:
        result = int(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("Must be an integer.") from exc
    if result < 0:
        raise argparse.ArgumentTypeError("Must be zero or greater.")
    return result


def parse_properties(raw):
    """Parse key:value,key2:'value 2'; quoted values may contain commas."""
    if not raw:
        return []
    lexer = shlex.shlex(raw, posix=True)
    lexer.whitespace = ","
    lexer.whitespace_split = True
    lexer.commenters = ""
    try:
        pairs = list(lexer)
    except ValueError as exc:
        raise ValueError(f"Invalid property quoting: {exc}") from exc

    result = {}
    for pair in pairs:
        if ":" not in pair:
            raise ValueError(f"Invalid property {pair!r}; expected key:value.")
        key, value = pair.split(":", 1)
        key, value = key.strip(), value.strip()
        if not key or not value:
            raise ValueError(f"Invalid property {pair!r}; key and value cannot be empty.")
        if key in result:
            raise ValueError(f"Duplicate property key: {key!r}.")
        if key.lower().startswith(("system.", "auto.")):
            raise ValueError(f"{key!r} is not a custom property; use custom property names.")
        result[key] = value
    return [{"name": key, "value": value} for key, value in result.items()]


def parse_args(argv=None):
    parser = argparse.ArgumentParser(
        description=f"Create a LogicMonitor device (version {__version__}).",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Examples:\n"
            "  python3 New_LMDevice.py --name web01 --ip 192.0.2.10 --collector-id 12\n"
            "  python3 New_LMDevice.py --name web01 --ip 192.0.2.10 --collector-id 12 --abcg-id 7\n"
            "  python3 New_LMDevice.py --name web01 --ip 192.0.2.10 --collector-id 12 "
            "--properties \"environment:prod,owner:'Platform Team'\" --dry-run"
        ),
    )
    parser.add_argument("--version", action="version", version=__version__)
    parser.add_argument("--name", required=True, help="LogicMonitor device display name.")
    parser.add_argument("--ip", required=True, help="IP address or DNS name used for monitoring (API name field).")
    parser.add_argument("--collector-id", "--collector_id", dest="collector_id",
                        required=True, type=positive_int, help="Preferred Collector ID.")
    parser.add_argument("--abcg-id", "--abcg_id", dest="abcg_id", type=positive_int,
                        help="Optional Auto Balanced Collector Group ID.")
    parser.add_argument("--properties", default="",
                        help="Optional custom properties: key:value,key2:'value 2'.")
    parser.add_argument("--device-group-ids", default="",
                        help="Optional comma-separated resource group IDs.")
    parser.add_argument("--description", help="Optional device description.")
    parser.add_argument("--dry-run", action="store_true",
                        help="Print the JSON payload without making an API request.")
    parser.add_argument("--debug", action="store_true",
                        help="Show request URL, payload and HTTP status (never credentials).")
    return parser.parse_args(argv)


def build_payload(args):
    if not args.name.strip() or not args.ip.strip():
        raise ValueError("--name and --ip cannot be empty.")
    payload = {
        "displayName": args.name.strip(),
        "name": args.ip.strip(),
        "preferredCollectorId": args.collector_id,
    }
    if args.abcg_id is not None:
        payload["autoBalancedCollectorGroupId"] = args.abcg_id
    properties = parse_properties(args.properties)
    if properties:
        payload["customProperties"] = properties
    if args.device_group_ids:
        group_ids = [positive_int(part.strip())
                     for part in args.device_group_ids.split(",") if part.strip()]
        if not group_ids:
            raise ValueError("--device-group-ids must contain at least one ID.")
        payload["hostGroupIds"] = ",".join(map(str, dict.fromkeys(group_ids)))
    if args.description:
        payload["description"] = args.description
    return payload


def make_headers(access_id, access_key, method, path, body):
    epoch = str(int(time.time() * 1000))
    sign_text = method + epoch + body + path
    digest = hmac.new(access_key.encode("utf-8"),
                      sign_text.encode("utf-8"), hashlib.sha256).hexdigest()
    signature = base64.b64encode(digest.encode("ascii")).decode("ascii")
    return {
        "Accept": "application/json",
        "Content-Type": "application/json",
        "X-Version": "3",
        "Authorization": f"LMv1 {access_id}:{signature}:{epoch}",
    }


def main(argv=None):
    load_dotenv()
    args = parse_args(argv)
    try:
        payload = build_payload(args)
    except (ValueError, argparse.ArgumentTypeError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    body = json.dumps(payload, separators=(",", ":"), ensure_ascii=False)
    company = (os.getenv("COMPANY") or "").strip()
    url = f"https://{company}.logicmonitor.com/santaba/rest{RESOURCE_PATH}"

    if args.dry_run:
        print(json.dumps(payload, indent=2, ensure_ascii=False))
        print("Dry run: no API request sent.")
        return 0

    access_id = os.getenv("ACCESS_ID")
    access_key = os.getenv("ACCESS_KEY")
    missing = [key for key, value in (
        ("COMPANY", company), ("ACCESS_ID", access_id), ("ACCESS_KEY", access_key)
    ) if not value]
    if missing:
        print("Error: missing environment variable(s): " + ", ".join(missing), file=sys.stderr)
        return 2
    if any(ch not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-" for ch in company):
        print("Error: COMPANY must be a LogicMonitor account subdomain.", file=sys.stderr)
        return 2

    headers = make_headers(access_id, access_key, "POST", RESOURCE_PATH, body)
    if args.debug:
        print(f"[DEBUG] POST {url}")
        print(f"[DEBUG] Payload: {json.dumps(payload, ensure_ascii=False)}")
    try:
        response = requests.post(url, data=body.encode("utf-8"), headers=headers, timeout=30)
    except requests.RequestException as exc:
        print(f"Error: API request failed: {exc}", file=sys.stderr)
        return 1

    if args.debug:
        print(f"[DEBUG] HTTP {response.status_code}")
    try:
        result = response.json()
    except ValueError:
        print(f"Error: HTTP {response.status_code}; non-JSON response: "
              f"{response.text[:500]}", file=sys.stderr)
        return 1

    if not response.ok or (isinstance(result, dict) and result.get("status") not in (None, 200)):
        detail = result.get("errmsg") or result.get("errorMessage") or result.get("message") if isinstance(result, dict) else result
        print(f"Error: HTTP {response.status_code}: {detail}", file=sys.stderr)
        return 1

    data = result.get("data", result) if isinstance(result, dict) else result
    if not isinstance(data, dict) or data.get("id") is None:
        print("Error: API response did not contain a created device ID.", file=sys.stderr)
        if args.debug:
            print(json.dumps(result, indent=2, ensure_ascii=False))
        return 1

    print(f"Created device: {data.get('displayName', args.name)} "
          f"(ID: {data['id']}, address: {data.get('name', args.ip)})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
