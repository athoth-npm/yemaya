// calc.test.js — test js pur (node:assert, pas de framework)
'use strict';
const assert = require('node:assert');
const { add, sub, mul, div } = require('../calc.js');

let total = 0;
let failures = 0;
function check(name, got, want) {
  total++;
  try {
    assert.strictEqual(got, want);
    console.log(JSON.stringify({ suite: "calc", case: name, status: "pass", msg: "ok", file: "test/calc.test.js", line: 0 }));
  } catch (e) {
    failures++;
    console.log(JSON.stringify({ suite: "calc", case: name, status: "fail", msg: "want " + want + " got " + got, file: "test/calc.test.js", line: 0 }));
  }
}

check("add", add(2, 3), 5);
check("sub", sub(5, 3), 2);
check("mul", mul(4, 3), 12);
check("div", div(10, 2), 5);
check("div_zero", div(1, 0), 0);

console.log(JSON.stringify({ suite: "__run__", status: "pass", total, passed: total - failures, failed: failures }));
process.exit(failures ? 1 : 0);
