import test from 'node:test';
import assert from 'node:assert/strict';
import {orderPreflight} from './linkwarden_order_preflight.mjs';
const l=(id,rank,date)=>({id,collectionOrder:rank,createdAt:date,url:'https://example.invalid/'+id});
const day=i=>`2024-01-0${i}T00:00:00.000Z`;
const fixture=(links,collectionOrder=[])=>({collectionOrder,collections:[{id:10,links}]});
test('manual ranks vs dates and collection preference',()=>{
 const data=fixture([l(1,9,day(1)),l(2,1,day(2))],[10]);const before=JSON.stringify(data);
 const r=orderPreflight(data);assert.deepEqual(r.link_orders,[{collection_id:10,approved:[1,2],predicted:[2,1],matched:false}]);
 assert.equal(r.collection_order_requires_review,true);assert.equal(r.collection_order_replayed,false);assert.equal(JSON.stringify(data),before);
});
test('tie of old link IDs differs from file order on equal date',()=>{
 const r=orderPreflight(fixture([l(8,2,day(1)),l(3,2,day(1))]));
 assert.deepEqual(r.link_orders[0].approved,[8,3]);assert.deepEqual(r.link_orders[0].predicted,[3,8]);
 const p=orderPreflight(fixture([l(3,2,day(1)),l(8,2,day(1))]));assert.equal(p.preserves_covered_fields,true);
});
test('import date overrides creation; empty explicit collection order',()=>{
 const a=l(1,2,day(1));a.importDate=day(3);
 const r=orderPreflight(fixture([a,l(2,1,day(2))]));assert.equal(r.preserves_covered_fields,true);
});
test('unknown or malformed evidence never claimed preserved',()=>{
 for(const data of [
  fixture([l(1,2,day(1)),l(1,4,day(2))]),
  fixture([l(1,NaN,day(1))]),fixture([l(1,2,'2024-02-30T00:00:00.000Z')]),
  fixture([l(1,2,'2024-01-01')]),fixture([], [11]),fixture([], [10,10]),
  {collections:[]},fixture([{...l(1,2,day(1)),url:''}])
 ])assert.throws(()=>orderPreflight(data));
});
