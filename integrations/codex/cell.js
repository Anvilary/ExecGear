// @exec: {"yield_time_ms": 60000, "max_output_tokens": 1200}
// Codex Code Mode only. Use the approved command and supported outer budget.
const cmd = "execgear run --timeout 50 -- python -m unittest discover";
let r = await tools.exec_command({cmd, yield_time_ms: 30000, max_output_tokens: 1200});
let output = r.output || "";
while (r.exit_code == null && r.session_id != null) {
  r = await tools.write_stdin({session_id: r.session_id, chars: "", yield_time_ms: 30000, max_output_tokens: 1200});
  output = (output + (r.output || "")).slice(-6144);
}
text({exit_code: r.exit_code, output});
