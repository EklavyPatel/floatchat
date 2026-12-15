// Same-origin gateway for the static client. The only upstream is FloatChat.
const upstream = 'https://floatchat-ocean.onrender.com';
module.exports = async function bridge(req, res) {
  const url = new URL(req.url, 'https://localhost');
  const path = req.query.route;
  const origin = req.headers.origin;
  res.setHeader('Cache-Control', 'private, no-store');
  if (!['GET','POST','DELETE'].includes(req.method) || typeof path !== 'string' ||
      !/^[a-z0-9_-]+(?:\/[a-z0-9_-]+)*$/i.test(path)) return res.status(400).end();
  if (req.method !== 'GET' && origin !== 'https://' + req.headers.host)
    return res.status(403).json({message:'Use the FloatChat website.'});
  url.searchParams.delete('route');
  const headers = {origin:upstream};
  const auth=req.headers.authorization;
  if (auth!==undefined) {
    if (!/^Bearer [\w.-]{32,4096}$/.test(auth)) return res.status(401).end();
    headers.authorization=auth;
  }
  const key = req.headers['x-research-key'];
  if (/^[a-f0-9]{64}$/.test(key||'')) headers['x-research-key']=key;
  const cookie = (req.headers.cookie || '').match(/(?:^|;\s*)floatchat_session=([\w-]{43})(?:;|$)/);
  if (cookie) headers.cookie = 'floatchat_session=' + cookie[1];
  const body = req.method === 'POST' ? JSON.stringify(req.body) : undefined;
  if (body && Buffer.byteLength(body)>150000) return res.status(413).end();
  if (body) headers['content-type']='application/json';
  try {
    const result = await fetch(upstream+'/api/v1/'+path+url.search,
      {method:req.method,headers,body,redirect:'error',signal:AbortSignal.timeout(55000)});
    for(const key of ['content-type','content-disposition','x-request-id','set-cookie']){
      const value=result.headers.get(key);
      if(value) res.setHeader(key,value);
    }
    res.status(result.status);
    if (!result.body) return res.end();
    for await (const chunk of result.body) res.write(chunk);
    res.end();
  } catch {
    if (!res.headersSent) res.status(503).json({message:'Ocean data service is waking up. Retry shortly.'});
    else res.end();
  }
};
