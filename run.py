"""Local self-hosted entry point; configuration is loaded before component imports."""
import argparse
import json
import os
from pathlib import Path
import sys
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent


def load_config(path):
    config = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    allowed = {"base_url", "model", "api_key_env", "http_port", "ws_port", "targets"}
    if not isinstance(config, dict) or set(config) - allowed:
        raise ValueError("Unsupported configuration fields")
    url = config.get("base_url", "")
    if not isinstance(url, str) or not isinstance(config.get("model", ""), str) or not isinstance(config.get("api_key_env", "VLLM_API_KEY"), str):
        raise ValueError("Endpoint, model and key variable must be strings")
    if url and (urlparse(url).scheme not in {"http", "https"} or not urlparse(url).hostname
                or urlparse(url).username or urlparse(url).query):
        raise ValueError("base_url must be an HTTP(S) endpoint without credentials or query")
    for field, default in (("http_port", 8000), ("ws_port", 9000)):
        value = config.get(field, default)
        if type(value) is not int or not 1 <= value <= 65535:
            raise ValueError(f"Invalid {field}")
    if config.get("http_port", 8000) == config.get("ws_port", 9000):
        raise ValueError("HTTP and WebSocket ports must differ")
    if url and not config.get("model"):
        raise ValueError("A real endpoint requires a model name")
    targets = config.get("targets", [])
    if not isinstance(targets, list) or len(targets) > 32:
        raise ValueError("targets must be a list with at most 32 services")
    names = set()
    for target in targets:
        if not isinstance(target, dict) or set(target) - {"name", "url", "token_env", "expected_status"}:
            raise ValueError("Invalid health check target")
        name, endpoint = target.get("name"), target.get("url")
        if not isinstance(name, str) or not name.strip() or name in names:
            raise ValueError("Health check names must be nonempty and unique")
        names.add(name)
        if not isinstance(endpoint, str) or urlparse(endpoint).scheme not in {"http", "https"} or not urlparse(endpoint).hostname or urlparse(endpoint).username:
            raise ValueError("Health checks require an HTTP(S) URL without embedded credentials")
        statuses = target.get("expected_status", [200])
        if not isinstance(statuses, list) or not statuses or any(type(s) is not int or not 100 <= s <= 599 for s in statuses):
            raise ValueError("Invalid expected_status")
        if "token_env" in target and not isinstance(target["token_env"], str):
            raise ValueError("token_env must name an environment variable")
    return config


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default=str(ROOT / "selfhost.json"))
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--probe", action="store_true", help="Send one request to the configured model")
    args = parser.parse_args()
    try:
        config = load_config(args.config)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    os.environ.update({
        "EDGEMIND_HTTP_HOST": "127.0.0.1", "EDGEMIND_WS_HOST": "127.0.0.1",
        "EDGEMIND_HTTP_PORT": str(config.get("http_port", 8000)),
        "EDGEMIND_WS_PORT": str(config.get("ws_port", 9000)),
        "VLLM_BASE_URL": config.get("base_url", ""),
        "VLLM_MODEL": config.get("model", "mock-7b"), "DRY_RUN": "1",
        "VLLM_API_KEY": os.getenv(config.get("api_key_env", "VLLM_API_KEY"), ""),
    })
    sys.path.insert(0, str(ROOT / "src"))
    if args.probe:
        if not config.get("base_url"):
            parser.error("--probe requires a real endpoint")
        from cloud.vllm_gateway import VLLMGateway, ChatMessage
        try:
            VLLMGateway(config["base_url"], config["model"]).chat([ChatMessage("user", "Reply OK")])
        except Exception:
            print("Model probe failed; check endpoint, model, key and network.", file=sys.stderr)
            return 1
        print("Model endpoint responded.")
        return 0
    if args.check:
        print("Configuration valid. Mode: " + ("real API" if config.get("base_url") else "demo"))
        return 0
    from cloud.serve import serve
    return serve(targets=config.get("targets", []), state_path=ROOT / 'data' / 'state.sqlite3')


if __name__ == "__main__":
    raise SystemExit(main())
