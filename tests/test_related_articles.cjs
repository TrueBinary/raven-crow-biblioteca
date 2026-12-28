// node tests/test_related_articles.cjs
const assert = require('node:assert');
const {pool, pickRelated, imagePath} = require('../public/raven-related.js');
const all = pool(require('../public/editorial-feed.json'), require('../public/coluna-ensaios.json'));
const keys = new Set(all.map(a => a.kind + '/' + a.id));
assert.ok(all.some(a => a.kind === 'coluna') && all.some(a => a.kind === 'noticias'), 'notícias e Coluna no mesmo conjunto');
for (const cur of all) {
  const r = pickRelated(cur, all, 3);
  assert.ok(r.length <= 3);
  assert.ok(r.every(a => a.kind + '/' + a.id !== cur.kind + '/' + cur.id && keys.has(a.kind + '/' + a.id)), 'nunca a própria página nem item inventado');
}
const a = {kind: 'noticias', id: 'x', category: 'ECONOMIA', title: 'Inflação e salário real', subtitle: ''};
const items = [a, {kind: 'noticias', id: 'b', category: 'Justiça e economia', title: 'Outro', date: '2026-11-01'},
  {kind: 'noticias', id: 'c', category: 'MUNDO', title: 'Paraguai', date: '2026-11-07'},
  {kind: 'coluna', id: 'x', category: 'MUNDO', title: 'Salário real cai com inflação', date: '2026-11-02'}];
assert.deepStrictEqual(pickRelated(a, items, 3).map(x => x.kind + '/' + x.id).sort(), ['coluna/x', 'noticias/b'],
  'editoria e palavras contam; mesmo id em outra seção não é a própria página; sem relação fica fora');
assert.deepStrictEqual(pickRelated({kind: 'noticias', id: 'z', category: 'ESPORTE', title: 'Futebol', subtitle: ''}, items, 3), [], 'sem pertinente = bloco omitido');
assert.strictEqual(imagePath({id: 'q', image: '../etc/x.jpg'}, {}), null);
assert.strictEqual(imagePath({id: 'q'}, {covers: {q: 'editorial/covers/q.svg'}}), 'editorial/covers/q.svg');
console.log('ok', all.length, 'itens');
for (const cur of all) console.log((cur.kind + '/' + cur.id).slice(0, 48).padEnd(48), '->', pickRelated(cur, all, 3).map(x => x.kind[0] + ':' + x.id.slice(0, 26)).join(' | '));

// Localized links use the published slug, and omit incomplete translations.
const {pageRef, articlePath} = require('../public/raven-related.js');
const translated = {title: 'Energy market', facts:'Fact', analysis:'Analysis', counterpoint:'Counterpoint', category:'Economy', slug:'energy-market'};
const spanish = {...translated, title:'Mercado energético', category:'Economía', slug:'mercado-energetico'};
const feed = {articles:[{id:'mercado-energia-pt',title:'Mercado de energia',category:'Economia',en:translated,es:spanish},
  {id:'sem-versao',title:'Sem versão',en:{title:'Incomplete',slug:'incomplete'}},
  {id:'slug-antigo',title:'Antigo',en:{...translated,slug:undefined}}]};
const column = {essays:[{id:'ensaio-energia',title:'Energia',section:'Economia',en:{title:'The energy question',section:'Economics',paragraphs:['An argument.']},es:{title:'La energía',paragraphs:['Un argumento.']}},
  {id:'incompleto',title:'Incompleto',en:{title:'Missing paragraphs',paragraphs:[]}}]};
const en = pool(feed,column,'en');
assert.deepStrictEqual(en.map(x=>x.title),['Energy market','Energy market','The energy question'], 'English pool excludes untranslated and incomplete items');
assert.deepStrictEqual(en.map(x=>articlePath(x,'en')),['/en/news/energy-market/','/en/news/slug-antigo/','/en/column/ensaio-energia/']);
const es = pool(feed,column,'es');
assert.deepStrictEqual(es.map(x=>articlePath(x,'es')),['/es/noticias/mercado-energetico/','/es/columna/ensaio-energia/']);
assert.deepStrictEqual(pageRef('/en/news/energy-market/'),{lang:'en',kind:'noticias',slug:'energy-market'});
assert.deepStrictEqual(pageRef('/es/columna/ensaio-energia/'),{lang:'es',kind:'coluna',slug:'ensaio-energia'});
assert.deepStrictEqual(pageRef('/noticias/mercado-energia-pt/'),{lang:'pt',kind:'noticias',slug:'mercado-energia-pt'});
assert.strictEqual(pageRef('/en/library'),null);
assert.strictEqual(pageRef('/en/noticias/energy-market/'),null);
assert.strictEqual(imagePath(en[0],{covers:{'mercado-energia-pt':'editorial/covers/mercado-energia-pt.svg'}}),'editorial/covers/mercado-energia-pt.svg');
assert.ok(pickRelated(en[0],en,3).every(x=>x.id!==en[0].id), 'exclude current article even with localized slug');
console.log('localized recommendation regression tests passed');

// The analytics bootstrap must load the related cards on translated articles as well.
const vm = require('node:vm'), fs = require('node:fs');
const bootstrap = fs.readFileSync(require.resolve('../public/raven-analytics.js'),'utf8');
function loadedPaths(pathname){
  const scripts=[];
  const location=new URL(pathname,'https://ravencrow.cloud');
  vm.runInNewContext(bootstrap,{URL,location,fetch:async()=>({ok:false}),
    document:{currentScript:{src:'https://ravencrow.cloud/raven-analytics.js?v=test'},
      getElementById:()=>({}),createElement:()=>({}),head:{append:s=>scripts.push(s.src)}}});
  return scripts.map(src=>new URL(src).pathname);
}
for(const path of ['/noticias/a/','/coluna/a/','/en/news/a/','/en/column/a/','/es/noticias/a/','/es/columna/a/']){
  assert.deepStrictEqual(loadedPaths(path),['/raven-related.js'],'load related cards at '+path);
}
assert.deepStrictEqual(loadedPaths('/en/library'),[]);
const noCategories=pool({articles:[
  {id:'clima',title:'Clima',en:{...translated,title:'Weather forecast',category:undefined,slug:'weather'}},
  {id:'futebol',title:'Futebol',en:{...translated,title:'Football finals',category:undefined,slug:'football'}}
]},null,'en');
assert.deepStrictEqual(pickRelated(noCategories[0],noCategories,3),[],'missing categories are not evidence of relatedness');

// Render the real browser script in an isolated DOM/fetch fixture: localized heading and
// canonical link, original image ID, and no request to an unavailable translation.
(async()=>{
  class Element {
    constructor(tag){this.tag=tag;this.children=[];this.style={};this.attributes={};this.classList={add(){}}}
    append(...items){this.children.push(...items)}
    setAttribute(k,v){this.attributes[k]=v}
    querySelector(){return null}
    addEventListener(){}
  }
  const script=fs.readFileSync(require.resolve('../public/raven-related.js'),'utf8');
  for(const [path,lang,expectedHeading] of [
    ['/en/news/energy-market/','en','Read also'],
    ['/es/noticias/mercado-energetico/','es','Más noticias']
  ]){
    const testFeed={articles:[feed.articles[0],{...feed.articles[0],id:'outro-artigo',title:'Outro',
      en:{...translated,title:'Energy costs',slug:'energy-costs'},es:{...spanish,title:'Fútbol final',category:undefined,slug:'football-final'}},
      feed.articles[1]]};
    const main=new Element('main'), requested=[];
    const context={URL,location:new URL(path,'https://ravencrow.cloud'),window:{},
      document:{currentScript:{src:'https://ravencrow.cloud/raven-related.js'},getElementById:()=>null,
        createElement:t=>new Element(t),querySelector:s=>s==='main'?main:null,head:new Element('head')},
      fetch:async(u,opts)=>{const p=new URL(u).pathname;
        if(opts?.method==='HEAD'){requested.push(p);return {ok:true}}
        return {ok:true,json:async()=>p==='/editorial-feed.json'?testFeed:p==='/coluna-ensaios.json'?{essays:[]}:
          {covers:{'outro-artigo':'editorial/covers/outro-artigo.svg'}}};
      }};
    vm.runInNewContext(script,context);
    await new Promise(setImmediate);
    assert.strictEqual(main.children.length,1,'related block rendered for '+path);
    const [h,grid]=main.children[0].children;
    assert.strictEqual(h.children[0]+h.children[1].textContent,expectedHeading);
    const expected=lang==='en'?'/en/news/energy-costs/':'/es/noticias/football-final/';
    assert.deepStrictEqual(requested,[expected]);
    assert.strictEqual(grid.children[0].href,expected);
    assert.strictEqual(grid.children[0].children[0].src,'https://ravencrow.cloud/editorial/covers/outro-artigo.svg');
  }
  console.log('localized related DOM/fetch fixture: passed');
})().catch(e=>{console.error(e);process.exitCode=1});
