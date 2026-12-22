"""Разова звірка історії версій протоколів автоматизованого розподілу за сирими денними файлами (аудит ЄДРСР, № 47).

Автор: В'ячеслав Плескач. Версія 1.1 (22.12.2026; № 79): ключ протоколу — суд + doc_dbid + doc_id. Версія 1.0 (21.12.2026; інструмент аудитора з архіву EDRSR_R3_fixes.zip, без змін логіки).
РАЗОВИЙ ІНСТРУМЕНТ, не частина щоденної збірки: щоденну міжрічну звірку робить protokoly_indeks.py 1.6 (vmist_sha у
kliuchi_РРРР). Цей скрипт потрібен, лише коли треба звірити роки, зібрані до 1.6 (2021–2025, «міжрічні конфлікти не
перевірено»), — за повним набором den_РРРРММДД.parquet (вихід protokoly_indeks.py dni) на дату публікації.
Запускати лише локально, у приватному середовищі (NAS чи ПК): результати містять учасників справ; скрипт нічого
не публікує. Тека результату має не існувати.

  python3 -I protokoly_zriz.py ТЕКА_ДНІВ РРРРММДД НОВА_ТЕКА
  → h.parquet (історія відмінних рядків до дати включно), changed.parquet (ключі зі зміною вмісту),
    final_rows.parquet (однозначна остання версія; того самого дня — сайт ДСА), ambiguous.parquet (спірні пізні рядки
    однакового пріоритету). Порожній ambiguous не доводить повноти архіву; зміна схеми колонок може дати зайві
    «зміни» в changed (рядки порівнюються з усіма колонками, на відміну від vmist_sha).
"""
import argparse
from datetime import datetime
from pathlib import Path
import tempfile
import duckdb


def zriz(folder, end, out):
    if datetime.strptime(end, '%Y%m%d').strftime('%Y%m%d') != end:
        raise ValueError('Потрібна дата РРРРММДД')
    files = sorted(str(x.resolve()) for x in Path(folder).rglob('den_????????.parquet'))
    if not files:
        raise ValueError('Немає денних файлів')
    out = Path(out)
    if out.exists():
        raise FileExistsError(out)
    with duckdb.connect() as db:
        daily = db.read_parquet(files,union_by_name=True)
        if 'court_code' not in daily.columns:                    # 1.1 (№ 79): ключ протоколу — із судом
            daily = daily.project('NULL::VARCHAR AS court_code, *')
        daily.create_view('daily')
        bad = db.execute("""SELECT count(*) FROM daily WHERE
            coalesce(trim(doc_dbid::VARCHAR),'')='' OR coalesce(trim(doc_id::VARCHAR),'')=''
            OR coalesce(length(day_file::VARCHAR),0)<>8 OR try_strptime(day_file::VARCHAR,'%Y%m%d') IS NULL""").fetchone()[0]
        if bad:
            raise ValueError(f'Непридатних ключів або дат {bad}')
        db.execute("""CREATE TEMP TABLE h AS SELECT DISTINCT * FROM daily WHERE day_file::VARCHAR <= ?""",[end])
        db.execute("""CREATE TEMP VIEW top_rows AS
            SELECT * FROM h QUALIFY dense_rank() OVER (PARTITION BY court_code,doc_dbid,doc_id ORDER BY
            day_file::VARCHAR DESC, CASE WHEN dzherelo='dsa' THEN 0 ELSE 1 END)=1""")
        db.execute("""CREATE TEMP VIEW final_rows AS SELECT * FROM top_rows
                    QUALIFY count(*) OVER (PARTITION BY court_code,doc_dbid,doc_id)=1""")
        db.execute("""CREATE TEMP VIEW ambiguous AS SELECT * FROM top_rows
                    QUALIFY count(*) OVER (PARTITION BY court_code,doc_dbid,doc_id)>1""")
        db.execute("""CREATE TEMP VIEW changed AS SELECT court_code,doc_dbid,doc_id,count(*) AS variants
                    FROM (SELECT DISTINCT * EXCLUDE(day_file,dzherelo) FROM h)
                    GROUP BY court_code,doc_dbid,doc_id HAVING count(*)>1""")
        out.parent.mkdir(parents=True,exist_ok=True)
        with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
            dst=Path(tmp)/'data'
            dst.mkdir(mode=0o700)
            stats={}
            for name in ('h','final_rows','ambiguous','changed'):
                db.table(name).write_parquet(str(dst/(name+'.parquet')))
                stats[name]=db.table(name).count('*').fetchall()[0][0]
            if out.exists():
                raise FileExistsError(out)
            dst.rename(out)
        return stats


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder')
    parser.add_argument('end')
    parser.add_argument('out')
    a=parser.parse_args()
    print(zriz(a.folder,a.end,a.out))
