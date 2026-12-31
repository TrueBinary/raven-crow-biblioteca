"""Synchronize Biblioteca do Corvo with the existing homepage book inventory.

Do not invent prices, editions, physical cover photos or availability.
The source-of-truth titles, authors and search URLs remain in index.html.
"""
from pathlib import Path
from html import escape
from urllib.parse import urlencode
import json
import re

ROOT=Path(__file__).resolve().parent
PUBLIC=ROOT/'public'
home=(ROOT/'index.html').read_text(encoding='utf-8')
data_match=re.search(r'const books = (\[.*?\]);\s*function amazonUrl',home,re.S)
tag_match=re.search(r"const AMAZON_ASSOCIATE_TAG\s*=\s*'([^']*)';",home)
if not data_match or not tag_match:raise RuntimeError("Homepage book inventory unavailable")
inventory=json.loads(data_match.group(1))
ASSOCIATE_TAG=tag_match.group(1).strip()
WHY={
'olavo-jardim':"Para acompanhar diretamente a interpretação do autor sobre cultura e espiritualidade, identificando suas fontes, argumentos e pontos de contestação antes de formar uma opinião.",
'olavo-nova-era':"Para compreender como o autor aproxima debates filosóficos e disputas culturais e avaliar, com outras leituras, as conexões que ele propõe.",
'olavo-imbecil':"Para conhecer uma intervenção polêmica no debate intelectual brasileiro e refletir sobre a qualidade dos argumentos, o papel da crítica e seus limites.",
'tomas-reino':"Para examinar, a partir de um texto clássico, o bem comum, as virtudes do governante e os limites do poder, temas que continuam presentes em discussões sobre política.",
'tomas-suma':"Para ter uma obra de referência em filosofia e teologia sobre razão, fé, virtudes e justiça. É uma leitura de estudo, especialmente útil com a escolha cuidadosa do volume.",
'tomas-ente':"Para entrar na metafísica tomista por um texto relativamente breve e desenvolver um vocabulário mais rigoroso para discutir ser, essência e existência.",
'platao-apologia':"Para refletir sobre coragem intelectual, exame da própria vida e conflitos entre convicção e autoridade por meio de um diálogo fundador da filosofia ocidental.",
'platao-criton':"Para pensar o conflito entre obrigação legal e juízo de consciência, comparando os argumentos do diálogo com dilemas morais e jurídicos atuais.",
'platao-fedon':"Para acompanhar uma discussão filosófica sobre a alma, a morte e o sentido da vida examinada, distinguindo os argumentos de Platão de nossas próprias crenças.",
'platao-republica':"Para estudar as perguntas de Platão sobre justiça, educação, virtude e organização da cidade, mesmo quando se discorda de suas respostas políticas.",
'hoppe-democracia':"Para conhecer uma crítica controversa às instituições democráticas e examiná-la com argumentos contrários, distinguindo diagnóstico histórico, teoria e juízos normativos.",
'hoppe-socialismo':"Para comparar as categorias econômicas e os argumentos sobre propriedade e coordenação social apresentados por Hoppe com perspectivas econômicas alternativas.",
'hoppe-etica':"Para aprofundar uma defesa filosófica da propriedade privada e estudar seus pressupostos, objeções e implicações sem confundir a posição do autor com consenso acadêmico.",
'mises-seis-licoes':"Para conhecer de forma introdutória conceitos de mercado, moeda, inflação e intervenção estatal na tradição austríaca, complementando a leitura com outras escolas econômicas.",
'mises-acao-humana':"Para quem pretende estudar sistematicamente a argumentação de Mises sobre ação, preços e cálculo econômico; uma obra densa, mais indicada para leitura continuada."
}
CATS={'olavo':'Olavo de Carvalho','tomas':'São Tomás de Aquino','platao':'Platão e Sócrates','hoppe':'Hans-Hermann Hoppe','mises':'Ludwig von Mises'}
ids=set()
books=[]
for book in inventory:
    slug=book.get('id','')
    if not re.fullmatch(r'[a-z0-9-]+',slug) or slug in ids:raise ValueError("Invalid or duplicate book id")
    if slug not in WHY:raise ValueError("Add an editorial reason for book "+slug)
    if book.get('category') not in CATS:raise ValueError("Unknown category")
    ids.add(slug)
    books.append({**book,'whyRead':WHY[slug]})
payload={'schemaVersion':1,'source':'index.html — Biblioteca do Corvo','associateTag':ASSOCIATE_TAG,'books':books}
(PUBLIC/'livros.json').write_text(json.dumps(payload,ensure_ascii=False,indent=2),encoding='utf-8')
header_match=re.search(r'<header class="rc-global-header">.*?</header>',home,re.S)
if not header_match:raise ValueError("Shared header not found")
header=header_match.group(0)
def render_book(book):
    slug=escape(book['id'])
    title=escape(book['title'])
    author=escape(book['author'])
    color=book.get('color','')
    if not re.fullmatch(r'#[0-9a-fA-F]{6}',color):
        color='#a75d58'
    params={'k':book.get('query') or book['title']+' '+book['author']}
    if ASSOCIATE_TAG:
        params['tag']=ASSOCIATE_TAG
    url=escape('https://www.amazon.com.br/s?'+urlencode(params))
    note='Link de afiliado · ver condições' if ASSOCIATE_TAG else 'Busca externa · preços não verificados'
    return (f'<article class="rc-book" data-id="{slug}">'
            f'<div class="rc-book-cover" style="--cover-color:{color}" aria-hidden="true">'
            f'<span class="rc-book-cover-stripe">RAVEN CROW / LEITURA</span><strong>{title}</strong>'
            f'<span class="rc-book-cover-author">{author}</span></div>'
            f'<div class="rc-book-content"><div class="rc-book-category">{escape(CATS[book["category"]])}</div>'
            f'<h3 id="book-{slug}-title">{title}</h3><p class="rc-book-author">{author}</p>'
            f'<p class="rc-book-description">{escape(book["description"])}</p>'
            f'<section class="rc-book-reason"><h4>Por que vale a leitura</h4><p>{escape(book["whyRead"])}</p></section>'
            f'<div class="rc-book-bottom"><a class="rc-book-cta" id="book-{slug}-cta" href="{url}" '
            f'target="_blank" rel="noopener noreferrer sponsored" aria-labelledby="book-{slug}-cta book-{slug}-title" '
            f'data-track="book" data-placement="livros-catalogo">Consultar edições na Amazon Brasil ↗</a>'
            f'<small class="rc-book-affiliate">{note}</small></div></div></article>')
cards=''.join(render_book(b) for b in books)
page='''<!doctype html><html lang="pt-BR"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><meta name="theme-color" content="#090a0c">
<title>Biblioteca do Corvo — Livros para pensar | Raven Crow</title>
<meta name="description" content="Conheça a curadoria do Raven Crow: filosofia, história das ideias, teologia e economia. Leia um resumo, descubra por que vale a leitura e consulte edições disponíveis.">
<meta property="og:type" content="website">
<meta property="og:title" content="Biblioteca do Corvo | Raven Crow">
<meta property="og:description" content="15 leituras selecionadas, com resumos e razões para ler cada obra.">
<link rel="canonical" href="https://ravencrow.cloud/livros">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Barlow+Condensed:wght@700;800;900&family=DM+Sans:wght@400;500;600;700;800&display=swap">
<link rel="stylesheet" href="raven-navigation.css"><link rel="stylesheet" href="raven-books.css">
<script defer src="raven-navigation.js"></script></head>
<body class="rc-books">'''+header+'''
<main id="main-content" class="rc-books-main">
<section class="rc-books-hero" aria-labelledby="book-title">
<p class="rc-books-eyebrow">RAVEN CROW / CURADORIA DE LEITURAS</p>
<h1 id="book-title">BIBLIOTECA <em>DO CORVO.</em></h1>
<p>Livros para ir além das manchetes: entenda as ideias, conheça seus autores e decida o que merece entrar na sua estante.</p>
<div class="rc-books-hero-meta"><strong id="book-count">'''+str(len(books))+''' livros selecionados</strong><span>Filosofia · Teologia · Economia · Debate intelectual</span></div>
</section>
<section class="rc-books-collection" aria-labelledby="books-heading">
<div class="rc-books-intro"><div><p class="rc-books-eyebrow">LEITURAS COM PROPÓSITO</p><h2 id="books-heading">O que ler — e por quê?</h2></div><p>Uma seleção comentada. Cada indicação explica o conteúdo e <strong>Por que vale a leitura</strong> de cada título, além de indicar onde consultar edições.</p></div>
<section class="rc-reading-paths" aria-labelledby="reading-paths-heading">
<h3 id="reading-paths-heading">Por onde começar?</h3>
<ul>
<li><a href="/livros?autor=mises#books-heading">Economia e inflação</a><p>Comece por As Seis Lições; avance para Ação Humana se quiser estudar a teoria com mais profundidade. Compare com outras escolas econômicas.</p></li>
<li><a href="/livros?autor=platao#books-heading">Filosofia e justiça</a><p>Leia Apologia de Sócrates e depois Críton. A República é uma etapa mais longa para explorar justiça, educação e governo.</p></li>
<li><a href="/livros?autor=tomas#books-heading">Razão, fé e bem comum</a><p>Comece por Do Reino para pensar o governo; use O Ente e a Essência para estudar metafísica antes de consultar temas da Suma Teológica.</p></li>
</ul>
</section>
<details class="rc-reading-exercise">
<summary id="inflation-exercise">Exercício de 2 minutos: inflação e poder de compra</summary>
<p>Imagine uma cesta com R$ 60 em alimentação e R$ 40 em transporte. A alimentação sobe 10% e o transporte cai 5%. A cesta ficou mais cara ou mais barata?</p>
<p>Resposta: R$ 66 + R$ 38 = R$ 104. A cesta subiu 4%, embora um dos preços tenha caído. Um índice de inflação mede a variação de uma cesta com pesos diferentes; o gasto de cada pessoa pode fugir da média.</p>
<p>Repita o exercício com três despesas do seu mês. Os números acima são ilustrativos, não dados oficiais. Consulte a explicação do IBGE para conhecer a metodologia.</p>
<p><a href="https://www.ibge.gov.br/explica/inflacao.php" rel="noopener noreferrer" target="_blank">Entenda o IPCA no IBGE ↗</a></p>
<p class="rc-reading-support">Este exercício e a curadoria são gratuitos. <a href="/apoie">Conheça o apoio voluntário ao Raven Crow ↗</a></p>
</details>
<section class="rc-reading-exercise rc-ebook-offer" aria-labelledby="ebook-offer-title">
<p class="rc-books-eyebrow">GUIA DIGITAL ORIGINAL · EDIÇÃO PILOTO</p>
<h3 id="ebook-offer-title">Economia sem manchete</h3>
<p>Sete dias de exercícios para entender inflação, juros e poder de compra. PDF em português, 11 páginas, com referências e acesso imediato após o pagamento.</p>
<p>Preço do guia: R$ 14,90. No Pix, total de R$ 15,89 com a taxa da Cakto; confira o valor final no checkout.</p>
<p><a class="rc-book-cta" href="https://pay.cakto.com.br/38buga7_1590375" data-track="ebook" data-placement="library-ebook" rel="noopener noreferrer">Conhecer a oferta e comprar na Cakto ↗</a></p>
</section>
<div class="rc-books-filters" role="group" aria-label="Filtrar livros por autor">
<button type="button" data-category="todos" aria-pressed="true" disabled>Todos</button>'''
for cat,author in CATS.items():
    page+='<button type="button" data-category="'+cat+'" aria-pressed="false" disabled>'+escape(author)+'</button>'
page+='''</div>
<div class="rc-books-list" id="book-grid" aria-live="polite">'''+cards+'''</div>
</section>
<section class="rc-books-next"><p class="rc-books-eyebrow">LEIA ANTES DE ESCOLHER</p><h2>Um livro não precisa confirmar o que você já pensa.</h2><p>Os autores desta lista têm perspectivas distintas e, em alguns casos, controversas. Compare interpretações, consulte o texto original e forme seu próprio juízo.</p>
<a href="/coluna">Explore a Coluna do Corvo ↗</a></section>
<aside class="rc-books-disclosure" aria-label="Divulgação de afiliados"><h2>Divulgação de afiliados</h2>
<p>Os links levam a buscas de edições na Amazon Brasil e podem conter identificação de afiliado. O Raven Crow pode receber comissão em compras qualificadas. Os preços, formatos e estoques dependem da loja; confira a edição antes de comprar.</p>
<p>As recomendações são editoriais, não implicam concordância integral com os autores e não representam promessa de benefício financeiro ou pessoal.</p></aside>
</main><footer class="rc-books-footer">© Raven Crow · <a href="/sobre">Sobre</a> · <a href="/coluna">Coluna</a> · <a href="/">Início</a></footer>
<script defer src="raven-books.js"></script><script defer src="raven-analytics.js"></script>
</body></html>'''
(PUBLIC/'livros.html').write_text(page,encoding='utf-8')
from raven_seo import build as build_seo
build_seo(ROOT)
print('Imported',len(books),'books from homepage, built the independent catalogue page')
