// @exec: {"yield_time_ms": 150000, "max_output_tokens": 1200}
// Codex Code Mode only. Use a unique approved log path for each execution.
const cmd = 'umask 077; mkdir -p .check-logs && log=$(mktemp .check-logs/regression.XXXXXXXX) && printf "log=%s\\n" "$log" && timeout --kill-after=2s 120s make check > "$log" 2>&1';
let r = await tools.exec_command({cmd, yield_time_ms: 30000, max_output_tokens: 1000});
let output = r.output || "";
while (r.exit_code == null && r.session_id != null) {
  r = await tools.write_stdin({session_id: r.session_id, chars: "", yield_time_ms: 30000, max_output_tokens: 1000});
  output = (output + (r.output || "")).slice(-4096);
}
const log = output.match(/^log=(\.check-logs\/regression\.[a-zA-Z0-9]+)$/m)?.[1] ?? null;
text({exit_code: r.exit_code, log, launcher_output: output});
