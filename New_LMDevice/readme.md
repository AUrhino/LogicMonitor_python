
# New_LMDevice.py

Create a LogicMonitor device (resource) via **REST API v3** using the LMv1 authentication
style from `Get-LMDevices.py`.

## Requirements

- Python 3.8+
- Dependencies: `requests`, `python-dotenv`
- An LMv1 API token with permission to create devices and access the applicable Collectors and groups.

Install:

```bash
python3 -m pip install requests python-dotenv
```

Create a `.env` file alongside the script (or set the same environment variables
in your terminal):

```dotenv
COMPANY=yourcompany
ACCESS_ID=your_lmv1_access_id
ACCESS_KEY=your_lmv1_access_key
```

Do **not** commit `.env` or credentials to source control.

## Examples

Basic device using a specific Collector:

```bash
python3 New_LMDevice.py --name web01 --ip 192.0.2.10 --collector-id 12
```

Associate the new device with an Auto Balanced Collector Group (ABCG):

```bash
python3 New_LMDevice.py --name web01 --ip 192.0.2.10 --collector-id 12 --abcg-id 7
```

Provide custom properties using a comma-delimited `key:value` format:

```bash
python3 New_LMDevice.py --name web01 --ip 192.0.2.10 --collector-id 12   --properties "environment:prod,owner:'Platform Team'"
```

Quoted values can contain commas:

```bash
python3 New_LMDevice.py --name web01 --ip 192.0.2.10 --collector-id 12   --properties "environment:prod,notes:'Sydney, NSW'"
```

ABCG, custom properties, resource group membership and description:

```bash
python3 New_LMDevice.py --name web01 --ip 192.0.2.10 --collector-id 12   --abcg-id 7 --device-group-ids 16,4   --description "Production web server"   --properties "environment:prod,owner:'Platform Team'"
```

Safely preview the JSON payload **without credentials or API calls**:

```bash
python3 New_LMDevice.py --name web01 --ip 192.0.2.10 --collector-id 12   --properties "key:value,key2:'value 2'" --dry-run
```

Troubleshoot a real create request (prints the URL, payload and HTTP status):

```bash
python3 New_LMDevice.py --name web01 --ip 192.0.2.10 --collector-id 12 --debug
```

> `--debug` prints the payload, which may include sensitive custom property values.
> Avoid debug mode when passing passwords or tokens in properties.

## Arguments

| Argument | Required | Description |
| --- | --- | --- |
| `--name` | Yes | Device display name (`displayName`). |
| `--ip` | Yes | Monitored address or hostname (`name` in the API). |
| `--collector-id` | Yes | Preferred Collector ID (`preferredCollectorId`). |
| `--abcg-id` | No | Auto Balanced Collector Group ID (`autoBalancedCollectorGroupId`). |
| `--properties` | No | Comma-separated `key:value` pairs; supports quoted values. |
| `--device-group-ids` | No | Comma-separated device/resource group IDs (`hostGroupIds`). |
| `--description` | No | Device description. |
| `--dry-run` | No | Print payload and exit, without network access. |
| `--debug` | No | Show request information, excluding auth headers. |
| `--version` | No | Show script version. |

The script sends a **single POST** request to `/santaba/rest/device/devices`.
The API requires `displayName`, `name` and `preferredCollectorId`. Even when
specifying `--abcg-id`, this script requires `--collector-id` to satisfy the
device creation schema. ABCG membership requests are represented by
`autoBalancedCollectorGroupId` and require a valid ABCG ID, not an ordinary
Collector Group ID. The assignment behaviour is subject to LogicMonitor
configuration and account permissions.

Custom properties are sent as `customProperties` objects, for example:

```json
{
  "customProperties": [
    {"name": "key", "value": "value"},
    {"name": "key2", "value": "value 2"}
  ]
}
```

Keys cannot be blank or duplicated; empty values are rejected. `system.*` and
`auto.*` properties are rejected because these are not custom property namespaces.
Names and property values must comply with your LogicMonitor account policies.

## API reference

- [LogicMonitor REST API Developer's Guide](https://www.logicmonitor.com/support/rest-api-developers-guide/overview/using-logicmonitors-rest-api)
- [REST API v3 Swagger documentation](https://www.logicmonitor.com/support/rest-api-v3-swagger-documentation)

Create Device: **POST `/device/devices`**, using an LMv1 signature for
`POST + epochMilliseconds + exactJsonBody + /device/devices`.

The script has been syntax-tested and its dry-run output has been checked.
No live creation call has been made against a LogicMonitor account.
