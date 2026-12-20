import {readFileSync} from 'node:fs'
import assert from 'node:assert/strict'
const base='http://127.0.0.1:18371'
const page=await (await fetch(base)).text()
assert.equal(page,readFileSync('index.html','utf8'))
const b={},o={},f={files:[]}
const send=new Function('b','o','f','fetch',page.split('<script>')[1].split('</script>')[0]+';return b.onclick')(b,o,f,(url,opt)=>fetch(base+url,opt))
for(const [size,expect] of [[0,'765f51ae'],[3,'f007732d'],[204801,'超出范围']]){
 if(size) f.files=[{size,arrayBuffer:async()=>new Uint8Array(size).fill(97)}]
 await send()
 console.log(o.value)
 assert(o.value.includes(expect))
}
