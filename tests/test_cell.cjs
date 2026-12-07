const fs = require('node:fs');
const assert = require('node:assert/strict');
const test = require('node:test');
const AsyncFunction = (async () => {}).constructor;
const cell = new AsyncFunction('tools', 'text', fs.readFileSync('integrations/codex/cell.js', 'utf8'));
const nativeCell = new AsyncFunction('tools', 'text', fs.readFileSync('integrations/codex/native.cell.js', 'utf8'));

test('guarded recipe preserves exit status across inner waits', async () => {
  let inner = 0, deliveries = [];
  await cell({exec_command: async args => {
    assert.match(args.cmd, /mktemp -d.*EXECGEAR_HOME=.*execgear run /);
    return {session_id: 7};
  }, write_stdin: async args => {
    assert.equal(args.chars, ''); assert.equal(args.session_id, 7);
    inner++;
    return inner < 5 ? {session_id: 7, output: inner === 4 ? 'part' : ''} : {exit_code: 13, output: 'ial'};
  }}, v => deliveries.push(v));
  assert.deepEqual(deliveries, [{exit_code: 13, output: 'partial'}]);
  await cell({exec_command: async () => ({exit_code: 0, output: 'ok'})}, v => assert.equal(v.output, 'ok'));
});

test('native recipe preserves exit status and log reference', async () => {
  let deliveries = [];
  await nativeCell({exec_command: async args => {
    assert.match(args.cmd, /mktemp \.check-logs\/regression\.XXXXXXXX/);
    assert.match(args.cmd, /> "\$log" 2>&1/);
    assert.match(args.cmd, /timeout --kill-after=2s 120s/);
    return {session_id: 33, output: 'log=.check-logs/regression.Abc12345\n'};
  }, write_stdin: async args => {
    assert.equal(args.chars, ''); assert.equal(args.session_id, 33);
    return {exit_code: 11, output: ''};
  }}, v => deliveries.push(v));
  assert.deepEqual(deliveries, [{exit_code: 11, log: '.check-logs/regression.Abc12345', launcher_output: 'log=.check-logs/regression.Abc12345\n'}]);
});
