# Windows 本机运行

在项目根目录运行 `./Start-EdgeMind.ps1 -Check`，首次会生成 `selfhost.json`。编辑它，填入 OpenAI 兼容服务的 `base_url` 和实际 `model`；地址可包含 `/v1`。密钥放在 `api_key_env` 指定的环境变量中（默认 `VLLM_API_KEY`），不放进 JSON。

运行 `./Start-EdgeMind.ps1 -Probe` 会向真实模型发送一条探测请求，可能产生少量费用。运行 `./Start-EdgeMind.ps1` 后打开 http://127.0.0.1:8000 。端口可在 JSON 修改。Ctrl+C 停止服务。没有 PowerShell 脚本执行权限时，可手动复制配置后运行 `python -X utf8 run.py`。

空地址明确表示演示模式。真实接口故障返回失败，不再偷偷换成模拟回复。自托管入口只监听本机，默认仅生成诊断建议；不会自动执行修复。不要直接把原有 HTTP/WebSocket 服务暴露到公网，它们尚未提供完整鉴权。

目前真实支持 OpenAI 兼容模型 API 和 HTTP 健康检查。可在 JSON 加入 `"targets": [{"name": "my-service", "url": "http://127.0.0.1:8080/health", "expected_status": [200]}]`。探测每 30 秒一轮，单请求超时 5 秒；可用 `token_env` 指定 Bearer Token 的环境变量名。仅导入允许定期 GET 的健康接口，不要填入会触发操作的 URL。失败去重建单，恢复后由探测关闭故障。自托管入口将事件、诊断和动作历史保存到 `data/state.sqlite3`，重启后恢复；节点连接本身需重新建立。停止服务后可复制该数据库备份。

无需凭据的闭环验收：`python -m pytest tests/test_closed_loop.py -q`。测试使用真实本地 HTTP 服务和确定性模型接口替身，验证故障、诊断、重建控制器、去重、恢复与持久化；不证明外部模型的诊断质量。完整测试自动在 Windows 和 Linux CI 执行。

原有边缘节点、扩容与任务迁移仍含模拟状态操作，不代表已接管 Docker、Kubernetes 或操作系统服务。接入其他协议需要实现相应适配器；导入任意 URL 不会自动获得该系统的运维能力。

运行 `python -X utf8 -m unittest discover -s tests -p "test_*.py"` 可执行新增服务测试；原有函数式测试另用 `python tests/test_protocol.py`、`python tests/test_ws.py`、`python tests/test_diagnoser.py`。无密钥测试不等于真实模型联调通过。
