#!/usr/bin/env python3
"""Read-only MCP server for FSx for ONTAP S3 Access Points and Amazon Bedrock Knowledge Bases.

The server exposes a deliberately small tool surface:

* list objects below one configured S3 Access Point alias;
* read at most 64 KiB from one object as text;
* retrieve passages from one configured Amazon Bedrock knowledge base.

It has no write tool and accepts no bucket, access-point, account, or knowledge-base
identifier from the model. Those values come from the process environment, so the MCP
configuration and its IAM identity are the authorization boundary.

Transport: newline-delimited JSON-RPC over stdio, as used by MCP stdio servers.
Runtime dependency: boto3 (see requirements.txt). AWS credentials come from the standard
AWS provider chain; no credential value belongs in the MCP configuration.
"""

from __future__ import annotations

import json
import os
import sys
from typing import Any

SERVER_NAME = "fsx-ontap-readonly"
SERVER_VERSION = "1.0.0"
DEFAULT_PROTOCOL_VERSION = "2024-11-05"
MAX_OBJECT_BYTES = 64 * 1024
MAX_LIST_KEYS = 100
MAX_KB_RESULTS = 10
MAX_QUERY_CHARS = 4000

TOOLS = [
    {
        "name": "s3ap_list_objects",
        "title": "List FSx for ONTAP objects",
        "description": (
            "List object keys below the configured FSx for ONTAP S3 Access Point alias. "
            "Read-only. The prefix narrows the result; it cannot select another bucket."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "prefix": {"type": "string", "default": ""},
                "max_keys": {
                    "type": "integer",
                    "minimum": 1,
                    "maximum": MAX_LIST_KEYS,
                    "default": 20,
                },
            },
            "additionalProperties": False,
        },
        "annotations": {
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": True,
        },
    },
    {
        "name": "s3ap_get_object_text",
        "title": "Read an FSx for ONTAP object as text",
        "description": (
            "Read at most 64 KiB from one object in the configured FSx for ONTAP S3 "
            "Access Point and decode it as UTF-8 text. Use it for text documents, not "
            "binary files. The response marks truncated content."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "key": {"type": "string", "minLength": 1},
                "max_bytes": {
                    "type": "integer",
                    "minimum": 1,
                    "maximum": MAX_OBJECT_BYTES,
                    "default": 16384,
                },
            },
            "required": ["key"],
            "additionalProperties": False,
        },
        "annotations": {
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": True,
        },
    },
    {
        "name": "bedrock_kb_retrieve",
        "title": "Retrieve passages from Amazon Bedrock Knowledge Bases",
        "description": (
            "Run a semantic retrieval query against the configured Amazon Bedrock "
            "knowledge base and return passages, scores, and source locations. This "
            "does not generate an answer and does not change the knowledge base."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "minLength": 1,
                    "maxLength": MAX_QUERY_CHARS,
                },
                "max_results": {
                    "type": "integer",
                    "minimum": 1,
                    "maximum": MAX_KB_RESULTS,
                    "default": 3,
                },
            },
            "required": ["query"],
            "additionalProperties": False,
        },
        "annotations": {
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": True,
        },
    },
]


class ToolError(Exception):
    """A caller-facing error that should be returned as an MCP tool error."""


def _required_env(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        raise ToolError(f"environment variable {name} is required")
    return value


def _region(*names: str) -> str | None:
    for name in names:
        value = os.environ.get(name, "").strip()
        if value:
            return value
    return None


def _make_client(service: str, region: str | None) -> Any:
    try:
        import boto3
    except ImportError as exc:
        raise ToolError("boto3 is required; install requirements.txt") from exc
    return boto3.client(service, region_name=region)


def _bounded_int(
    arguments: dict[str, Any], name: str, default: int, maximum: int
) -> int:
    value = arguments.get(name, default)
    if isinstance(value, bool) or not isinstance(value, int):
        raise ToolError(f"{name} must be an integer")
    if not 1 <= value <= maximum:
        raise ToolError(f"{name} must be between 1 and {maximum}")
    return value


def _text_result(payload: Any, *, is_error: bool = False) -> dict[str, Any]:
    text = (
        payload
        if isinstance(payload, str)
        else json.dumps(payload, ensure_ascii=False, default=str)
    )
    return {"content": [{"type": "text", "text": text}], "isError": is_error}


def list_objects(arguments: dict[str, Any]) -> dict[str, Any]:
    alias = _required_env("FSX_S3AP_ALIAS")
    prefix = arguments.get("prefix", "")
    if not isinstance(prefix, str):
        raise ToolError("prefix must be a string")
    max_keys = _bounded_int(arguments, "max_keys", 20, MAX_LIST_KEYS)
    client = _make_client(
        "s3", _region("FSX_S3AP_REGION", "AWS_REGION", "AWS_DEFAULT_REGION")
    )
    response = client.list_objects_v2(Bucket=alias, Prefix=prefix, MaxKeys=max_keys)
    objects = [
        {
            "key": item.get("Key"),
            "size": item.get("Size"),
            "last_modified": item.get("LastModified"),
            "etag": item.get("ETag"),
        }
        for item in response.get("Contents", [])
    ]
    return {
        "alias": alias,
        "prefix": prefix,
        "key_count": response.get("KeyCount", len(objects)),
        "is_truncated": response.get("IsTruncated", False),
        "objects": objects,
    }


def get_object_text(arguments: dict[str, Any]) -> dict[str, Any]:
    alias = _required_env("FSX_S3AP_ALIAS")
    key = arguments.get("key")
    if not isinstance(key, str) or not key:
        raise ToolError("key must be a non-empty string")
    max_bytes = _bounded_int(arguments, "max_bytes", 16384, MAX_OBJECT_BYTES)
    client = _make_client(
        "s3", _region("FSX_S3AP_REGION", "AWS_REGION", "AWS_DEFAULT_REGION")
    )
    response = client.get_object(Bucket=alias, Key=key, Range=f"bytes=0-{max_bytes}")
    body = response["Body"].read(max_bytes + 1)
    truncated = len(body) > max_bytes
    data = body[:max_bytes]
    return {
        "alias": alias,
        "key": key,
        "max_bytes": max_bytes,
        "returned_bytes": len(data),
        "truncated": truncated,
        "content_range": response.get("ContentRange"),
        "text": data.decode("utf-8", errors="replace"),
    }


def retrieve_from_knowledge_base(arguments: dict[str, Any]) -> dict[str, Any]:
    knowledge_base_id = _required_env("BEDROCK_KB_ID")
    query = arguments.get("query")
    if not isinstance(query, str) or not query.strip():
        raise ToolError("query must be a non-empty string")
    if len(query) > MAX_QUERY_CHARS:
        raise ToolError(f"query must be at most {MAX_QUERY_CHARS} characters")
    max_results = _bounded_int(arguments, "max_results", 3, MAX_KB_RESULTS)
    client = _make_client(
        "bedrock-agent-runtime",
        _region("BEDROCK_KB_REGION", "AWS_REGION", "AWS_DEFAULT_REGION"),
    )
    response = client.retrieve(
        knowledgeBaseId=knowledge_base_id,
        retrievalQuery={"text": query},
        retrievalConfiguration={
            "vectorSearchConfiguration": {"numberOfResults": max_results}
        },
    )
    results = [
        {
            "score": item.get("score"),
            "text": item.get("content", {}).get("text"),
            "location": item.get("location"),
            "metadata": item.get("metadata"),
        }
        for item in response.get("retrievalResults", [])
    ]
    return {"knowledge_base_id": knowledge_base_id, "query": query, "results": results}


def call_tool(name: str, arguments: Any) -> dict[str, Any]:
    if not isinstance(arguments, dict):
        raise ToolError("arguments must be an object")
    handlers = {
        "s3ap_list_objects": list_objects,
        "s3ap_get_object_text": get_object_text,
        "bedrock_kb_retrieve": retrieve_from_knowledge_base,
    }
    handler = handlers.get(name)
    if handler is None:
        raise ToolError(f"unknown tool: {name}")
    return handler(arguments)


def handle_message(message: dict[str, Any]) -> dict[str, Any] | None:
    if message.get("jsonrpc") != "2.0":
        return {
            "jsonrpc": "2.0",
            "id": message.get("id"),
            "error": {"code": -32600, "message": "invalid request"},
        }
    method = message.get("method")
    request_id = message.get("id")
    if request_id is None:
        return None
    if method == "initialize":
        params = message.get("params") or {}
        requested = params.get("protocolVersion")
        protocol = requested if isinstance(requested, str) else DEFAULT_PROTOCOL_VERSION
        return {
            "jsonrpc": "2.0",
            "id": request_id,
            "result": {
                "protocolVersion": protocol,
                "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": {"name": SERVER_NAME, "version": SERVER_VERSION},
            },
        }
    if method == "ping":
        return {"jsonrpc": "2.0", "id": request_id, "result": {}}
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": request_id, "result": {"tools": TOOLS}}
    if method == "tools/call":
        params = message.get("params") or {}
        try:
            result = call_tool(params.get("name"), params.get("arguments", {}))
            return {"jsonrpc": "2.0", "id": request_id, "result": _text_result(result)}
        except ToolError as exc:
            return {
                "jsonrpc": "2.0",
                "id": request_id,
                "result": _text_result(str(exc), is_error=True),
            }
        except Exception as exc:  # noqa: BLE001 - a tool failure must not stop the MCP session
            return {
                "jsonrpc": "2.0",
                "id": request_id,
                "result": _text_result(f"{type(exc).__name__}: {exc}", is_error=True),
            }
    return {
        "jsonrpc": "2.0",
        "id": request_id,
        "error": {"code": -32601, "message": f"method not found: {method}"},
    }


def main() -> int:
    for line in sys.stdin:
        try:
            message = json.loads(line)
        except json.JSONDecodeError as exc:
            print(f"invalid JSON: {exc}", file=sys.stderr)
            continue
        if not isinstance(message, dict):
            continue
        response = handle_message(message)
        if response is not None:
            sys.stdout.write(
                json.dumps(response, ensure_ascii=False, default=str) + "\n"
            )
            sys.stdout.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
