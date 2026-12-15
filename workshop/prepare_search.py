"""Preview or create three Azure AI Search objects for an existing synthetic lab."""

import argparse
import http.client
import json
import re
import shutil
import subprocess
import sys
import urllib.error
import urllib.request
import uuid
from dataclasses import dataclass


API_VERSION = "2025-09-01"
CREATE_HEADERS = {"If-None-Match": "*", "Prefer": "return=representation"}
SERVICE_ID = re.compile(
    r"/subscriptions/(?P<subscription>[^/]+)/resourceGroups/(?P<group>[a-z0-9_.()-]{1,90})"
    r"/providers/Microsoft\.Search/searchServices/(?P<service>[a-z0-9-]+)",
    re.IGNORECASE | re.ASCII,
)


def guid(text: str) -> str:
    try:
        value = uuid.UUID(text)
    except ValueError:
        raise argparse.ArgumentTypeError("expected a nonzero, hyphenated GUID") from None
    if not value.int or str(value) != text.lower():
        raise argparse.ArgumentTypeError("expected a nonzero, hyphenated GUID")
    return str(value)


def service_target(text: str) -> tuple[str, str]:
    match = SERVICE_ID.fullmatch(text)
    if not match or match["group"].endswith("."):
        raise argparse.ArgumentTypeError("expected the full Azure Search service resource ID")
    service = match["service"]
    if not re.fullmatch(r"[a-z0-9]{2}(?:[a-z0-9-]{0,57}[a-z0-9])?", service) or "--" in service:
        raise argparse.ArgumentTypeError("invalid Azure Search service name in resource ID")
    return guid(match["subscription"]), f"https://{service}.search.windows.net"


def shortcut_name(text: str) -> str:
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", text):
        raise argparse.ArgumentTypeError("expected a single shortcut name (1-64 letters, digits, '_' or '-')")
    return text


def lab_prefix(text: str) -> str:
    if not re.fullmatch(r"lab-[a-z0-9][a-z0-9-]{2,43}[a-z0-9]", text) or "--" in text:
        raise argparse.ArgumentTypeError("expected a unique lab- prefix (8-49 lowercase letters, digits or '-')")
    return text


@dataclass(frozen=True)
class Creation:
    collection: str
    name: str
    definition: dict[str, object]

    def body(self) -> dict[str, object]:
        return {"name": self.name, **self.definition}

    def request(self, endpoint: str, headers: dict[str, str]) -> urllib.request.Request:
        return urllib.request.Request(
            f"{endpoint}/{self.collection}('{self.name}')?api-version={API_VERSION}",
            data=json.dumps(self.body()).encode("utf-8"),
            headers={**headers, **CREATE_HEADERS, "Content-Type": "application/json"},
            method="PUT",
        )

    def preview(self, endpoint: str) -> dict[str, object]:
        request = self.request(endpoint, {})
        return {
            "method": request.get_method(),
            "url": request.full_url,
            "headers": dict(request.header_items()),
            "body": self.body(),
        }

    def label(self) -> str:
        return f"{self.collection}/{self.name}"


def build_plan(workspace: str, lakehouse: str, shortcut: str, prefix: str) -> list[Creation]:
    index = f"{prefix}-index"
    source = f"{prefix}-datasource"
    return [
        Creation("indexes", index, {
            "fields": [
                {"name": "id", "type": "Edm.String", "key": True, "retrievable": True, "searchable": False},
                {"name": "content", "type": "Edm.String", "retrievable": True, "searchable": True},
                {"name": "metadata_storage_name", "type": "Edm.String", "retrievable": True,
                 "searchable": False, "filterable": True},
                {"name": "metadata_storage_path", "type": "Edm.String", "retrievable": True,
                 "searchable": False, "filterable": True},
            ],
        }),
        Creation("datasources", source, {
            "type": "onelake",
            "credentials": {"connectionString": f"ResourceId={workspace}"},
            "container": {"name": lakehouse, "query": shortcut},
        }),
        Creation("indexers", f"{prefix}-indexer", {
            "dataSourceName": source,
            "targetIndexName": index,
            "disabled": True,
            "parameters": {
                "base64EncodeKeys": True,
                "configuration": {"indexedFileNameExtensions": ".txt", "dataToExtract": "contentAndMetadata"},
            },
        }),
    ]


def search_token(subscription: str) -> str:
    cli = shutil.which("az")
    if not cli:
        raise RuntimeError("Azure CLI is required for --apply.")
    try:
        output = subprocess.run(
            [cli, "account", "get-access-token", "--subscription", subscription,
             "--resource", "https://search.azure.com", "--query", "accessToken", "--output", "tsv",
             "--only-show-errors"],
            check=True, capture_output=True, text=True, timeout=60,
        )
    except subprocess.CalledProcessError as error:
        raise RuntimeError(
            f"Azure CLI authentication failed (exit {error.returncode}). "
            "Check az login and access to the named subscription."
        ) from None
    except subprocess.TimeoutExpired:
        raise RuntimeError("Azure CLI authentication timed out.") from None
    token = output.stdout.strip()
    if not re.fullmatch(r"[A-Za-z0-9._~+/-]+=*", token):
        raise RuntimeError("Azure CLI did not return a usable Search access token.")
    return token


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def apply_plan(endpoint: str, plan: list[Creation], token: str) -> int:
    opener = urllib.request.build_opener(NoRedirect())
    confirmed = []
    for creation in plan:
        label = creation.label()
        request_id = str(uuid.uuid4())
        try:
            request = creation.request(endpoint, {
                "Authorization": f"Bearer {token}",
                "x-ms-client-request-id": request_id,
            })
            with opener.open(request, timeout=30) as response:
                status = response.status
            if status != 201:
                failure = f"expected HTTP 201, received {status}; creation not confirmed"
            else:
                confirmed.append(label)
                print(f"Created {label}", flush=True)
                continue
        except urllib.error.HTTPError as error:
            error.close()
            status = error.code
            if status in (409, 412):
                failure = f"collision or conflict (HTTP {status}); refused to replace the object"
            elif status in (401, 403):
                failure = f"access denied (HTTP {status}); check Search role, auth mode, and network access"
            elif status == 408 or status >= 500:
                failure = f"HTTP {status}; creation not confirmed"
            else:
                failure = f"request rejected (HTTP {status})"
        except (OSError, http.client.HTTPException) as error:
            failure = f"{type(error).__name__} contacting Search; creation not confirmed"
        except KeyboardInterrupt:
            failure = "interrupted; creation not confirmed"
        print(f"Stopped at {label}: {failure}. Request ID: {request_id}", file=sys.stderr)
        print(f"Confirmed created: {', '.join(confirmed) or 'none'}", file=sys.stderr)
        print("No further requests or rollback. Inspect the lab inventory before retrying.", file=sys.stderr)
        return 1
    print("The indexer is disabled and has no schedule. No indexing run was requested.")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--search-service-id", required=True, type=service_target)
    parser.add_argument("--workspace-id", required=True, type=guid)
    parser.add_argument("--lakehouse-id", required=True, type=guid)
    parser.add_argument("--shortcut", required=True, type=shortcut_name)
    parser.add_argument("--lab-prefix", required=True, type=lab_prefix)
    parser.add_argument("--apply", action="store_true", help="Create only; default is an offline dry run.")
    parser.add_argument("--confirm-synthetic-only", action="store_true",
                        help="Attest that the named shortcut contains only synthetic data.")
    args = parser.parse_args(argv)
    if args.apply and not args.confirm_synthetic_only:
        parser.error("--apply requires --confirm-synthetic-only")
    subscription, endpoint = args.search_service_id
    plan = build_plan(args.workspace_id, args.lakehouse_id, args.shortcut, args.lab_prefix)
    if not args.apply:
        print(json.dumps({"mode": "dry-run", "subscription": subscription,
                          "requests": [creation.preview(endpoint) for creation in plan]}, indent=2))
        return 0
    try:
        token = search_token(subscription)
    except (OSError, RuntimeError) as error:
        print(f"Authentication: {error} No Search objects attempted.", file=sys.stderr)
        return 1
    return apply_plan(endpoint, plan, token)


if __name__ == "__main__":
    sys.exit(main())
