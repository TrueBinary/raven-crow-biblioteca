const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const rootPath=require('node:path').resolve(__dirname,'..')+'/';
const feed=JSON.parse(fs.readFileSync(rootPath+'public/livros.json','utf8'));
function elem(tag) {
 return {tag,dataset:{},children:[],style:{setProperty(){}},setAttribute(){},append(...values){for(const v of values){this.children.push(v);v.parent=this}},replaceChildren(){this.children=[]},closest(sel){if(sel==='a[href]'&&this.tag==='a')return this;if(sel==='[data-id]'&&this.dataset.id)return this;return this.parent?.closest(sel)}};
}
(async()=>{
for(const [lang,path] of [['pt','/livros'],['en','/en/library'],['es','/es/libros']]){
 const grid=elem('div'), count=elem('div'), events=[];
 const ph={__SV:1,init(){},capture(event,props){events.push({event,...props})}};
 let listener;
 const document={documentElement:{lang},currentScript:null,getElementById(id){return id==='book-grid'?grid:id==='book-count'?count:null},querySelectorAll(){return []},querySelector(){return null},createElement:elem,addEventListener(type,fn){if(type==='click')listener=fn}};
 const context=vm.createContext({document,location:new URL('https://ravencrow.cloud'+path),window:{posthog:ph},URL,URLSearchParams,fetch:async u=>({ok:true,json:async()=>u==='livros.json'?feed:{key:'phc_test',host:'https://example.test'}})});
 await vm.runInContext(fs.readFileSync(rootPath+'public/raven-books.js','utf8'),context);
 vm.runInContext(fs.readFileSync(rootPath+'public/raven-analytics.js','utf8'),context);
 await new Promise(resolve=>setImmediate(resolve));
 assert.equal(grid.children.length,15);
 for (let i=0;i<feed.books.length;i++){
  const book=grid.children[i];const a=book.children[1].children.at(-1).children[0];
  listener({target:a}); // synthetic only, no external link or network
  assert.equal(events.at(-1).event,'book_clicked');
  assert.equal(events.at(-1).book_id,feed.books[i].id);
  assert.equal(events.at(-1).placement,'livros-catalogo');
  assert.equal(new URL(a.href).searchParams.get('tag'),feed.associateTag);
 }
 const nav=elem('a');nav.href='https://ravencrow.cloud'+path;nav.dataset.track='library';nav.dataset.placement='article_end';listener({target:nav});
 assert.equal(events.at(-1).event,'library_clicked');assert.equal(events.length,16);
 const offer=elem('a');offer.href='https://pay.cakto.com.br/38buga7_1590375';offer.dataset.track='ebook';offer.dataset.placement='library-ebook';listener({target:offer});
 assert.equal(events.at(-1).event,'ebook_checkout_clicked');assert.equal(events.at(-1).destination_host,'pay.cakto.com.br');assert.equal(events.at(-1).placement,'library-ebook');assert.equal(events.at(-1).book_id,null);assert.equal(events.length,17);
 console.log(lang, '15 book_clicked + 1 library_clicked + 1 ebook_checkout_clicked, no network');
 for (const category of ['mises','platao','tomas','unknown']) {
  const nextGrid=elem('div');
  const nextDocument={...document,getElementById(id){return id==='book-grid'?nextGrid:id==='book-count'?count:null}};
  const filtered=vm.createContext({document:nextDocument,location:new URL('https://ravencrow.cloud'+path+'?autor='+category+'#books-heading'),URL,URLSearchParams,fetch:async()=>({ok:true,json:async()=>feed})});
  await vm.runInContext(fs.readFileSync(rootPath+'public/raven-books.js','utf8'),filtered);
  assert.deepEqual(nextGrid.children.map(el=>el.dataset.id),feed.books.filter(b=>category==='unknown'||b.category===category).map(b=>b.id));
 }

 const fallbackGrid=elem('div');
 const fallbackCard=elem('article');fallbackCard.dataset.id=feed.books[0].id;
 fallbackGrid.append(fallbackCard);
 const fallbackDoc={...document,getElementById(id){return id==='book-grid'?fallbackGrid:id==='book-count'?count:null}};
 const offline=vm.createContext({document:fallbackDoc,location:new URL('https://ravencrow.cloud'+path),URL,URLSearchParams,fetch:async()=>({ok:false})});
 await vm.runInContext(fs.readFileSync(rootPath+'public/raven-books.js','utf8'),offline);
 assert.equal(fallbackGrid.children[0],fallbackCard,'Keep the server-rendered catalogue when the data request fails');
 const emptyGrid=elem('div');const emptyFallback=elem('article');emptyFallback.dataset.id=feed.books[0].id;emptyGrid.append(emptyFallback);
 const emptyDoc={...document,getElementById(id){return id==='book-grid'?emptyGrid:id==='book-count'?count:null}};
 const emptyContext=vm.createContext({document:emptyDoc,location:new URL('https://ravencrow.cloud'+path),URL,URLSearchParams,fetch:async()=>({ok:true,json:async()=>({books:[]})})});
 await vm.runInContext(fs.readFileSync(rootPath+'public/raven-books.js','utf8'),emptyContext);
 assert.equal(emptyGrid.children[0],emptyFallback,'Empty feed must not erase the initial catalogue');

}
})().catch(e=>{console.error(e);process.exitCode=1});
