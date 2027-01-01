import json
import re
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
PUBLIC=ROOT/'public'

class NewsAndBooksTests(unittest.TestCase):
 def test_news_page_uses_homepage_design_and_all_archive(self):
  html=(PUBLIC/'noticias.html').read_text(encoding='utf-8')
  js=(PUBLIC/'raven-frontpage.js').read_text(encoding='utf-8')
  for marker in ['data-feed-mode="all"','id="editorial-feed"','raven-unified.css','raven-frontpage.js','rc-mag-main','rc-mag-side','rc-global-header','raven-ad-visibility.js']:
   self.assertIn(marker,html,marker)
  self.assertIn("root.dataset.feedMode==='all'",js)
  self.assertIn("fetch('/editorial-feed.json'",js)
  self.assertIn("new URLSearchParams(location.search)",js)
  self.assertIn('hero.id=lead.id',js)
  self.assertIn('link.id=a.id',js)
  self.assertNotIn("fetch('noticias.json'",html)
 def test_news_articles_all_present_without_deduplication_loss(self):
  feed=json.loads((PUBLIC/'editorial-feed.json').read_text(encoding='utf-8'))['articles']
  self.assertGreaterEqual(len(feed),7)
  self.assertEqual(len(feed),len({a['id'] for a in feed}))
  html=(PUBLIC/'noticias.html').read_text(encoding='utf-8')
  for article in feed:
   self.assertIn('noticias/'+article['id']+'/',html)
 def test_books_imported_from_home_in_full(self):
  home=(ROOT/'index.html').read_text(encoding='utf-8')
  src=re.search(r'const books = (\[.*?\]);\s*function amazonUrl',home,re.S)
  self.assertIsNotNone(src)
  original=json.loads(src.group(1))
  imported=json.loads((PUBLIC/'livros.json').read_text(encoding='utf-8'))['books']
  self.assertEqual(len(original),len(imported))
  self.assertEqual({x['id'] for x in original},{x['id'] for x in imported})
  for book in imported:
   self.assertGreaterEqual(len(book.get('whyRead','')),75,book['id'])
   self.assertEqual(book['title'],next(x['title'] for x in original if x['id']==book['id']))
 def test_book_page_marketing_copy_and_accessible_filter(self):
  html=(PUBLIC/'livros.html').read_text(encoding='utf-8')
  js=(PUBLIC/'raven-books.js').read_text(encoding='utf-8')
  for marker in ['raven-books.css','raven-books.js','id="book-grid"','Por que vale a leitura','Divulgação de afiliados','raven-navigation.css']:
   self.assertIn(marker,html,marker)
  for marker in ["fetch('livros.json'",'amazon.com.br/s','new URLSearchParams','whyRead','aria-pressed']:
   self.assertIn(marker,js,marker)
  self.assertNotIn('R$ 99',html)
 def test_library_catalogue_is_available_before_javascript(self):
  from html import unescape
  from urllib.parse import urlparse, parse_qs
  for page, data in [('livros.html','livros.json'),('en/library.html','en/livros.json'),('es/libros.html','es/livros.json')]:
   html=(PUBLIC/page).read_text(encoding='utf-8')
   feed=json.loads((PUBLIC/data).read_text(encoding='utf-8'))
   cards=re.findall(r'<article class="rc-book" data-id="([^"]+)"[^>]*>(.*?)</article>',html,re.S)
   self.assertEqual([ident for ident,_ in cards],[b['id'] for b in feed['books']],page)
   for (ident,card), book in zip(cards,feed['books']):
    self.assertIn(book['whyRead'],unescape(card),ident)
    self.assertIn('data-track="book"',card,ident)
    self.assertIn('data-placement="livros-catalogo"',card,ident)
    href=re.search(r'<a[^>]+href="([^"]+)"[^>]*>',card)
    self.assertIsNotNone(href,ident)
    url=urlparse(unescape(href.group(1)))
    self.assertEqual(url.netloc,'www.amazon.com.br',ident)
    self.assertEqual(parse_qs(url.query).get('tag'),[feed['associateTag']] if feed['associateTag'] else None,ident)
 def test_library_has_localized_reading_paths(self):
  expected={'livros.html':('Por onde começar?','/livros'), 'en/library.html':('Where to start?','/en/library'), 'es/libros.html':('¿Por dónde empezar?','/es/libros')}
  for path, (title, url) in expected.items():
   html=(PUBLIC/path).read_text(encoding='utf-8')
   self.assertIn(title,html,path)
   for category in ('mises','platao','tomas'):
    self.assertIn('href="'+url+'?autor='+category+'#books-heading"',html,path)
 def test_library_has_free_inflation_exercise_in_each_edition(self):
  expected={'livros.html':('Exercício de 2 minutos: inflação e poder de compra','/apoie'),
            'en/library.html':('Two-minute exercise: inflation and purchasing power','/en/support'),
            'es/libros.html':('Ejercicio de 2 minutos: inflación y poder adquisitivo','/es/apoyo')}
  for path,(title,support) in expected.items():
   html=(PUBLIC/path).read_text(encoding='utf-8')
   panel=re.search(r'<details class="rc-reading-exercise".*?</details>',html,re.S)
   self.assertIsNotNone(panel,path)
   content=panel.group(0)
   self.assertIn(title,content,path)
   self.assertIn('https://www.ibge.gov.br/explica/inflacao.php',content,path)
   self.assertIn(f'href="{support}"',content,path)
   self.assertNotIn('data-track="pix"',content,path)
   self.assertNotIn('https://pixgg.com/',content,path)
 def test_ebook_offer_clear_price_language_and_checkout(self):
  expected={'livros.html':'PDF em português','en/library.html':'PDF in Portuguese','es/libros.html':'PDF en portugués'}
  for page, language in expected.items():
   html=(PUBLIC/page).read_text(encoding='utf-8')
   offer=re.search(r'<section class="rc-reading-exercise rc-ebook-offer".*?</section>',html,re.S)
   self.assertIsNotNone(offer,page)
   panel=offer.group(0)
   self.assertIn(language,panel,page)
   self.assertIn('R$ 14,90',panel,page)
   self.assertIn('R$ 15,89',panel,page)
   self.assertIn('href="https://pay.cakto.com.br/38buga7_1590375"',panel,page)
   self.assertIn('data-track="ebook" data-placement="library-ebook"',panel,page)
   self.assertGreater(offer.start(),html.index('</details>',html.index('id="inflation-exercise"')),page)
   self.assertEqual(html.count('https://pay.cakto.com.br/38buga7_1590375'),1,page)
 def test_home_exercise_link_resolves_to_visible_summary_in_each_language(self):
  editions=[(ROOT/'index.html',PUBLIC/'livros.html','/livros'),
            (PUBLIC/'en/index.html',PUBLIC/'en/library.html','/en/library'),
            (PUBLIC/'es/index.html',PUBLIC/'es/libros.html','/es/libros')]
  for home,library,url in editions:
   home_html=home.read_text(encoding='utf-8')
   library_html=library.read_text(encoding='utf-8')
   self.assertRegex(home_html,r'<a\b[^>]*href="'+url+r'#inflation-exercise"[^>]*data-track="library"[^>]*data-placement="homepage-inflation-exercise"[^>]*>',home)
   self.assertEqual(library_html.count('id="inflation-exercise"'),1,library)
   self.assertRegex(library_html,r'<details class="rc-reading-exercise">\s*<summary id="inflation-exercise">',library)
 def test_home_ebook_link_resolves_to_visible_paid_offer_in_each_language(self):
  editions=[(ROOT/'index.html',PUBLIC/'livros.html','/livros','Guia de economia (PDF)'),
            (PUBLIC/'en/index.html',PUBLIC/'en/library.html','/en/library','Economics guide (Portuguese PDF)'),
            (PUBLIC/'es/index.html',PUBLIC/'es/libros.html','/es/libros','Guía de economía (PDF en portugués)')]
  for home,library,url,label in editions:
   home_html=home.read_text(encoding='utf-8')
   library_html=library.read_text(encoding='utf-8')
   link=re.search(r'<a\b[^>]*href="'+url+r'#ebook-offer-title"[^>]*data-track="library"[^>]*data-placement="homepage-ebook"[^>]*>([^<]+)</a>',home_html)
   self.assertIsNotNone(link,home)
   self.assertIn(label,link.group(1),home)
   self.assertIn('R$ 14,90',link.group(1),home)
   self.assertEqual(home_html.count('data-placement="homepage-ebook"'),1,home)
   self.assertEqual(library_html.count('id="ebook-offer-title"'),1,library)
   self.assertNotIn('https://pay.cakto.com.br/38buga7_1590375',home_html,home)
 def test_inflation_articles_offer_matching_free_exercise_only(self):
  pairs=(
   ('noticias/fgv-inflacao-acelera-cinco-capitais-2026-12-28','noticias/banco-central-concurso-150-vagas-2026-12-28','/livros'),
   ('en/news/inflation-accelerates-in-five-of-seven-capitals-tracked-by-fgv-2026-12-28','en/news/brazil-central-bank-announces-150-technician-and-auditor-vacancies-2026-12-28','/en/library'),
   ('es/noticias/la-inflacion-se-acelera-en-cinco-de-las-siete-capitales-analizadas-por-la-fgv-2026-12-28','es/noticias/banco-central-de-brasil-convoca-150-plazas-para-tecnicos-y-auditores-2026-12-28','/es/libros'),
  )
  for yes,no,url in pairs:
   good=(PUBLIC/yes/'index.html').read_text(encoding='utf-8')
   other=(PUBLIC/no/'index.html').read_text(encoding='utf-8')
   self.assertIn(f'href="{url}#inflation-exercise" data-track="library" data-placement="article-inflation-exercise"',good,yes)
   self.assertNotIn('article-inflation-exercise',other,no)
 def test_book_clicks_distinguish_outbound_from_library_navigation(self):
  home=(ROOT/'index.html').read_text(encoding='utf-8')
  catalog=(PUBLIC/'raven-books.js').read_text(encoding='utf-8')
  for source, placement in [(home,'homepage-library'),(catalog,'livros-catalogo')]:
   self.assertIn('article.dataset.id=book.id',source)
   self.assertIn("link.dataset.track='book'",source)
   self.assertIn("link.dataset.placement='"+placement+"'",source)
  analytics=(PUBLIC/'raven-analytics.js').read_text(encoding='utf-8')
  self.assertIn("kind === 'book' ? 'book_clicked' : 'library_clicked'",analytics)
  self.assertIn("link.closest('[data-id]')?.dataset.id",analytics)
 @unittest.skipUnless(shutil.which('node'), 'Node.js required for click event regression')
 def test_catalog_book_click_events(self):
  subprocess.run(['node',str(ROOT/'tests/test_book_tracking.cjs')],check=True,capture_output=True,text=True)
 def test_build_pipeline_includes_pages_and_agent_rules(self):
  workflow=(ROOT/'.github/workflows/site-release.yml').read_text(encoding='utf-8')
  editorial=(ROOT/'EDITORIAL.md').read_text(encoding='utf-8')
  for marker in ['build-news-index.py','build-library.py','public/livros.json','public/noticias.html']:
   self.assertIn(marker,workflow,marker)
  for marker in ['coluna-ensaios.json','Política e sociedade','Filosofia e ideias','Fé e família','arquivo','livros.json']:
   self.assertIn(marker,editorial,marker)

if __name__=='__main__':
 unittest.main()
