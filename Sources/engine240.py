import sys,os,json,io,contextlib,re
from pathlib import Path
root=Path(__file__).resolve().parents[1]
def columns(page):
 import pymupdf
 # Group pairs of parallel text columns, using full-width blocks as vertical boundaries.
 w=page.rect.width
 boxes=[b for b in page.get_text('blocks',flags=pymupdf.TEXTFLAGS_BLOCKS & ~pymupdf.TEXT_PRESERVE_LIGATURES) if b[6]==0 and b[4].strip()]
 boxes.sort(key=lambda b:(round(b[1],1),b[0]))
 out=[];part=[]
 def flush():
  left=[b for b in part if b[0]<w*.49]
  right=[b for b in part if b[0]>=w*.49]
  double=all(sum(len(b[4]) for b in col)>110 for col in (left,right))
  out.extend(b[4] for b in (left+right if double else part))
  part.clear()
 for b in boxes:
  if b[0]<w*.46 and b[2]>w*.56:
   flush();out.append(b[4])
  else:part.append(b)
 flush()
 return '\n'.join(out)

def run(mode,data):
 if mode=='translate':
  os.chdir(root/'tools/translate240')
  sys.path[:0]=['st','legacy']
  import ctranslate2 as ct,sentencepiece as sp
  tok=sp.SentencePieceProcessor(model_file='sentencepiece.model')
  model=ct.Translator('model',intra_threads=2)
  items=[tok.encode(t,out_type=str) for t in data]
  return [tok.decode(r.hypotheses[0]).strip() for r in model.translate_batch(items,max_batch_size=12,beam_size=4,max_decoding_length=320)]
 sys.path.insert(0,str(root/'tools/parse240'))
 if mode=='layout_fast':
  import pymupdf
  with pymupdf.open(data) as doc:return [columns(p) for p in doc]
 if mode=='layout':
  import pymupdf4llm as md
  rows=md.to_markdown(data,page_chunks=True,show_progress=False,ignore_images=True,graphics_limit=500)
  return [r['text'] for r in rows]
 if mode=='doc':
  import olefile,struct
  with olefile.OleFileIO(data) as doc:
   w=doc.openstream('WordDocument').read()
   def u(blob,k):return struct.unpack_from('<I',blob,k)[0]
   table=doc.openstream('1Table' if w[11]&2 else '0Table').read()
   pos=u(w,418)
   while table[pos]==1:pos+=3+struct.unpack_from('<H',table,pos+1)[0]
   if table[pos]!=2:raise ValueError('无法读取 DOC 分段')
   m=(u(table,pos+1)-4)//12
   if not 0<m<100000:raise ValueError('DOC 分段超限')
   pos+=5;lines=[]
   for j in range(m):
    n=u(table,pos+4*j+4)-u(table,pos+4*j)
    loc=u(table,pos+4*(m+1)+8*j+2)
    if loc&0x40000000:
     off=(loc&0x3fffffff)//2
     lines.append(w[off:off+n].decode('cp1252','replace'))
    else:lines.append(w[loc:loc+2*n].decode('utf-16-le','replace'))
   return [['正文',re.sub(r'[\x00-\x1f]+',' ',''.join(lines))]]
 if mode=='xlsx':
  import openpyxl
  wb=openpyxl.load_workbook(data,read_only=True,data_only=True,keep_links=False)
  try:return [[s.title,'\n'.join('\t'.join(str(x) if x is not None else '' for x in row) for row in s.values)] for s in wb if s.sheet_state=='visible']
  finally:wb.close()
if __name__=='__main__':
 with contextlib.redirect_stdout(io.StringIO()):
  result=run(sys.argv[1],json.load(sys.stdin))
 print(json.dumps(result))
