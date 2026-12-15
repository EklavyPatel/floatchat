const $=id=>document.getElementById(id);
const terms=['temperature','salinity','pressure','oxygen','chlorophyll'];
const codes=['TEMP','PSAL','PRES','DOXY','CHLA'];
export const languages={
  'hi-IN':{script:/[ऀ-ॿ]/u,terms:['तापमान','लवणता','दबाव','ऑक्सीजन','क्लोरोफिल'],
    explain:['चार्ट समझाओ','समझाओ','इस चार्ट को समझाओ','सारांश'],strip:s=>s.replace(/^(अब |यहाँ )/,'').replace(/ दिखा(ओ|इए)$/,''),
    median:'का माध्यक',empty:'कोई माप उपलब्ध नहीं है।',profiles:'प्रोफ़ाइल',floats:'फ़्लोट',detail:'विवरण',
    context:'गहराई और स्थान के साथ समुद्री परिस्थितियाँ बदल सकती हैं।',limit:'सीमित माप से बदलाव का कारण सिद्ध नहीं होता।'},
  'gu-IN':{script:/[઀-૿]/u,terms:['તાપમાન','ખારાશ','દબાણ','ઓક્સિજન','હરિતદ્રવ્ય'],
    explain:['ચાર્ટ સમજાવો','આ ચાર્ટ સમજાવો','સારાંશ'],strip:s=>s.replace(/^હવે /,'').replace(/ બતાવો$/,'').replace('ક્ષારતા','ખારાશ'),
    median:'નું મધ્યક',empty:'કોઈ માપ ઉપલબ્ધ નથી.',profiles:'પ્રોફાઇલ',floats:'ફ્લોટ',detail:'વિગતો',
    context:'ઊંડાઈ અને સ્થળ પ્રમાણે સમુદ્રની સ્થિતિ બદલાઈ શકે છે.',limit:'મર્યાદિત માપથી ફેરફારનું કારણ સાબિત થતું નથી.'},
  'ta-IN':{script:/[஀-௿]/u,terms:['வெப்பநிலை','உப்புத்தன்மை','அழுத்தம்','ஆக்சிஜன்','பச்சையம்'],
    explain:['வரைபடத்தை விளக்கு','வரைபடத்தை விளக்கவும்','சுருக்கம்'],strip:s=>s.replace(/^(இப்போது )/,'').replace(/ (காட்டு|காட்டவும்)$/,'').replace('வெப்பநிலையை','வெப்பநிலை').replace('உப்புத்தன்மையை','உப்புத்தன்மை').replace('அழுத்தத்தை','அழுத்தம்'),
    median:'நடுநிலை மதிப்பு',empty:'அளவீடுகள் இல்லை.',profiles:'சுயவிவரங்கள்',floats:'மிதவைகள்',detail:'விவரங்கள்',
    context:'ஆழம் மற்றும் இடத்தைப் பொறுத்து கடல் நிலை மாறலாம்.',limit:'குறைவான அளவீடுகளால் மாற்றத்தின் காரணத்தை உறுதிப்படுத்த முடியாது.'}
};
export function localized(a,lang){
  const t=languages[lang];
  if(!t||!a?.counts.rows||a.units.length!==1)return '';
  const common=a.groups[0].bins.find(b=>a.groups.every(g=>g.bins.some(v=>v.bin===b.bin)));
  const parts=a.groups.map((g,i)=>{
    const b=common?g.bins.find(v=>v.bin===common.bin):g.bins[0];
    return 'AB'[i]+' · '+(b?b.min+'–'+b.max+' m · '+(t.terms[codes.indexOf(a.filters.variable)]||a.filters.variable)+' '+t.median+' '+b.median.toFixed(3)+' '+a.units[0]:t.empty);
  });
  return parts.join(' / ')+' · '+a.counts.profiles+' '+t.profiles+' · '+a.counts.floats+' '+t.floats+'. '+t.limit;
}
export function command(question){
  const lang=Object.keys(languages).find(k=>languages[k].script.test(question));
  if(!lang)return {};
  const t=languages[lang],key=question.replace(/[।?!.,]/g,'').trim();
  return {lang,explain:t.explain.includes(key),variable:terms[t.terms.indexOf(t.strip(key))]};
}
export function voiceInput(){
  const Recognition=window.SpeechRecognition||window.webkitSpeechRecognition;
  const mic=$('mic'),status=$('voice-feedback'),question=$('question');
  if(!Recognition){mic.disabled=true;mic.title='Dictation unavailable in this browser. Type your question.';return;}
  let current;
  const done=()=>{
    current=null;mic.textContent='Voice';mic.setAttribute('aria-pressed','false');
    if(status.textContent==='Listening…')status.textContent='No speech detected. Try again.';
  };
  function cancel(){
    const input=current;
    if(!input)return;
    done();status.textContent='';
    try{input.abort();}catch{}
  }
  $('language').addEventListener('change',cancel);
  $('ask').addEventListener('submit',cancel,true);
  window.addEventListener('pagehide',cancel);
  mic.onclick=()=>{
    if(current){try{current.stop();}catch{cancel();}return;}
    try{
      const input=current=new Recognition();
      input.lang=$('language').value;
      mic.textContent='Stop';mic.setAttribute('aria-pressed','true');status.textContent='Listening…';
      input.onresult=e=>{
        if(current!==input)return;
        question.value=e.results[0][0].transcript.slice(0,question.maxLength);
        status.textContent='Review before sending.';question.focus();
      };
      input.onerror=e=>{
        if(current!==input)return;
        status.textContent=({'not-allowed':'Microphone blocked. Allow access or type instead.',
          'audio-capture':'No microphone found. Type instead.','no-speech':'No speech detected. Try again.',
          network:'Speech service offline. Type instead.'})[e.error]||'Dictation unavailable. Type instead.';
        done();
      };
      input.onend=()=>{if(current===input)done();};
      input.start();
    }catch{status.textContent='Could not start dictation. Type instead.';done();}
  };
}
export function audioControls(){
  const synth=window.speechSynthesis,button=$('listen'),notice=$('audio-notice');
  let current;
  function reset(){
    current=null;button.textContent='Listen';button.setAttribute('aria-pressed','false');
  }
  function stop(){
    if(current){reset();synth.cancel();}
    notice.textContent='';
  }
  reset();
  if(!synth||!window.SpeechSynthesisUtterance){button.disabled=true;button.title='Speech playback unavailable';return stop;}
  button.onclick=()=>{
    if(current){stop();return;}
    const lang=$('brief-language').value,voices=synth.getVoices();
    const match=voices.find(v=>v.lang===lang)||voices.find(v=>v.lang.split(/[-_]/)[0]===lang.slice(0,2));
    if(voices.length&&!match){notice.textContent='Install a voice for this language to listen.';return;}
    const u=current=new SpeechSynthesisUtterance($('findings').innerText+' '+$('mechanism').innerText);
    u.lang=lang;if(match)u.voice=match;
    u.onend=()=>{if(current===u)reset();};
    u.onerror=()=>{if(current===u){reset();notice.textContent='Check installed voices.';}};
    notice.textContent='';button.textContent='Stop';button.setAttribute('aria-pressed','true');
    try{synth.speak(u);}catch{u.onerror();}
  };
  return stop;
}
