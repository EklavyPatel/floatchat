const test = require('node:test');
const assert = require('node:assert/strict');
const bridge = require('../apps/web/api/bridge.js');

function response(){
  return {
    headers:{}, status(code){this.code=code;return this;},
    setHeader(k,v){this.headers[k]=v;},json(data){this.data=data;},
    write(chunk){this.chunk=chunk;},end(){this.ended=true;}
  };
}
const host='floatchat-ocean-nine.vercel.app';
const request={method:'POST',headers:{host,origin:'https://'+host},body:{},
  url:'/api/bridge?route=search&limit=1',query:{route:'search'}};

test('rejects invalid route and foreign writes before contacting Render',async()=>{
  for (const [fields,status] of [[{query:{route:'../other'}},400],
      [{headers:{host,origin:'https://example.org'}},403],[{method:'PATCH'},400]]){
    const res=response();
    await bridge({...request,...fields},res);
    assert.equal(res.code,status);
  }
});

test('passes only FloatChat session and returns the upstream download',async t=>{
  const session='floatchat_session='+'a'.repeat(43);
  const fetchMock=t.mock.method(global,'fetch',async()=>new Response('zip',{
    headers:{'content-disposition':'attachment','set-cookie':session+'; Secure'}}));
  const res=response();
  await bridge({...request,headers:{...request.headers,cookie:'other=x; '+session}},res);
  const [url,options]=fetchMock.mock.calls[0].arguments;
  assert.equal(url,'https://floatchat-ocean.onrender.com/api/v1/search?limit=1');
  assert.equal(options.headers.cookie,session);
  assert.equal(res.headers['content-disposition'],'attachment');
  assert.equal(res.headers['set-cookie'],session+'; Secure');
  assert.equal(Buffer.from(res.chunk).toString(),'zip');
});

test('only forwards a valid research key',async t=>{
  const mock=t.mock.method(global,'fetch',async()=>new Response('{}'));
  for(const key of ['a'.repeat(64),'bad']){
    await bridge({...request,headers:{...request.headers,'x-research-key':key}},response());
  }
  assert.equal(mock.mock.calls[0].arguments[1].headers['x-research-key'],'a'.repeat(64));
  assert.equal(mock.mock.calls[1].arguments[1].headers['x-research-key'],undefined);
});

test('passes bearer credentials only to the fixed backend and rejects malformed credentials',async t=>{
  const mock=t.mock.method(global,'fetch',async()=>new Response('{}'));
  const authorization='Bearer '+'x'.repeat(60);
  await bridge({...request,headers:{...request.headers,authorization}},response());
  assert.equal(mock.mock.calls[0].arguments[1].headers.authorization,authorization);
  const denied=response();
  await bridge({...request,headers:{...request.headers,authorization:'Basic nope'}},denied);
  assert.equal(denied.code,401);
  assert.equal(mock.mock.calls.length,1);
});
