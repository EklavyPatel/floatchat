const target=document.getElementById('operations');
const element=(tag,text)=>{const n=document.createElement(tag);n.textContent=text;return n;};
try{
  const response=await fetch('/openapi.json');
  if(!response.ok)throw new Error('Schema unavailable.');
  const schema=await response.json();
  target.replaceChildren();
  for(const [path,operations] of Object.entries(schema.paths)) {
    for(const [method,op] of Object.entries(operations)){
      const section=element('details','');
      section.append(element('summary',method.toUpperCase()+' '+path+' · '+op.summary));
      const params=op.parameters||[];
      if(params.length){
        const list=element('ul','');
        for(const p of params)list.append(element('li',p.name+' · '+p.in+(p.required?' · required':'')));
        section.append(list);
      }
      const input=op.requestBody?.content?.['application/json']?.schema?.$ref?.split('/').at(-1);
      if(input&&schema.components.schemas[input])section.append(element('pre',JSON.stringify(schema.components.schemas[input],null,2)));
      target.append(section);
    }
  }
}catch(error){target.textContent=error.message;}
