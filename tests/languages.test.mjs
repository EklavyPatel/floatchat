import test from 'node:test';
import assert from 'node:assert/strict';
import {command,localized,voiceInput,audioControls} from '../apps/web/assets/languages.js';

test('Indic commands and summaries use common depth and actual medians',()=>{
  const band={min:25,max:50,median:28.321,bin:1};
  const a={groups:[{bins:[{...band,bin:0,median:99},band]},{bins:[band]}],counts:{rows:9,profiles:2,floats:1},filters:{variable:'TEMP'},units:['°C']};
  for(const [lang,q,term,explain] of [['hi-IN','लवणता दिखाओ','तापमान','चार्ट समझाओ'],['gu-IN','ખારાશ બતાવો','તાપમાન','ચાર્ટ સમજાવો'],['ta-IN','உப்புத்தன்மையை காட்டு','வெப்பநிலை','வரைபடத்தை விளக்கு']]){
    assert.equal(command(q).variable,'salinity');
    assert.equal(command(q).lang,lang);
    assert.equal(command(explain).explain,true);
    assert.ok(localized(a,lang).includes(term));
    assert.equal(localized(a,lang).split('28.321').length,3);
    assert.ok(!localized(a,lang).includes('99.000'));
  }
});

function setup(){
  const elements={};
  globalThis.document={getElementById:id=>elements[id]??={maxLength:1500,focus(){},addEventListener(){},setAttribute(k,v){this[k]=v;}}};
  globalThis.window={addEventListener(){}};
  return elements;
}
test('prefixed and standard input, explicit review, denial and stale results',()=>{
  for(const kind of ['webkitSpeechRecognition','SpeechRecognition']){
    const ui=setup();
    let input;
    window[kind]=class{start(){input=this;}stop(){this.onend();}};
    voiceInput();
    ui.language.value='gu-IN';
    ui.mic.onclick();
    assert.equal(input.lang,'gu-IN');
    input.onerror({error:'not-allowed'});
    assert.match(ui['voice-feedback'].textContent,/blocked/);
    const previous=input;
    ui.mic.onclick();
    input.onresult({results:[[{transcript:'ખારાશ બતાવો'}]]});
    previous.onresult({results:[[{transcript:'wrong'}]]});
    assert.equal(ui.question.value,'ખારાશ બતાવો');
    ui.mic.onclick();
    assert.equal(ui.mic['aria-pressed'],'false');
    assert.match(ui['voice-feedback'].textContent,/Review/);
  }
});
test('unsupported browser keeps typing available',()=>{
  const ui=setup();voiceInput();audioControls();
  assert.ok(ui.mic.disabled&&ui.listen.disabled&&!ui.question.disabled);
});
test('speech chooses the right language, stops, and reports a missing voice',()=>{
  const ui=setup();
  let active;
  window.SpeechSynthesisUtterance=globalThis.SpeechSynthesisUtterance=class{constructor(t){this.text=t;}};
  window.speechSynthesis={getVoices:()=>[{lang:'ta-IN'}],speak:u=>active=u,cancel:()=>active=null};
  const stop=audioControls();
  document.getElementById('brief-language').value='ta-IN';
  document.getElementById('findings').innerText='வெப்பநிலை';
  document.getElementById('mechanism').innerText='';
  ui.listen.onclick();
  assert.equal(active.voice.lang,'ta-IN');
  assert.match(active.text,/வெப்பநிலை/);
  stop();
  assert.equal(active,null);
  ui['brief-language'].value='gu-IN';
  ui.listen.onclick();
  assert.match(ui['audio-notice'].textContent,/Install/);
});
