const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert')
const html=fs.readFileSync(__dirname+'/../FM1-Preflight.html','utf8')
class Element{
 constructor(){this.value='';this.children=[]}
 add(x){if(!this.children.length)this.value=x.value;this.children.push(x)}
 append(x){this.children.push(x.textContent)}
 replaceChildren(){this.children=[]}
}
const els={}
const get=k=>els[k]??=new Element()
get('old').value='0x93000';get('size').value='140'
const ctx={document:{getElementById:get,createElement:()=>new Element()},Option:class{constructor(k,v){this.value=v}},crypto:require('node:crypto').webcrypto}
vm.runInNewContext(html.split('<script>')[1].split('</script>')[0],ctx)
async function test(){
 const output=()=>get('result').children.join(' ')
 assert.match(output(),/需复核/)
 get('model').value=2;get('model').onchange()
 assert.match(output(),/阻止/)
 get('size').value='124';get('size').onchange()
 assert.match(output(),/需复核/)
 get('old').value='0xCE000';get('old').onchange()
 assert.match(output(),/旧分区/)
 get('old').value='0x93000';get('size').value='140'
 for(const path of [null,...process.argv.slice(2)]){
 const data=path?fs.readFileSync(path):Buffer.from('unknown')
 get('file').files=[{size:data.length,arrayBuffer:async()=>data}]
 await get('file').onchange()
 console.log(path,output())
 assert.match(output(),!path?/未知文件/:path.includes('Sleep3')?/需复核/:/阻止/)
 }
}
test().catch(e=>{console.error(e);process.exitCode=1})
