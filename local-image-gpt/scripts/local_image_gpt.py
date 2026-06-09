#!/usr/bin/env python3
"""Local OpenAI-compatible GPT Image CLI."""

from __future__ import annotations

import argparse
import base64
import json
import mimetypes
import os
import sys
import time
import tomllib
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path


DEFAULT_IMAGES_MODEL = "gpt-image-2"
DEFAULT_RESPONSES_MODEL = "gpt-5.5"
DEFAULT_BASE_URL = ""
DEFAULT_CONFIG_PATH = "local-image-gpt.json"
DEFAULT_PROJECT_CODEX_CONFIG_PATH = ".codex/local-image-gpt.json"
DEFAULT_GLOBAL_CONFIG_PATH = Path.home() / ".codex" / "local-image-gpt.json"
DEFAULT_CODEX_CONFIG_TOML = Path.home() / ".codex" / "config.toml"
DEFAULT_CODEX_AUTH_JSON = Path.home() / ".codex" / "auth.json"
DEFAULT_BASE_URL_ENV = "IMAGE_BASE_URL"
DEFAULT_API_KEY_ENV = "IMAGE_API_KEY"
PROMPT_REWRITE_GUARD_PREFIX = "Use the following text as the complete prompt. Do not rewrite it:"


def fail(message: str) -> None:
    print(f"error: {message}", file=sys.stderr)
    raise SystemExit(1)


def api_key(args: argparse.Namespace) -> str:
    key = (getattr(args, "api_key", None) or "").strip()
    if not key:
        env_name = getattr(args, "api_key_env", DEFAULT_API_KEY_ENV)
        fail(
            f"{env_name} is not set. Add it to your environment, or create local-image-gpt.json "
            f"with api_key_env/api_base. Raw api_key in config is supported only if you explicitly choose it."
        )
    return key


def normalize_base_url(value: str | None) -> str:
    raw = (value or os.environ.get(DEFAULT_BASE_URL_ENV) or "").strip().rstrip("/")
    if not raw:
        fail(
            f"{DEFAULT_BASE_URL_ENV} is not set and no api_base was configured. "
            f"Create local-image-gpt.json, set {DEFAULT_BASE_URL_ENV}, or configure ~/.codex/config.toml."
        )
    if not urllib.parse.urlparse(raw).scheme:
        raw = f"https://{raw}"
    if not raw.endswith("/v1"):
        raw = f"{raw}/v1"
    return raw


def endpoint(base_url: str, path: str) -> str:
    return f"{base_url.rstrip('/')}/{path.lstrip('/')}"


def request_json(url: str, payload: dict, timeout: int, args: argparse.Namespace) -> dict:
    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=body,
        method="POST",
        headers={
            "Authorization": f"Bearer {api_key(args)}",
            "Content-Type": "application/json",
        },
    )
    return read_json_response(req, timeout)


def read_json_response(req: urllib.request.Request, timeout: int) -> dict:
    try:
        with urllib.request.urlopen(req, timeout=timeout) as res:
            raw = res.read()
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace")
        fail(f"HTTP {exc.code}: {detail}")
    except urllib.error.URLError as exc:
        fail(str(exc))
    try:
        return json.loads(raw.decode("utf-8"))
    except json.JSONDecodeError:
        fail(f"response was not JSON: {raw[:500]!r}")


def guess_mime(path: Path, fallback: str = "application/octet-stream") -> str:
    return mimetypes.guess_type(str(path))[0] or fallback


def encode_data_url(path: Path) -> str:
    mime = guess_mime(path, "image/png")
    return f"data:{mime};base64,{base64.b64encode(path.read_bytes()).decode('ascii')}"


def multipart_request(
    url: str,
    fields: list[tuple[str, str]],
    files: list[tuple[str, Path]],
    timeout: int,
    args: argparse.Namespace,
) -> dict:
    boundary = f"----local-image-gpt-{int(time.time() * 1000)}"
    chunks: list[bytes] = []
    for name, value in fields:
        chunks.append(f"--{boundary}\r\n".encode("utf-8"))
        chunks.append(f'Content-Disposition: form-data; name="{name}"\r\n\r\n'.encode("utf-8"))
        chunks.append(str(value).encode("utf-8"))
        chunks.append(b"\r\n")
    for name, path in files:
        filename = path.name
        mime = guess_mime(path, "image/png")
        chunks.append(f"--{boundary}\r\n".encode("utf-8"))
        chunks.append(
            f'Content-Disposition: form-data; name="{name}"; filename="{filename}"\r\n'.encode("utf-8")
        )
        chunks.append(f"Content-Type: {mime}\r\n\r\n".encode("utf-8"))
        chunks.append(path.read_bytes())
        chunks.append(b"\r\n")
    chunks.append(f"--{boundary}--\r\n".encode("utf-8"))
    body = b"".join(chunks)
    req = urllib.request.Request(
        url,
        data=body,
        method="POST",
        headers={
            "Authorization": f"Bearer {api_key(args)}",
            "Content-Type": f"multipart/form-data; boundary={boundary}",
            "Content-Length": str(len(body)),
        },
    )
    return read_json_response(req, timeout)


def maybe_prompt_guard(prompt: str, enabled: bool) -> str:
    return f"{PROMPT_REWRITE_GUARD_PREFIX}\n{prompt}" if enabled else prompt


def common_image_fields(args: argparse.Namespace, include_quality: bool = True) -> dict:
    payload: dict = {
        "model": args.model,
        "prompt": maybe_prompt_guard(args.prompt, args.codex_cli_compatible),
        "size": args.size,
        "output_format": args.output_format,
        "moderation": args.moderation,
    }
    if include_quality and not args.codex_cli_compatible:
        payload["quality"] = args.quality
    if args.output_format != "png" and args.output_compression is not None:
        payload["output_compression"] = args.output_compression
    if args.n > 1:
        payload["n"] = args.n
    if args.b64_json:
        payload["response_format"] = "b64_json"
    return payload


def response_image_items(payload: dict) -> list[tuple[bytes, str]]:
    data = payload.get("data")
    if not isinstance(data, list):
        fail(f"Images API response has no data[]: {json.dumps(payload)[:1000]}")
    items: list[tuple[bytes, str]] = []
    for item in data:
        if not isinstance(item, dict):
            continue
        b64 = item.get("b64_json")
        if isinstance(b64, str) and b64.strip():
            items.append((base64.b64decode(b64), "b64_json"))
            continue
        url = item.get("url")
        if isinstance(url, str) and url.strip():
            with urllib.request.urlopen(url, timeout=120) as res:
                items.append((res.read(), url))
    if not items:
        fail(f"response contained no usable image data: {json.dumps(payload)[:1000]}")
    return items


def responses_image_items(payload: dict) -> list[tuple[bytes, str]]:
    output = payload.get("output")
    if not isinstance(output, list):
        fail(f"Responses API response has no output[]: {json.dumps(payload)[:1000]}")
    items: list[tuple[bytes, str]] = []
    for item in output:
        if not isinstance(item, dict) or item.get("type") != "image_generation_call":
            continue
        result = item.get("result")
        b64 = ""
        if isinstance(result, str):
            b64 = result
        elif isinstance(result, dict):
            for key in ("b64_json", "base64", "image", "data"):
                value = result.get(key)
                if isinstance(value, str) and value.strip():
                    b64 = value
                    break
        if b64.strip():
            items.append((base64.b64decode(strip_data_url_prefix(b64)), str(item.get("id") or "image_generation_call")))
    if not items:
        fail(f"response contained no image_generation_call result: {json.dumps(payload)[:1000]}")
    return items


def strip_data_url_prefix(value: str) -> str:
    if value.startswith("data:") and "," in value:
        return value.split(",", 1)[1]
    return value


def write_images(items: list[tuple[bytes, str]], out: Path) -> list[Path]:
    out.parent.mkdir(parents=True, exist_ok=True)
    if len(items) == 1:
        out.write_bytes(items[0][0])
        return [out]
    suffix = out.suffix or ".png"
    stem = out.with_suffix("")
    paths: list[Path] = []
    for index, (content, _) in enumerate(items, start=1):
        path = Path(f"{stem}-{index}{suffix}")
        path.write_bytes(content)
        paths.append(path)
    return paths


def command_generate(args: argparse.Namespace) -> None:
    base_url = normalize_base_url(args.api_base)
    if args.codex_cli_compatible and args.n > 1:
        all_items: list[tuple[bytes, str]] = []
        for _ in range(args.n):
            one = argparse.Namespace(**{**vars(args), "n": 1, "quality": "auto"})
            payload = common_image_fields(one)
            result = request_json(endpoint(base_url, "images/generations"), payload, args.timeout, args)
            all_items.extend(response_image_items(result))
        paths = write_images(all_items, Path(args.out))
    else:
        payload = common_image_fields(args)
        result = request_json(endpoint(base_url, "images/generations"), payload, args.timeout, args)
        paths = write_images(response_image_items(result), Path(args.out))
    print(json.dumps({"mode": "images.generate", "paths": [str(p) for p in paths]}, ensure_ascii=False, indent=2))


def command_edit(args: argparse.Namespace) -> None:
    base_url = normalize_base_url(args.api_base)
    fields = [(key, str(value)) for key, value in common_image_fields(args).items()]
    files = [("image[]", Path(value)) for value in args.image]
    if args.mask:
        files.append(("mask", Path(args.mask)))
    for _, path in files:
        if not path.exists():
            fail(f"input file not found: {path}")
    result = multipart_request(endpoint(base_url, "images/edits"), fields, files, args.timeout, args)
    paths = write_images(response_image_items(result), Path(args.out))
    print(json.dumps({"mode": "images.edit", "paths": [str(p) for p in paths]}, ensure_ascii=False, indent=2))


def responses_input(prompt: str, images: list[str]) -> str | list[dict]:
    text = f"{PROMPT_REWRITE_GUARD_PREFIX}\n{prompt}"
    if not images:
        return text
    return [{
        "role": "user",
        "content": [
            {"type": "input_text", "text": text},
            *({"type": "input_image", "image_url": encode_data_url(Path(path))} for path in images),
        ],
    }]


def command_responses(args: argparse.Namespace) -> None:
    base_url = normalize_base_url(args.api_base)
    tool: dict = {
        "type": "image_generation",
        "action": "edit" if args.image else "generate",
        "size": args.size,
        "output_format": args.output_format,
        "moderation": args.moderation,
        "quality": args.quality,
    }
    if args.output_format != "png" and args.output_compression is not None:
        tool["output_compression"] = args.output_compression
    if args.mask:
        tool["input_image_mask"] = {"image_url": encode_data_url(Path(args.mask))}
    payload = {
        "model": args.model,
        "input": responses_input(args.prompt, args.image or []),
        "tools": [tool],
        "tool_choice": "required",
    }
    result = request_json(endpoint(base_url, "responses"), payload, args.timeout, args)
    paths = write_images(responses_image_items(result), Path(args.out))
    print(json.dumps({"mode": "responses", "paths": [str(p) for p in paths]}, ensure_ascii=False, indent=2))


def add_common(parser: argparse.ArgumentParser, default_model: str) -> None:
    parser.add_argument("--prompt", required=True)
    parser.add_argument("--out")
    parser.add_argument("--api-base")
    parser.add_argument("--api-key-env")
    parser.add_argument("--model")
    parser.set_defaults(default_model=default_model)
    parser.add_argument("--size")
    parser.add_argument("--quality", choices=["auto", "low", "medium", "high"])
    parser.add_argument("--output-format", choices=["png", "jpeg", "webp"])
    parser.add_argument("--output-compression", type=int)
    parser.add_argument("--moderation", choices=["auto", "low"])
    parser.add_argument("--n", type=int)
    parser.add_argument("--timeout", type=int)


def load_config(path: str | None) -> dict:
    explicit = path or os.environ.get("LOCAL_IMAGE_GPT_CONFIG")
    candidates = [Path(explicit)] if explicit else [
        Path(DEFAULT_CONFIG_PATH),
        Path(DEFAULT_PROJECT_CODEX_CONFIG_PATH),
        DEFAULT_GLOBAL_CONFIG_PATH,
    ]
    for candidate in candidates:
        if candidate.exists():
            try:
                data = json.loads(candidate.read_text(encoding="utf-8"))
            except json.JSONDecodeError as exc:
                fail(f"invalid config JSON {candidate}: {exc}")
            if not isinstance(data, dict):
                fail(f"config root must be an object: {candidate}")
            return data
    return {}


def load_codex_config_toml() -> dict:
    if not DEFAULT_CODEX_CONFIG_TOML.exists():
        return {}
    try:
        with DEFAULT_CODEX_CONFIG_TOML.open("rb") as handle:
            data = tomllib.load(handle)
    except Exception:
        return {}
    return data if isinstance(data, dict) else {}


def codex_provider_base_url() -> str | None:
    data = load_codex_config_toml()
    provider_name = data.get("model_provider")
    providers = data.get("model_providers")
    if not isinstance(provider_name, str) or not isinstance(providers, dict):
        return None
    provider = providers.get(provider_name)
    if not isinstance(provider, dict):
        return None
    base_url = provider.get("base_url")
    return base_url if isinstance(base_url, str) and base_url.strip() else None


def codex_auth_api_key() -> str | None:
    if not DEFAULT_CODEX_AUTH_JSON.exists():
        return None
    try:
        data = json.loads(DEFAULT_CODEX_AUTH_JSON.read_text(encoding="utf-8"))
    except Exception:
        return None
    if not isinstance(data, dict):
        return None
    for key in ("IMAGE_API_KEY", "OPENAI_API_KEY", "api_key", "token"):
        value = data.get(key)
        if isinstance(value, str) and value.strip():
            return value
    return None


def coalesce(*values):
    for value in values:
        if value is not None and value != "":
            return value
    return None


def apply_config(args: argparse.Namespace) -> argparse.Namespace:
    config = load_config(args.config)
    mode = args.command
    mode_config = config.get(mode) if isinstance(config.get(mode), dict) else {}

    def get(name: str, default=None):
        return coalesce(getattr(args, name, None), mode_config.get(name), config.get(name), default)

    args.api_base = get(
        "api_base",
        os.environ.get(DEFAULT_BASE_URL_ENV) or os.environ.get("OPENAI_BASE_URL") or codex_provider_base_url() or DEFAULT_BASE_URL,
    )
    args.api_key_env = get("api_key_env", DEFAULT_API_KEY_ENV)
    args.api_key = coalesce(
        config.get("api_key"),
        os.environ.get(args.api_key_env),
        os.environ.get(DEFAULT_API_KEY_ENV),
        os.environ.get("OPENAI_API_KEY"),
        codex_auth_api_key(),
    )
    args.out = get("out", "output/imagegen/image.png")
    args.size = get("size", "auto")
    args.quality = get("quality", "auto")
    args.output_format = get("output_format", "png")
    args.output_compression = get("output_compression")
    args.moderation = get("moderation", "auto")
    args.timeout = int(get("timeout", 600))
    args.n = int(get("n", 1))
    args.model = get("model", getattr(args, "default_model", DEFAULT_IMAGES_MODEL))
    return args


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--config",
        help=(
            f"JSON config path. Default search: ./{DEFAULT_CONFIG_PATH}, "
            f"./{DEFAULT_PROJECT_CODEX_CONFIG_PATH}, {DEFAULT_GLOBAL_CONFIG_PATH}, or LOCAL_IMAGE_GPT_CONFIG"
        ),
    )
    sub = parser.add_subparsers(dest="command", required=True)

    generate = sub.add_parser("generate")
    add_common(generate, DEFAULT_IMAGES_MODEL)
    generate.add_argument("--b64-json", action="store_true")
    generate.add_argument("--codex-cli-compatible", action="store_true")
    generate.set_defaults(func=command_generate)

    edit = sub.add_parser("edit")
    add_common(edit, DEFAULT_IMAGES_MODEL)
    edit.add_argument("--image", action="append", required=True)
    edit.add_argument("--mask")
    edit.add_argument("--b64-json", action="store_true")
    edit.add_argument("--codex-cli-compatible", action="store_true")
    edit.set_defaults(func=command_edit)

    responses = sub.add_parser("responses")
    add_common(responses, DEFAULT_RESPONSES_MODEL)
    responses.add_argument("--image", action="append")
    responses.add_argument("--mask")
    responses.set_defaults(func=command_responses)

    return parser


def main() -> None:
    args = build_parser().parse_args()
    args = apply_config(args)
    if os.environ.get("LOCAL_IMAGE_GPT_DRY_RUN") == "1":
        preview = {
            key: getattr(args, key)
            for key in ("command", "api_base", "api_key_env", "model", "out", "size", "quality", "output_format", "moderation", "n", "timeout")
            if hasattr(args, key)
        }
        print(json.dumps(preview, ensure_ascii=False, indent=2))
        return
    if args.n < 1:
        fail("--n must be >= 1")
    args.func(args)


if __name__ == "__main__":
    main()
