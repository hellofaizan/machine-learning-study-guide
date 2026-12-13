// Run with node --test test_eclipse.cjs. No browser or third-party modules needed.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');

function timeline(seed) {
  const math = Object.create(Math);
  math.random = () => ((seed = (1664525*seed+1013904223) >>> 0) / 2**32);
  const code = fs.readFileSync(path.join(__dirname,'assets/sky.js'),'utf8');
  return vm.runInNewContext(code+'\n({encounters, flybys, encounterAt, encounterSequence})',{Math:math});
}

test('whole flyby catalog plays before reuse and major events remain rare', () => {
  const {flybys,encounterSequence} = timeline(42);
  const sequence = encounterSequence(), seen = [];
  let previous, lastMajorEnd = 0;
  for (let now=0; now<30000; now+=.25) {
    const event = sequence.sample(now);
    if (!previous && event) {
      if (flybys.includes(event.visitor)) {
        assert.notEqual(event.visitor, seen.at(-1));
        seen.push(event.visitor);
      } else {
        assert.ok(now-lastMajorEnd>=150 && now-lastMajorEnd<=300.25);
      }
    }
    if (previous && !event && !flybys.includes(previous.visitor)) lastMajorEnd=now;
    previous = event;
  }
  assert.ok(seen.length>flybys.length*10);
  for (let i=0;i+flybys.length<=seen.length;i+=flybys.length) {
    assert.equal(new Set(seen.slice(i,i+flybys.length)).size,flybys.length);
  }
});

test('passes pan both ways, peak at closest approach and fade to silence', () => {
  const {flybys,encounters,encounterAt,encounterSequence}=timeline(17);
  const sequence=encounterSequence();
  assert.ok(flybys.length>=11);
  for (const key of [...flybys,'leviathan']) {
    for (const direction of [-1,1]) {
      const at = u => encounterAt(key,u*encounters[key].seconds,direction,0);
      assert.ok(at(0).pan*direction<0 && at(1).pan*direction>0);
      assert.ok(at(0).proximity<1e-6 && at(1).proximity<1e-6);
      assert.ok(at(.5).proximity>.95);
      assert.ok(at(.5).voice.every(n=>n>0));
    }
    sequence.trigger(key,0);
    const first=sequence.sample(5);
    sequence.trigger(key,10);
    const next=sequence.sample(15);
    for (const property of ['height','roll','pace','depth','spin']) {
      assert.notEqual(first[property],next[property]);
    }
  }
});
