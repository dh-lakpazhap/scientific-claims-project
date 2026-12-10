"""Rebuild the five frozen PDFs into semantic blocks. No claim-specific filtering."""
from __future__ import annotations
import collections, hashlib, json, re, shutil, unicodedata
from pathlib import Path
import fitz
ROOT=Path(__file__).resolve().parents[1]
CONF=json.loads((ROOT/'sources.json').read_text(encoding='utf-8'))
REGIONS=json.loads((ROOT/'table_regions.json').read_text(encoding='utf-8'))
FIGURES=json.loads((ROOT/'figure_regions.json').read_text(encoding='utf-8'))

def norm(s):
    return unicodedata.normalize('NFKC',s).replace('\u00ad','')

def union(lines):
    return [min(l['bbox'][0] for l in lines),min(l['bbox'][1] for l in lines),max(l['bbox'][2] for l in lines),max(l['bbox'][3] for l in lines)]

def joined(lines):
    # Keep source hyphens: removing them automatically can alter technical names.
    return '\n'.join(l['text'] for l in lines).strip()

def line_sort(lines):
    return sorted(lines,key=lambda l:(round(l['bbox'][1]/2)*2,l['bbox'][0],l['index']))

def table_text(lines):
    rows=[]
    for l in line_sort(lines):
        yc=(l['bbox'][1]+l['bbox'][3])/2
        if not rows or abs(yc-rows[-1]['y'])>3:
            rows.append({'y':yc,'cells':[]})
        rows[-1]['cells'].append(l)
    left=min(l['bbox'][0] for l in lines)
    output=[]
    for row in rows:
        s=''
        for l in sorted(row['cells'],key=lambda x:x['bbox'][0]):
            target=round((l['bbox'][0]-left)/2.7)
            s+=' '*max(2 if s else 0,target-len(s))+l['text']
        output.append(s.rstrip())
    return '\n'.join(output)

def reading_order(items,two_columns,width):
    if not two_columns:
        return sorted(items,key=lambda b:(round(b['bbox'][1]/3)*3,b['bbox'][0]))
    mid=width/2
    full=[b for b in items if b['bbox'][0]<mid-30 and b['bbox'][2]>mid+30]
    full=sorted(full,key=lambda b:(b['bbox'][1],b['bbox'][0]))
    rest=[b for b in items if b not in full]
    result=[]
    for f in full:
        before=[b for b in rest if (b['bbox'][1]+b['bbox'][3])/2<f['bbox'][1]]
        result+=sorted(before,key=lambda b:(b['bbox'][0]>=mid,b['bbox'][1],b['bbox'][0]))
        rest=[b for b in rest if b not in before]
        result.append(f)
    result+=sorted(rest,key=lambda b:(b['bbox'][0]>=mid,b['bbox'][1],b['bbox'][0]))
    return result

def heading(b):
    s=re.sub(r'\s+',' ',b['text']).strip()
    bold=sum(len(l['text'])*l['bold'] for l in b['_lines'])/max(1,sum(len(l['text']) for l in b['_lines']))
    if len(s)>180 or bold<0.65:return None
    if re.search(r'foreach|E-step|M-step|end while|end for|Generalization under|Defining distribution shifts|How MLLMs leverage|Bound error in',s):return None
    if re.match(r'^(?:\d+(?:\.\d+)*\.?|[A-H](?:\.\d+)*\.?)\s+[A-Za-z]',s):return s
    if s in ['Abstract','References','Acknowledgments','Acknowledgements','Acknowledgement','Impact Statement','NeurIPS Paper Checklist','Checklist','Appendix']:
        return s
    return None

def build(meta):
    pid=meta['paper_id']; pdf=ROOT/meta['pdf_path']; doc=fitz.open(pdf)
    assert hashlib.sha256(pdf.read_bytes()).hexdigest()==meta['pdf_sha256']
    blocks=[];page_reports=[];current='Front matter';raw_pages=[]
    regs=REGIONS[pid]
    for pn,p in enumerate(doc,1):
        all_lines=[];excluded=[]
        for bi,b in enumerate(p.get_text('dict',flags=fitz.TEXTFLAGS_DICT & ~fitz.TEXT_PRESERVE_IMAGES)['blocks']):
            for li,l in enumerate(b.get('lines',[])):
                s=norm(''.join(sp['text'] for sp in l['spans'])).strip()
                if not s:continue
                spans=l['spans']; n=sum(len(sp['text']) for sp in spans)
                item={'index':len(all_lines)+len(excluded),'source_block':bi,'source_line':li,'text':s,'bbox':list(l['bbox']),
                      'bold':sum(len(sp['text'])*bool(sp['flags']&16) for sp in spans)/max(n,1),'dir':list(l['dir'])}
                is_footer=re.fullmatch(r'\d+',s) and l['bbox'][1]>p.rect.height-65
                is_running=(pid=='P01' and l['bbox'][1]<60 and s==meta['title'])
                is_watermark=s.startswith('arXiv:') and l['dir']!=(1.0,0.0)
                if is_footer or is_running or is_watermark:
                    item['reason']='page_number' if is_footer else 'running_header' if is_running else 'arxiv_watermark';excluded.append(item)
                else:all_lines.append(item)
        raw_pages.append(f'=== PDF PAGE {pn} ===\n'+p.get_text(sort=False))
        items=[];used=set()
        for reg in [r for r in FIGURES.get(pid,[]) if r['page']==pn]:
            rect=fitz.Rect(reg['bbox'])
            ls=[l for l in all_lines if rect.contains(fitz.Point((l['bbox'][0]+l['bbox'][2])/2,(l['bbox'][1]+l['bbox'][3])/2))]
            if not ls:continue
            used|={l['index'] for l in ls}
            items.append({'kind':'text','role':'figure_text','label':reg['label'],
                          'text':joined(line_sort(ls)),'bbox':list(rect),'_lines':ls,
                          'limitations':['Embedded figure labels only; their two-dimensional relationships and plotted values are not represented. Consult the source PDF.'],
                          **({'_section_override':reg['section']} if reg.get('section') else {})})
        for reg in [r for r in regs if r['page']==pn]:
            rect=fitz.Rect(reg['bbox'])
            ls=[l for l in all_lines if rect.contains(fitz.Point((l['bbox'][0]+l['bbox'][2])/2,(l['bbox'][1]+l['bbox'][3])/2))]
            assert ls,(pid,pn,reg)
            assert not (used & {l['index'] for l in ls}),(pid,pn,'overlap')
            used|={l['index'] for l in ls}
            label=reg['label'];name=f'{pid}_{label.replace(" ","_")}_p{pn:02}.png'
            imgpath=ROOT/'data/table_images'/name
            p.get_pixmap(matrix=fitz.Matrix(2,2),clip=rect,alpha=False).save(imgpath)
            item={'kind':'table','label':label,'text':table_text(ls),'bbox':list(rect),'_lines':ls,
                  'table_part':reg.get('part',1),'image_path':str(imgpath.relative_to(ROOT)),
                  'table_format':'spatially_aligned_text','source_lines':[{'text':l['text'],'bbox':[round(v,3) for v in l['bbox']]} for l in ls]}
            if 'section' in reg:item['_section_override']=reg['section']
            if 'limitations' in reg:item['limitations']=reg['limitations']
            items.append(item)
        # Keep paragraph boundaries of the PDF text layer; split at columns, captions and large vertical gaps.
        groups=collections.defaultdict(list)
        twocol=pid=='P02' or (pid=='P01' and pn<=15)
        for l in all_lines:
            if l['index'] not in used:
                col=0 if not twocol or l['bbox'][2]<p.rect.width/2+5 else 1 if l['bbox'][0]>p.rect.width/2-5 else 2
                groups[(l['source_block'],col)].append(l)
        for _,ls in groups.items():
            segments=[];cur=[]
            for l in sorted(ls,key=lambda z:z['source_line']):
                cap=bool(re.match(r'^(?:Table|Figure)\s+S?\d+[.:]',l['text']))
                line_heading=heading({'text':l['text'],'_lines':[l]})
                prev_heading=bool(cur and heading({'text':joined(cur),'_lines':cur}) and l['bold']<0.65)
                refstart=bool(re.match(r'^\[\d+\]\s',l['text']))
                para_indent=bool(cur and l['bbox'][0]>min(x['bbox'][0] for x in ls)+7 and cur[-1]['text'].endswith('.') and l['bbox'][1]>cur[-1]['bbox'][3])
                gap=bool(cur and l['bbox'][1]-cur[-1]['bbox'][3]>7)
                if cur and (cap or gap or line_heading or prev_heading or refstart or para_indent):segments.append(cur);cur=[]
                cur.append(l)
            if cur:segments.append(cur)
            for seg in segments:
                txt=joined(seg)
                item={'kind':'text','text':txt,'bbox':union(seg),'_lines':seg}
                m=re.match(r'^(Figure|Table)\s+(S?\d+)[.:]',txt)
                if m:
                    label=m[1]+' '+m[2]
                    # Only actual captions for tables, not sentences referencing another table.
                    real_table=any(r['label']==label and r['page']==pn for r in regs)
                    if m[1]=='Figure' or real_table:
                        item['kind']='caption';item['label']=label
                        matches=[r for r in regs+FIGURES.get(pid,[]) if r['label']==label and r['page']==pn and 'section' in r]
                        if matches:item['_section_override']=matches[0]['section']
                        if m[1]=='Figure':
                            item['limitations']=['Caption and embedded text only; plotted values, colors and geometry are not reconstructed. Consult the source PDF.']
                if item['kind']=='text':
                    hd=heading(item)
                    if hd:item['role']='heading';item['_heading']=hd
                    elif any(l['dir']!=[1.0,0.0] for l in seg):item['role']='rotated_text'
                items.append(item)
        ordered=reading_order(items,twocol,p.rect.width)
        for item in ordered:
            if '_heading' in item:current=item.pop('_heading')
            item['section']=item.pop('_section_override',current)
            assert collections.Counter(re.sub(r'\s','',item['text']))==collections.Counter(re.sub(r'\s','',joined(item['_lines']))),(pid,pn,'character preservation')
            item['page']=pn
            item['page_label']=str(9185+pn) if pid=='P02' else str(pn)
            item['bbox']=[round(v,3) for v in item['bbox']]
            item['bid']=f'b{len(blocks)+1:03d}'
            item['content_sha256']=hashlib.sha256(item['text'].encode()).hexdigest()
            # Source IDs are retained for independently checking coverage, not as evidence labels.
            item['source_line_ids']=[f'p{pn:03d}:l{l["index"]:04d}' for l in item['_lines']]
            item.pop('_lines')
            blocks.append(item)
        assigned=[lid for b in ordered for lid in b['source_line_ids']]
        expected=[f'p{pn:03d}:l{l["index"]:04d}' for l in all_lines]
        assert collections.Counter(assigned)==collections.Counter(expected),(pid,pn,'line coverage')
        page_reports.append({'page':pn,'pdf_text_lines':len(expected),'assigned_lines':len(assigned),'blocks':len(ordered),
                             'excluded':[{'text':x['text'],'reason':x['reason']} for x in excluded]})
    out={'paper_id':pid,'title':meta['title'],'blocks':blocks,'metadata':meta,
         'extraction':{'pipeline_version':'1.0','library':f'PyMuPDF {fitz.VersionBind}','page_count':len(doc),
         'page_numbering':'1-based PDF page index; page_label retains printed page label',
         'scope':'All pages of the frozen selected PDF, including references, appendices and checklist when present. External supplements are not merged.',
         'id_policy':'Sequential bid frozen in this release; unique within paper_id. Do not renumber after annotation.',
         'limitations':['Equations are extracted as PDF text, not validated LaTeX. Superscripts/subscripts may lose two-dimensional relationships.',
                       'Figure captions and embedded labels are included; curves, colors, images and numerical values encoded only in graphics require the PDF.',
                       'Line-break hyphens are retained to avoid changing technical names. Paragraphs crossing page/column boundaries may be separate blocks.',
                       'Table values are preserved as aligned text plus source_lines with bounding boxes; merged cells are not automatically interpreted.'],
         'normalization':'Unicode NFKC; trim line edges; retain source line breaks and hyphens. Exclude only running header, page number and vertical arXiv watermark.'}}
    (ROOT/'data/papers'/f'{pid}.json').write_text(json.dumps(out,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    md=[f'# {pid}: {meta["title"]}\n']
    for b in blocks:
        md.append(f'\n## {b["bid"]} · PDF {b["page"]} · {b["section"]} · {b["kind"]}\n')
        if b.get('label'):md.append(f'**{b["label"]}**\n')
        md.append(('```text\n'+b['text']+'\n```') if b['kind']=='table' else b['text'])
    (ROOT/'data/text'/f'{pid}.md').write_text('\n'.join(md)+'\n',encoding='utf-8')
    (ROOT/'data/text'/f'{pid}_raw.txt').write_text('\n\n'.join(raw_pages),encoding='utf-8')
    report={'paper_id':pid,'pages':len(doc),'blocks':len(blocks),'by_kind':dict(collections.Counter(b['kind'] for b in blocks)),
            'table_labels':sorted({b['label'] for b in blocks if b['kind']=='table'}),
            'caption_labels':sorted({b['label'] for b in blocks if b['kind']=='caption'}),
            'sections':list(dict.fromkeys(b['section'] for b in blocks)),
            'line_coverage':1.0,'page_details':page_reports}
    print(pid,len(doc),len(blocks),report['by_kind'],flush=True)
    return report

if __name__=='__main__':
    reports=[build(meta) for meta in CONF]
    (ROOT/'reports/extraction_audit.json').write_text(json.dumps(reports,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
