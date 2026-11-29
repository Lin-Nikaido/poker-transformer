// Copyright (c) 2026 YourIndependence. All rights reserved.
//
// This software is the confidential and proprietary information of
// YourIndependence. Unauthorized copying, distribution,
// modification, or use outside the organization is strictly prohibited.
//
// For internal use only.
// developer team.
import assert from 'node:assert/strict';
import test from 'node:test';

import keywordRules from '../../../docs/adrs/ARCH-008-keyword-only-arguments.rules.ts';
import applicationRules from '../../../docs/adrs/ARCH-013-game-player-and-training-ownership.rules.ts';

function context(source) {
  const violations = [];
  const file = 'src/poker/application/example.py';
  const find = (pattern) => source.split('\n').flatMap((line, index) =>
    pattern.test(line) ? [{file, line: index + 1, content: line}] : [],
  );
  return {
    violations,
    scopedFiles: [file],
    grep: async (_file, pattern) => find(pattern),
    grepFiles: async (pattern) => find(pattern),
    report: {violation: (violation) => violations.push(violation)},
  };
}

test('positional call check permits definitions and detects positional calls', async () => {
  const ctx = context('def example(first, second, third):\n    return first\nexample(a, b, c)');
  await keywordRules.rules['detect-positional-function-calls'].check(ctx);
  assert.equal(ctx.violations.length, 1);
  assert.equal(ctx.violations[0].line, 3);
});

test('application class check allows functions and reports classes', async () => {
  const ctx = context('def run():\n    return 1\nclass Service:\n    pass');
  await applicationRules.rules['application-functions-only'].check(ctx);
  assert.equal(ctx.violations.length, 1);
  assert.equal(ctx.violations[0].line, 3);
});
