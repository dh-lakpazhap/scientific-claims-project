"""Validate released data, IDs, page coverage, source checksums and table inventories."""
import collections,hashlib,json,re,unicodedata
from pathlib import Path
import fitz
import jsonschema
ROOT=Path(__file__).resolve().parents[1]
schema=json.loads((ROOT/'paper.schema.json').read_text(encoding='utf-8'))
sources=json.loads((ROOT/'sources.json').read_text(encoding='utf-8'))
regions=json.loads((ROOT/'table_regions.json').read_text(encoding='utf-8'))
results=[]
for meta in sources:
    pid=meta['paper_id'];path=ROOT/'data/papers'/f'{pid}.json'
    data=json.loads(path.read_text(encoding='utf-8'));jsonschema.validate(data,schema)
    assert data['paper_id']==pid and data['title']==meta['title']
    pdf=ROOT/meta['pdf_path'];assert hashlib.sha256(pdf.read_bytes()).hexdigest()==meta['pdf_sha256']
    doc=fitz.open(pdf);blocks=data['blocks'];ids=[b['bid'] for b in blocks]
    assert len(ids)==len(set(ids))
    assert ids==[f'b{i:03d}' for i in range(1,len(ids)+1)]
    assert set(b['page'] for b in blocks)==set(range(1,len(doc)+1))
    assert [b['page'] for b in blocks]==sorted(b['page'] for b in blocks)
    allids=[x for b in blocks for x in b['source_line_ids']]
    assert len(allids)==len(set(allids))
    for b in blocks:
        assert hashlib.sha256(b['text'].encode()).hexdigest()==b['content_sha256']
        assert b['section'].strip() and b['text'].strip()
        assert not ({'verdict','supporting_eids','predicted_eids','evidence_pack','rationale_short'}&b.keys())
        if b['kind']=='table':assert (ROOT/b['image_path']).is_file()
    expected=collections.Counter((r['page'],r['label'],r.get('part',1)) for r in regions[pid])
    observed=collections.Counter((b['page'],b['label'],b['table_part']) for b in blocks if b['kind']=='table')
    assert expected==observed
    for pn,page in enumerate(doc,1):
        source=[]
        for pb in page.get_text('dict',flags=fitz.TEXTFLAGS_DICT & ~fitz.TEXT_PRESERVE_IMAGES)['blocks']:
            for line in pb.get('lines',[]):
                s=unicodedata.normalize('NFKC',''.join(x['text'] for x in line['spans'])).replace('\u00ad','').strip()
                if not s:continue
                if re.fullmatch(r'\d+',s) and line['bbox'][1]>page.rect.height-65:continue
                if pid=='P01' and line['bbox'][1]<60 and s==meta['title']:continue
                if s.startswith('arXiv:') and line['dir']!=(1.0,0.0):continue
                source.append(s)
        pageblocks=[b for b in blocks if b['page']==pn]
        actual=''.join(b['text'] for b in pageblocks)
        assert collections.Counter(re.sub(r'\s','',actual))==collections.Counter(re.sub(r'\s','',''.join(source))),(pid,pn,'missing or invented characters')
    result={'paper_id':pid,'pages':len(doc),'blocks':len(blocks),'table_blocks':sum(b['kind']=='table' for b in blocks),'unique_tables':len({b['label'] for b in blocks if b['kind']=='table'}),'captions':sum(b['kind']=='caption' for b in blocks),'status':'PASS'}
    results.append(result);print(result)
(ROOT/'reports/validation.json').write_text(json.dumps({'status':'PASS','papers':results},ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print(f"PASS: {len(results)} papers, {sum(r['pages'] for r in results)} pages, schema, IDs, text-layer character preservation, table inventory, source hashes.")
