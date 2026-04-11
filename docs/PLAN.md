# `codhc` Stop Hook Wrapper CLI

## Summary

把 `codhc` 做成通用 command wrapper，CLI 介面維持：

```bash
codhc uv run ruff check --fix
```

第一版主要服務 Codex `Stop` hook。`codhc` 會讀取 hook 傳入的 JSON payload、執行外部命令，然後依 exit code 與 `stop_hook_active` 產出符合 `docs/HOOKS.md` 的 JSON。開始實作後的第一件事，是把這份完整 plan 寫入 `docs/PLAN.md`，作為 repo 內的實作依據。

## Key Changes

### 實作順序

1. 先建立或覆寫 `docs/PLAN.md`，寫入這份完整 plan。
2. 實作 `codhc` 的 CLI 與 hook runner 核心邏輯。
3. 補上測試，驗證 `Stop` hook 的成功、第一次失敗、第二次失敗分支。
4. 視需要更新 README，至少補上最基本的使用範例。

### CLI 介面

- `codhc` root command 直接接受變長參數 `command: list[str]`，不拆子命令。
- `codhc` 不自行 parse shell 字串；只吃已分詞的 argv，避免 quoting 差異。
- 未提供任何命令時，CLI 以非零 exit 結束並寫簡短錯誤到 `stderr`，不輸出 hook JSON。

### Hook 輸入與決策邏輯

- 從 `stdin` 讀取完整內容。
- 若 `stdin` 為空或不是合法 JSON object，視為沒有可用 hook metadata，但仍照常執行外部命令。
- 第一版只讀 `stop_hook_active: bool`；其他欄位不參與決策。
- 外部命令成功時輸出：
  ```json
  {
    "continue": false,
    "systemMessage": "`<command>` passed."
  }
  ```
- 外部命令失敗且 `stop_hook_active == false` 時輸出：
  ```json
  {
    "decision": "block",
    "reason": "`<command>` failed. Inspect the command output, fix the issues, then stop again."
  }
  ```
- 外部命令失敗且 `stop_hook_active == true` 時輸出：
  ```json
  {
    "continue": false,
    "systemMessage": "`<command>` failed after the Stop continuation pass."
  }
  ```
- 不主動輸出 `suppressOutput`；該欄位在文件中雖可被解析，但目前未實作。
- CLI 本身一律以 exit `0` 結束，讓 Codex 以 stdout JSON 判讀 hook 結果；只有 CLI 參數錯誤才用非零 exit。

### 執行與輸出行為

- 用子程序執行外部命令，收集合併後的命令輸出。
- 外部命令成功時，不把命令 stdout/stderr 直接轉送到 `codhc` 的 stdout，避免污染 hook JSON。
- 外部命令失敗時，若有命令輸出，將其寫到 `stderr`，行為比照參考 shell 版。
- 訊息中的命令顯示字串使用穩定、可讀的 shell-style join，例如 `` `uv run ruff check --fix` ``。

### 程式結構

- `src/chc/cli.py` 只保留 Typer 入口、參數接線與最上層錯誤處理。
- 新增一個核心模組，例如 `src/chc/hook_runner.py`，負責：
  - 解析 stdin payload
  - 執行外部命令
  - 將結果映射成 hook JSON payload
- 不內建 `prek` 專屬 cache 設定或其他工具特化環境變數；`codhc` 維持通用 wrapper 定位。

## Test Plan

- 成功命令：
  - 子程序 exit `0`
  - stdout 為 `{"continue": false, "systemMessage": "... passed."}`
  - CLI exit `0`
- 失敗命令且 `stop_hook_active` 為 `false`：
  - stdout 為 `{"decision": "block", "reason": "..."}`
  - 子程序輸出會被寫到 `stderr`
- 失敗命令且 `stop_hook_active` 為 `true`：
  - stdout 為 `{"continue": false, "systemMessage": "... failed after the Stop continuation pass."}`
- 空 `stdin`：
  - 命令照常執行
  - 失敗時走第一次失敗分支，也就是 `decision: "block"`
- 無效 JSON `stdin`：
  - 行為與空 `stdin` 相同
- 未提供 command：
  - CLI 非零 exit
  - `stderr` 有用法錯誤
  - 不輸出 hook JSON
- 驗證帶旗標與空白參數的命令，在 `reason/systemMessage` 內的顯示字串穩定可讀。

## Assumptions

- 第一版目標事件是 `Stop`，因此 continuation 採用文件明確定義的 `decision: "block"` legacy shape。
- `continue: false` 只用於成功或明確停止，不作為「要求 Codex 繼續一輪」的手段。
- 第一版不處理 timeout、工作目錄覆寫、環境變數注入、事件名稱檢查、工具白名單。
- 測試使用 `pytest` 與 `typer.testing.CliRunner`；子程序以小型 Python one-liner 或 shell 命令模擬成功/失敗案例。
