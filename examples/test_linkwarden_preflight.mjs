import test from 'node:test';
import assert from 'node:assert/strict';
import {preflight} from './linkwarden_migration_preflight.mjs';
const a='https://example.invalid/a';
const l=(id,url)=>({id,url});
const c=(id,parentId,links)=>({id,parentId,links});
test('pin occurrence versus duplicate URL',()=>{
 const r=preflight({collections:[c(1,null,[l(10,a)]),c(2,1,[l(11,a)])],pinnedLinks:[l(10,a)]});
 assert.deepEqual(r.hierarchy_flattened,[2]);assert.deepEqual(r.pin_gain,[11]);assert.equal(r.preserves_covered_fields,false);
});
test('distinct and both pinned',()=>{
 for(const p of [[l(10,a)],[l(10,a),l(11,a)]]){
  const r=preflight({collections:[c(1,null,p.length===1?[l(10,a),l(11,a+'b')]:[l(10,a),l(11,a)])],pinnedLinks:p});
  assert.equal(r.preserves_covered_fields,true);
 }
});
test('normalization, invalid, absent URL and unresolved pin',()=>{
 const r=preflight({collections:[c(1,null,[l(10,' '+a+' '),l(11,'bad'),l(12,null)])],pinnedLinks:[l(10,' '+a+' '),l(13,a+'c')]});
 assert.deepEqual(r.pin_loss,[10]);assert.deepEqual(r.url_text_changed,[10]);assert.deepEqual(r.invalid_url_skipped,[11]);
 assert.deepEqual(r.url_absent_unknown,[12]);assert.deepEqual(r.unresolved_pinned_occurrence,[13]);
});
test('duplicate IDs and contradictory pin rejected',()=>{
 assert.throws(()=>preflight({collections:[c(1,null,[l(10,a),l(10,a)])],pinnedLinks:[]}));
 assert.throws(()=>preflight({collections:[c(1,null,[l(10,a)])],pinnedLinks:[l(10,a+'b')]}));
});
