// calc.test.js — test Node.js built-in (node:test, Node >= 18)
'use strict';
const test = require('node:test');
const assert = require('node:assert');
const { add, sub, mul, div } = require('../calc.js');

test("add", () => assert.strictEqual(add(2, 3), 5));
test("sub", () => assert.strictEqual(sub(5, 3), 2));
test("mul", () => assert.strictEqual(mul(4, 3), 12));
test("div", () => assert.strictEqual(div(10, 2), 5));
test("div_zero", () => assert.strictEqual(div(1, 0), 0));
