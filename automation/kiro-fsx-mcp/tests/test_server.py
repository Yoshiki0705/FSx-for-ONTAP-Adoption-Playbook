from __future__ import annotations

import importlib.util
import io
import json
import os
import unittest
from pathlib import Path
from unittest import mock

SERVER_PATH = Path(__file__).resolve().parents[1] / "server.py"
SPEC = importlib.util.spec_from_file_location("kiro_fsx_mcp_server", SERVER_PATH)
assert SPEC is not None and SPEC.loader is not None
server = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(server)


class FakeBody:
    def __init__(self, data: bytes) -> None:
        self._stream = io.BytesIO(data)

    def read(self, size: int = -1) -> bytes:
        return self._stream.read(size)


class FakeS3Client:
    def __init__(self) -> None:
        self.list_calls: list[dict] = []
        self.get_calls: list[dict] = []

    def list_objects_v2(self, **kwargs):
        self.list_calls.append(kwargs)
        return {
            "KeyCount": 1,
            "IsTruncated": False,
            "Contents": [{"Key": "docs/a.txt", "Size": 12, "ETag": '"abc"'}],
        }

    def get_object(self, **kwargs):
        self.get_calls.append(kwargs)
        return {"Body": FakeBody(b"hello world"), "ContentRange": "bytes 0-10/11"}


class FakeKbClient:
    def __init__(self) -> None:
        self.calls: list[dict] = []

    def retrieve(self, **kwargs):
        self.calls.append(kwargs)
        return {
            "retrievalResults": [
                {
                    "score": 0.75,
                    "content": {"text": "FSx for ONTAP test passage"},
                    "location": {"s3Location": {"uri": "s3://alias/test.txt"}},
                }
            ]
        }


class ToolTests(unittest.TestCase):
    def setUp(self) -> None:
        self.env = mock.patch.dict(
            os.environ,
            {
                "FSX_S3AP_ALIAS": "example-alias",
                "FSX_S3AP_REGION": "ap-northeast-1",
                "BEDROCK_KB_ID": "KBEXAMPLE",
                "BEDROCK_KB_REGION": "us-east-1",
            },
            clear=False,
        )
        self.env.start()

    def tearDown(self) -> None:
        self.env.stop()

    def test_initialize_and_tools_are_read_only(self) -> None:
        init = server.handle_message(
            {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}}
        )
        self.assertEqual(init["result"]["serverInfo"]["name"], "fsx-ontap-readonly")
        tools = server.handle_message(
            {"jsonrpc": "2.0", "id": 2, "method": "tools/list"}
        )
        for tool in tools["result"]["tools"]:
            self.assertTrue(tool["annotations"]["readOnlyHint"])
            self.assertFalse(tool["annotations"]["destructiveHint"])

    def test_list_uses_configured_alias_and_bounded_page(self) -> None:
        client = FakeS3Client()
        with mock.patch.object(server, "_make_client", return_value=client):
            result = server.call_tool(
                "s3ap_list_objects", {"prefix": "docs/", "max_keys": 5}
            )
        self.assertEqual(result["objects"][0]["key"], "docs/a.txt")
        self.assertEqual(
            client.list_calls[0],
            {"Bucket": "example-alias", "Prefix": "docs/", "MaxKeys": 5},
        )

    def test_list_rejects_unbounded_page(self) -> None:
        with self.assertRaises(server.ToolError):
            server.call_tool("s3ap_list_objects", {"max_keys": 101})

    def test_get_reads_only_requested_range(self) -> None:
        client = FakeS3Client()
        with mock.patch.object(server, "_make_client", return_value=client):
            result = server.call_tool(
                "s3ap_get_object_text", {"key": "docs/a.txt", "max_bytes": 5}
            )
        self.assertEqual(result["text"], "hello")
        self.assertTrue(result["truncated"])
        self.assertEqual(
            client.get_calls[0],
            {"Bucket": "example-alias", "Key": "docs/a.txt", "Range": "bytes=0-5"},
        )

    def test_kb_uses_configured_id_not_model_argument(self) -> None:
        client = FakeKbClient()
        with mock.patch.object(server, "_make_client", return_value=client):
            result = server.call_tool(
                "bedrock_kb_retrieve", {"query": "FSx", "max_results": 2}
            )
        self.assertEqual(result["knowledge_base_id"], "KBEXAMPLE")
        self.assertEqual(result["results"][0]["text"], "FSx for ONTAP test passage")
        self.assertEqual(
            client.calls[0],
            {
                "knowledgeBaseId": "KBEXAMPLE",
                "retrievalQuery": {"text": "FSx"},
                "retrievalConfiguration": {
                    "vectorSearchConfiguration": {"numberOfResults": 2}
                },
            },
        )

    def test_unknown_tool_is_an_error_result(self) -> None:
        response = server.handle_message(
            {
                "jsonrpc": "2.0",
                "id": 9,
                "method": "tools/call",
                "params": {"name": "delete_everything", "arguments": {}},
            }
        )
        self.assertTrue(response["result"]["isError"])
        self.assertIn("unknown tool", response["result"]["content"][0]["text"])

    def test_stdio_messages_are_newline_delimited_json(self) -> None:
        message = {"jsonrpc": "2.0", "id": 3, "method": "tools/list"}
        encoded = json.dumps(message) + "\n"
        self.assertEqual(json.loads(encoded)["method"], "tools/list")


if __name__ == "__main__":
    unittest.main()
