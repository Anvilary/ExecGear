// @exec: {"yield_time_ms": 150000, "max_output_tokens": 1200}
// Codex Code Mode only. Use a unique approved log path for each execution.
const cmd = "mkdir -p .check-logs && timeout --kill-after=2s 120s make check > .check-logs/regression.log 2>&1";
let r = await tools.exec_command({cmd, yield_time_ms: 30000, max_output_tokens: 1000});
while (r.exit_code == null && r.session_id != null) {
  r = await tools.write_stdin({session_id: r.session_id, chars: "", yield_time_ms: 30000, max_output_tokens: 1000});
}
text({exit_code: r.exit_code, log: ".check-logs/regression.log", launcher_output: r.output || ""});
