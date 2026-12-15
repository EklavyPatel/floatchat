import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {findTopics,topics} from '../apps/web/assets/docs-data.js';

test('all topics have a unique route, instructions and valid related guides',()=>{
  const ids=new Set(topics.map(t=>t.id));
  assert.equal(ids.size,topics.length);
  for(const t of topics){
    assert.match(t.id,/^[a-z-]+$/);
    assert.equal(findTopics(t.title)[0]?.id,t.id);
    assert.ok(t.intro&&t.read&&t.action&&t.steps.length===3);
    for(const other of t.related)assert.ok(ids.has(other),other);
  }
});

test('all areas of the workspace are covered',()=>{
  for(const id of 'start story workspace connection voice ask search filters map track history profile compare time lab units bgc table sources export missing xray scientist watch alerts projects investigate events demo surface upload health baseline'.split(' ')){
    assert.ok(topics.some(t=>t.id===id),id);
  }
});

test('plain-language questions, feature names and measurement codes lead to the relevant page',()=>{
  for(const [q,expected] of Object.entries({
    'How do I use search?':'search','why no data':'missing','no sample':'missing','what does pH mean':'bgc',
    'download a PDF':'export','CTRL + K':'search','3D map':'map','salinity':'units','CHLA':'bgc',
    'ocean health':'health','OCEAN WATCH':'watch','how to read charts':'profile','how to compare two places':'compare',
    'depth over time':'time','marine soil':'lab','el nino':'events','dark mode':'workspace','voice':'voice',
    'What is a baseline?':'baseline','how to create alerts':'alerts','upload csv':'upload','Ocean X-Ray':'xray'
  }))assert.equal(findTopics(q)[0]?.id,expected,q);
});

test('empty searches and unsupported queries are harmless',()=>{
  assert.equal(findTopics('  ').length,topics.length);
  assert.deepEqual(findTopics('<img onerror=unknownvalue>'),[]);
  assert.deepEqual(findTopics('zzzzzzz'),[]);
});

test('the historical flag example matches the pinned scientific record',()=>{
  const saved=JSON.parse(readFileSync(new URL('../docs/hackfinity27/offline/historical-screen.json',import.meta.url)));
  const ui=readFileSync(new URL('../apps/web/assets/docs.js',import.meta.url),'utf8');
  for(const value of [saved.wmo,saved.band.baseline.toFixed(2),saved.band.value.toFixed(2),saved.band.delta.toFixed(2)])assert.ok(ui.includes(value),value);
  assert.equal(saved.band.status,'review');
});
