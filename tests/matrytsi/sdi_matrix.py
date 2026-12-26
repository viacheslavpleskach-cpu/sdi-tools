"""Run from sdi-tools root with python sdi_matrix.py OUT.csv. Requires python-docx and openpyxl."""
import csv, sys, tempfile, hashlib, html
from pathlib import Path
from collections import Counter
from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.opc.constants import RELATIONSHIP_TYPE as RT
import openpyxl
sys.path.insert(0,str(Path.cwd()))
import perevirka_posylan as p

N="№ 123/1/26"
A,B="02.01.2026","01.01.2026"
meta={"A":("123/1/26","2026-01-02"),"B":("123/1/26","2026-01-01"),"C":("456/2/26","2026-01-02")}
ids={k:str(123456781+i) for i,k in enumerate(meta)}
def url(k): return "https://reyestr.court.gov.ua/Review/"+ids[k]
def cases():
    # [ ] delimit the anchor. Expected acts are specified before running the program.
    for org in ("ВРП","Вищої ради правосуддя","Другої Дисциплінарної палати Вищої ради правосуддя",
                "Першої Дисциплінарної палати ВРП","Третьої Дисциплінарної палати ВРП",
                "ВККС України","ВККСУ","Вищої кваліфікаційної комісії суддів України","ГУ ПФУ"):
        for obj in (f"Постановою Верховного Суду від {A} скасовано рішення {org} від {B} у справі {N} [тут].",
                    f"У справі {N} постановою від {A} скасовано рішення {org} від {B} [тут]."):
            yield "орган",obj,"A"
    for obj in ("заяву","скаргу","клопотання","дисциплінарну скаргу","лист","висновок дисциплінарного інспектора","заперечення судді"):
        yield "документ",f"Ухвалою від {A} розглянуто {obj} від {B} у справі {N} [тут].","A"
    for date in (A,"2 січня 2026 року"):
        for line in (f"Ухвала від {date} у справі [{N}].",f"Ухвала від {date} у справі {N} [тут].",
                     f"Ухвала у справі [{N}] від {date}.",f"[Ухвала від {date} у справі {N}].",
                     f"[Ухвала] від {date} у справі {N}."):
            yield "межі посилання",line,"A"
    for month in "січня лютого березня квітня травня червня липня серпня вересня жовтня листопада грудня".split():
        yield "місяці",f"У постановах від 7 {month} 2025 року у справі № 789/1/25 та від {A} у справі {N} [тут].","A"
    yield "два акти",f"У справі {N} ухвала від {B} [тут], постанова від {A} [тут].","BA"
    yield "два акти",f"Ухвала від {B} [тут] і постанова від {A} [тут] у справі {N}.","BA"
    yield "дві справи",f"Рішення у справі {N} від {A} [тут]. Рішення у справі № 456/2/26 від {A} [тут].","AC"
    yield "повтор",f"Рішення у справі {N} від {A} [тут]. Рішення у справі {N} від {A} [тут].","AA"
    yield "контроль",f"Постанова Верховного Суду від {A} у справі {N} за позовом до ВРП [тут].","A"

def variants():
    for i,(group,line,truth) in enumerate(cases(),1):
        targets=("A","B","C") if len(truth)==1 else (truth,truth[::-1]) if truth!="AA" else ("AA","AB")
        for target in targets:
            yield i,group,line,truth,target

def build(path,items):
    doc=Document()
    lines=[]
    for _,_,line,_,target in items:
        par=doc.add_paragraph()
        left,*parts=line.split("[")
        par.add_run(left)
        s=html.escape(left) if path.suffix==".html" else left
        for k,part in zip(target,parts,strict=True):
            label,tail=part.split("]")
            node=OxmlElement("w:hyperlink")
            node.set(qn("r:id"),par.part.relate_to(url(k),RT.HYPERLINK,is_external=True))
            node.append(par.add_run(label)._r)
            par._p.append(node)
            par.add_run(tail)
            s+=(f'<a href="{url(k)}">{label}</a>' if path.suffix==".html" else f'[{label}]({url(k)})')+tail
        lines.append("<p>"+s+"</p>" if path.suffix==".html" else s)
    if path.suffix==".docx": doc.save(path)
    else: path.write_text("\n".join(lines),encoding="utf8")
def excel(path):
    book=openpyxl.Workbook()
    ws=book.active
    ws.append(["№ справи","Дата","Посилання"])
    for k in meta:
        ws.append(["123/1/26",A,"тут"])
        ws.cell(ws.max_row,3).hyperlink=url(k)
        yield 53,"таблиця",f"123/1/26 | {A} | [тут]","A",k
    book.save(path)
    book.close()
def run():
    for fmt in ("docx","md","html","xlsx"):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/("synthetic."+fmt)
            items=list(excel(path)) if fmt=="xlsx" else list(variants())
            if fmt!="xlsx": build(path,items)
            rows,_=p.posylannia(str(path))
            expected=[ids[k] for *_,target in items for k in target]
            if [r["doc_id"] for r in rows]!=expected:
                raise RuntimeError(f"{fmt}: extraction mismatch, expected {len(expected)}, got {len(rows)}")
            it=iter(rows)
            for i,group,line,truth,target in items:
                for j,(correct,k) in enumerate(zip(truth,target,strict=True),1):
                    num,date=meta[k]
                    out=p.zvirka(next(it),dict(cause_num=num,adjudication_date=date,court_code="2601"),"РІШЕННЯ",{})
                    status,note=out["stan"],out["prymitka"]
                    match=status=="збіг"
                    if status not in ("збіг","увага","РОЗБІЖНІСТЬ"): verdict="невизначено"
                    elif k!=correct and match: verdict="хибний збіг з приміткою" if note else "хибний чистий збіг"
                    elif k==correct and not match: verdict="зайвий сигнал"
                    elif k==correct and note: verdict="перегляд примітки"
                    else: verdict="OK"
                    yield [fmt,i,group,line,target,j,correct,k,status,note,verdict]
if __name__=="__main__":
    result=list(run())
    with Path(sys.argv[1]).open("x",encoding="utf-8-sig",newline="") as f:
        w=csv.writer(f,delimiter=";")
        w.writerow("format id grupa tekst adresy pozytsiia ochikuvana faktychna stan prymitka vysnovok".split())
        w.writerows(result)
    print(hashlib.sha256(Path(p.__file__).read_bytes()).hexdigest(),len(result),Counter(r[-1] for r in result))
    sys.exit(int(any(r[-1]!="OK" for r in result)))
