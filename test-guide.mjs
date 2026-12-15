import {readFileSync} from 'node:fs'
import vm from 'node:vm'
import assert from 'node:assert/strict'
const el=()=>({value:'',children:[],append(e){this.children.push(e)},add(){},replaceChildren(){this.children=[]}})
const inputs={}
const document={createElement:el,getElementById(id){return inputs[id]??=el()}}
const page=readFileSync('HRA-guide.html','utf8')
vm.runInNewContext(page.split('<script>')[1].split('</script>')[0],{document,Option:class{}})
assert.equal(inputs.grid.children.length,160)
inputs.q.value='storage';inputs.q.oninput()
assert(inputs.grid.children.length>0&&inputs.grid.children.length<160)
inputs.clear.onclick();inputs.kind.value='grant';inputs.kind.oninput()
assert.equal(inputs.grid.children.length,8)
