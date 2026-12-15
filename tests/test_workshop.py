import contextlib
import io
import json
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest.mock import MagicMock, patch

from workshop import prepare_search, synthetic_lab


WORKSPACE = "22222222-2222-2222-2222-222222222222"
LAKEHOUSE = "33333333-3333-3333-3333-333333333333"
SHORTCUT = "synthetic_files"
PREFIX = "lab-8d01fa7c"
ENDPOINT = "https://example-search-lab.search.windows.net"
ARGS = {
    "--search-service-id": "/subscriptions/11111111-1111-1111-1111-111111111111"
    "/resourceGroups/rg-search-lab/providers/Microsoft.Search/searchServices/example-search-lab",
    "--workspace-id": WORKSPACE,
    "--lakehouse-id": LAKEHOUSE,
    "--shortcut": SHORTCUT,
    "--lab-prefix": PREFIX,
}


class FixtureTests(unittest.TestCase):
    def test_repeatable_snapshots_and_no_overwrite(self):
        with tempfile.TemporaryDirectory() as temp:
            left, right = (Path(temp) / name for name in ("left", "right"))
            synthetic_lab.generate(left)
            synthetic_lab.generate(right)

            def read_snapshot(root, stage):
                return {p.name: p.read_bytes() for p in (root / stage).glob("*.txt")}

            initial = {
                "update.txt": b"orchard copper lantern\n",
                "rename.txt": b"harbor quartz compass\n",
                "delete.txt": b"meadow silver kite\n",
            }
            added = {**initial, "update.txt": b"orchard amber lantern\n", "new.txt": b"alpine violet map\n"}
            renamed = {**added, "renamed.txt": added["rename.txt"]}
            del renamed["rename.txt"]
            deleted = {name: text for name, text in renamed.items() if name != "delete.txt"}
            for stage, expected in zip(("initial", "add-update", "rename", "delete"),
                                       (initial, added, renamed, deleted)):
                with self.subTest(stage=stage):
                    self.assertEqual(read_snapshot(left, stage), expected)
                    self.assertEqual(read_snapshot(right, stage), expected)
            with self.assertRaises(FileExistsError):
                synthetic_lab.generate(left)
            self.assertEqual(read_snapshot(left, "initial"), initial)

    @staticmethod
    def initial_rows():
        return [
            {"id": key, "metadata_storage_name": name,
             "metadata_storage_path": f"https://example.test/lab/Files/{SHORTCUT}/{name}",
             "content": text}
            for key, name, text in (
                ("update-key", "update.txt", "orchard copper lantern\n"),
                ("rename-key", "rename.txt", "harbor quartz compass"),
                ("delete-key", "delete.txt", "meadow silver kite"),
            )
        ]

    def test_checker_accepts_full_export_and_detects_stale_results(self):
        export = {"@odata.count": 3, "value": self.initial_rows()}
        self.assertEqual(synthetic_lab.check_export(export, "initial", SHORTCUT), [])
        self.assertCountEqual(
            synthetic_lab.check_export(export, "delete", SHORTCUT),
            ["Incorrect or stale content: update.txt", "Unexpected or stale file: rename.txt",
             "Unexpected or stale file: delete.txt", "Missing file: new.txt", "Missing file: renamed.txt"],
        )

    def test_checker_rejects_partial_and_malformed_exports(self):
        export = {"@odata.count": 4, "value": self.initial_rows()}
        with self.assertRaisesRegex(ValueError, "complete"):
            synthetic_lab.check_export(export, "initial", SHORTCUT)
        export["@odata.count"] = 3
        export["@odata.nextLink"] = "https://example.test/next"
        with self.assertRaisesRegex(ValueError, "complete"):
            synthetic_lab.check_export(export, "initial", SHORTCUT)
        del export["@odata.nextLink"]
        rows = export["value"]
        rows[0]["metadata_storage_path"] = rows[0]["metadata_storage_path"].replace(SHORTCUT, "other")
        rows[2] = rows[1]
        errors = synthetic_lab.check_export(export, "initial", SHORTCUT)
        self.assertIn("Row 1: path does not match the file at the shortcut root.", errors)
        self.assertIn("Row 3: duplicate file name or key.", errors)
        self.assertIn("Missing file: delete.txt", errors)


class SearchSetupTests(unittest.TestCase):
    def run_cli(self, values=None, flags=()):
        args = [part for pair in (ARGS if values is None else values).items() for part in pair]
        with contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(io.StringIO()) as err:
            code = prepare_search.main(args + list(flags))
        return code, out.getvalue(), err.getvalue()

    def test_bad_targets_and_unconfirmed_apply_fail_before_auth(self):
        invalid = (
            ("--search-service-id", "https://example.test"),
            ("--search-service-id", ARGS["--search-service-id"].replace("example", "e-xample")),
            ("--workspace-id", "0" * 36),
            ("--lakehouse-id", "33333333333333333333333333333333"),
            ("--shortcut", "Files/synthetic_files"),
            ("--shortcut", "%2e%2e"),
            ("--lab-prefix", "shared-index"),
            ("--lab-prefix", "lab-abc--def"),
        )
        with patch.object(prepare_search, "search_token") as token:
            for flag, value in invalid:
                with self.subTest(flag=flag, value=value), self.assertRaises(SystemExit) as error:
                    self.run_cli({**ARGS, flag: value}, flags=("--apply", "--confirm-synthetic-only"))
                self.assertEqual(error.exception.code, 2)
            with self.assertRaises(SystemExit) as error:
                self.run_cli(flags=("--apply",))
            self.assertEqual(error.exception.code, 2)
            token.assert_not_called()

    def test_preview_is_offline_and_scoped(self):
        with patch.object(prepare_search, "search_token") as token, \
             patch.object(prepare_search.urllib.request, "build_opener") as opener:
            code, out, err = self.run_cli()
        token.assert_not_called()
        opener.assert_not_called()
        self.assertEqual((code, err), (0, ""))
        index, source, indexer = json.loads(out)["requests"]
        self.assertEqual(source["body"]["type"], "onelake")
        self.assertEqual(source["body"]["credentials"], {"connectionString": f"ResourceId={WORKSPACE}"})
        self.assertEqual(source["body"]["container"], {"name": LAKEHOUSE, "query": SHORTCUT})
        self.assertEqual(indexer["body"]["dataSourceName"], source["body"]["name"])
        self.assertEqual(indexer["body"]["targetIndexName"], index["body"]["name"])
        self.assertIs(indexer["body"]["disabled"], True)
        self.assertNotIn("schedule", indexer["body"])
        self.assertNotIn("dataDeletionDetectionPolicy", source["body"])
        for request, collection in zip((index, source, indexer), ("indexes", "datasources", "indexers")):
            name = request["body"]["name"]
            self.assertEqual(request["url"], f"{ENDPOINT}/{collection}('{name}')?api-version=2025-09-01")
            self.assertEqual(request["method"], "PUT")
            self.assertEqual(request["headers"]["If-none-match"], "*")
            self.assertNotIn("Authorization", request["headers"])

    def apply_with(self, effects):
        with patch.object(prepare_search, "search_token", return_value="fake-token"), \
             patch.object(prepare_search.urllib.request, "build_opener") as build_opener:
            opener = build_opener.return_value
            opener.open.side_effect = effects
            result = self.run_cli(flags=("--apply", "--confirm-synthetic-only"))
        return result, [call.args[0] for call in opener.open.call_args_list]

    @staticmethod
    def created():
        response = MagicMock()
        response.__enter__.return_value.status = 201
        return response

    def test_collision_at_any_write_stops_without_overwrite(self):
        for position, status in ((0, 409), (1, 412), (2, 412)):
            with self.subTest(position=position):
                collision = urllib.error.HTTPError(ENDPOINT, status, "Conflict", {}, None)
                (code, _, err), requests = self.apply_with([self.created()] * position + [collision])
                self.assertEqual(code, 1)
                self.assertEqual(len(requests), position + 1)
                self.assertIn(f"HTTP {status}", err)
                confirmed = [f"indexes/{PREFIX}-index", f"datasources/{PREFIX}-datasource"][:position]
                self.assertIn(f"Confirmed created: {', '.join(confirmed) or 'none'}\n", err)
                for request in requests:
                    self.assertEqual(request.get_method(), "PUT")
                    self.assertEqual(request.get_header("If-none-match"), "*")
                    self.assertEqual(request.get_header("Authorization"), "Bearer fake-token")

    def test_timeout_reports_uncertain_creation_and_does_not_retry(self):
        (code, _, err), requests = self.apply_with([self.created(), TimeoutError()])
        self.assertEqual((code, len(requests)), (1, 2))
        self.assertIn(f"Stopped at datasources/{PREFIX}-datasource", err)
        self.assertIn("creation not confirmed", err)
        self.assertIn(f"Confirmed created: indexes/{PREFIX}-index", err)

    def test_apply_creates_only_previewed_objects(self):
        (code, out, err), requests = self.apply_with([self.created()] * 3)
        self.assertEqual((code, err, len(requests)), (0, "", 3))
        self.assertIn("No indexing run was requested", out)
        _, preview, _ = self.run_cli()
        for request, planned in zip(requests, json.loads(preview)["requests"]):
            self.assertEqual(request.full_url, planned["url"])
            self.assertEqual(json.loads(request.data), planned["body"])
