# Windows 本机运行

在项目根目录运行 `./Start-EdgeMind.ps1 -Check`，首次会生成 `selfhost.json`。编辑它，填入 OpenAI 兼容服务的 `base_url` 和实际 `model`；地址可包含 `/v1`。密钥放在 `api_key_env` 指定的环境变量中（默认 `VLLM_API_KEY`），不放进 JSON。

运行 `./Start-EdgeMind.ps1 -Probe` 会向真实模型发送一条探测请求，可能产生少量费用。运行 `./Start-EdgeMind.ps1` 后打开 http://127.0.0.1:8000 。端口可在 JSON 修改。Ctrl+C 停止服务。没有 PowerShell 脚本执行权限时，可手动复制配置后运行 `python -X utf8 run.py`。

空地址明确表示演示模式。真实接口故障返回失败，不再偷偷换成模拟回复。自托管入口只监听本机，默认仅生成诊断建议；不会自动执行修复。不要直接把原有 HTTP/WebSocket 服务暴露到公网，它们尚未提供完整鉴权。

目前真实支持 OpenAI 兼容模型 API 和 HTTP 健康检查。可在 JSON 加入 `"targets": [{"name": "my-service", "url": "http://127.0.0.1:8080/health", "expected_status": [200]}]`。探测每 30 秒一轮，单请求超时 5 秒；可用 `token_env` 指定 Bearer Token 的环境变量名。仅导入允许定期 GET 的健康接口，不要填入会触发操作的 URL。失败去重建单，恢复后由探测关闭故障。当前事件仅存内存，重启后不保留。

原有边缘节点、扩容与任务迁移仍含模拟状态操作，不代表已接管 Docker、Kubernetes 或操作系统服务。接入其他协议需要实现相应适配器；导入任意 URL 不会自动获得该系统的运维能力。

运行 `python -X utf8 -m unittest discover -s tests -p "test_*.py"` 可执行新增服务测试；原有函数式测试另用 `python tests/test_protocol.py`、`python tests/test_ws.py`、`python tests/test_diagnoser.py`。无密钥测试不等于真实模型联调通过。
