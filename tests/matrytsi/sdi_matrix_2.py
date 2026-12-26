"""Друга матриця (доповнення до sdi_matrix.py, ID від 1001). Автор: В'ячеслав Плескач. Складено 26.12.2026 до зміни правил.

Запуск з кореня копії sdi-tools:  python /шлях/sdi_matrix_2.py OUT.csv [--chastyna rozrobka|vidkladena|usi]
Лексику поділено наперед: «rozrobka» — для роботи над правилами, «vidkladena» — лише для останньої перевірки.
Очікування: chyste — «збіг» без примітки; ne_zbih — «увага» чи «РОЗБІЖНІСТЬ»; bez_daty — «увага» або «збіг» з приміткою
(дати акта в тексті немає, стверджувати її не можна); ne_chyste — будь-що, крім «збігу» без примітки (для чесного «не видно»).
Код завершення 1 — є відхилення."""
import collections, csv, hashlib, html, re, sys, tempfile, zipfile
from pathlib import Path
sys.path.insert(0, str(Path.cwd()))
import perevirka_posylan as p

N = '№ 123/1/26'
A, B = '02.01.2026', '01.01.2026'
META = {'A': ('123/1/26', '2026-01-02', '2'), 'B': ('123/1/26', '2026-01-01', '2'), 'C': ('456/2/26', '2026-01-02', '2')}
IDS = {k: str(123456781 + i) for i, k in enumerate('ABC')}
URL = 'https://reyestr.court.gov.ua/Review/'
# судові акти: (орудний, називний, вид: 1 вирок, 2 постанова, 3 рішення, 5 ухвала)
SUD = dict(rozrobka=[
    ('Ухвалою', 'Ухвала', '5'), ('Рішенням суду', 'Рішення суду', '3'), ('Постановою Верховного Суду', 'Постанова Верховного Суду', '2'), ('Постановою КАС ВС', 'Постанова КАС ВС', '2'),
    ('Рішенням Київського окружного адміністративного суду', 'Рішення Київського окружного адміністративного суду', '3'),
    ('Постановою Шостого апеляційного адміністративного суду', 'Постанова Шостого апеляційного адміністративного суду', '2'),
    ('Рішенням КОАС', 'Рішення КОАС', '3'), ('Постановою ШААС', 'Постанова ШААС', '2'), ('Вироком', 'Вирок', '1')], vidkladena=[
    ('Ухвалою Печерського районного суду міста Києва', 'Ухвала Печерського районного суду міста Києва', '5'),
    ('Постановою Великої Палати Верховного Суду', 'Постанова Великої Палати Верховного Суду', '2'),
    ('Постановою Північного апеляційного господарського суду', 'Постанова Північного апеляційного господарського суду', '2'),
    ('Рішенням суду першої інстанції', 'Рішення суду першої інстанції', '3'),
    ('Постановою колегії суддів Касаційного цивільного суду у складі Верховного Суду', 'Постанова колегії суддів Касаційного цивільного суду у складі Верховного Суду', '2'),
    ('Ухвалою слідчого судді', 'Ухвала слідчого судді', '5'), ('Рішенням Господарського суду Одеської області', 'Рішення Господарського суду Одеської області', '3'),
    ("Постановою об'єднаної палати КГС ВС", "Постанова об'єднаної палати КГС ВС", '2'), ('Постановою Восьмого ААС', 'Постанова Восьмого ААС', '2'),
    ('Рішенням Вищого антикорупційного суду', 'Рішення Вищого антикорупційного суду', '3'),
    ('Додатковим рішенням Львівського окружного адміністративного суду', 'Додаткове рішення Львівського окружного адміністративного суду', '3'),
    ('Окремою ухвалою', 'Окрема ухвала', '5')])
INSHE = dict(rozrobka=[
    'висновок експерта', 'подання прокурора', 'довідку ТЦК', 'протокол засідання комісії', 'рішення НКРЗІ', 'рішення Київської міської ради', 'рішення АМКУ', 'постанову державного виконавця',
    'рішення третейського суду', 'рішення Конституційного Суду України', 'наказ ДПС', 'рапорт поліцейського', 'лист', 'заперечення'], vidkladena=[
    'акт перевірки', 'пояснення адвоката', 'відзив відповідача', 'апеляційну скаргу прокурора', 'договір оренди', 'доповідну записку помічника', 'меморандум сторін', 'рішення Ради адвокатів України',
    'рішення ЦВК', 'постанову Кабінету Міністрів України', 'рішення Кваліфікаційно-дисциплінарної комісії прокурорів', 'рішення ВЛК', 'постанову НБУ', 'рішення Європейського суду з прав людини',
    'рішення Дисциплінарної палати', 'припис Держпраці', 'висновок ДСА України', 'інформацію СБУ', 'витяг з реєстру', 'претензію банку', 'рішення правління', 'план заходів', 'повідомлення про підозру',
    'обвинувальний акт', 'рішення ВККС', 'рішення комісії з припинення', 'висновок судді-доповідача', 'пропозицію інспектора'])


def velyka(s):
    return s[0].upper() + s[1:]


def konstruktsii(o, n, x):
    """(назва, текст із [посиланням], очікування для A, для B); C — завжди ne_zbih."""
    yield 'акт-документ-номер', f'{o} від {A} розглянуто {x} від {B} у справі {N} [тут].', 'chyste', 'ne_zbih'
    yield 'номер-акт-документ', f'У справі {N} {o[0].lower() + o[1:]} від {A} розглянуто {x} від {B} [тут].', 'chyste', 'ne_zbih'
    yield 'документ-акт-номер', f'{velyka(x)} від {B} розглянуто {o[0].lower() + o[1:]} від {A} у справі {N} [тут].', 'chyste', 'ne_zbih'
    yield 'номер — посилання', f'{o} від {A} розглянуто {x} від {B} у справі [{N}].', 'chyste', 'ne_zbih'
    yield 'назва акта — посилання', f'[{o}] від {A} у справі {N} розглянуто {x} від {B}.', 'chyste', 'ne_zbih'
    yield 'акт із датою — посилання', f'[{o} від {A}] розглянуто {x} від {B} у справі {N}.', 'chyste', 'ne_zbih'
    yield 'лише дата документа', f'У справі {N} розглянуто {x} від {B} [тут].', 'bez_daty', 'ne_zbih'
    yield 'документ у справі', f'{velyka(x)} у справі {N} від {B} [тут].', 'bez_daty', 'ne_zbih'
    yield 'сусіднє речення', f'{n} у справі {N} від {A} [тут]. {velyka(x)} від {B} долучено до матеріалів.', 'chyste', 'ne_zbih'
    yield 'дати в дужках', f'{n} у справі {N} ({A}) [тут]; {x} ({B}).', 'chyste', 'ne_zbih'
    yield 'нерозривні пробіли', f'{o} від\xa02\xa0січня 2026\xa0року розглянуто {x} від\xa01\xa0січня 2026\xa0року у справі №\xa0123/1/26 [тут].', 'chyste', 'ne_zbih'


def vypadky(ch):
    """(ID, група, текст, адреса, позиція, очікування, реєстр)"""
    nom = 1000 if ch == 'rozrobka' else 5000
    for i, (o, n, vyd) in enumerate(SUD[ch]):
        for j, x in enumerate(INSHE[ch]):
            if (i + j) % 3:                                  # третина сполучень: кожна назва суду — з кожною третьою назвою документа
                continue
            for g, t, oa, ob in konstruktsii(o, n, x):
                nom += 1
                for k, och in (('A', oa), ('B', ob), ('C', 'ne_zbih')):
                    yield nom, g, t, (k,), (och,), vyd
    # два судові акти в одному реченні: правильний і переставлений порядок
    s = SUD[ch]
    for i in range(len(s) - 1):
        a, b = s[i], s[i + 1]
        nom += 1
        t = f'{a[1]} від {B} [тут] переглянуто; {b[0][0].lower() + b[0][1:]} від {A} [тут] у справі {N} спір вирішено.'
        yield nom, 'два акти', t, ('B', 'A'), ('ne_vazhlyvo', 'chyste'), '2'
        yield nom, 'два акти', t, ('A', 'B'), ('ne_zbih', 'ne_zbih'), '2'
        nom += 1
        t = f'У справі {N}: {a[1][0].lower() + a[1][1:]} від {B} [тут], {b[1][0].lower() + b[1][1:]} від {A} [тут].'
        yield nom, 'два акти', t, ('B', 'A'), ('chyste', 'chyste'), '2'
        yield nom, 'два акти', t, ('A', 'B'), ('ne_zbih', 'ne_zbih'), '2'
    # невідома скорочена назва біля самого посилання: видно лише, що дату A має інший акт
    for abr in (('ДОАС', 'СьААС', 'ХОАС') if ch == 'rozrobka' else ('ПАГС', 'ЧКСМ', 'СААС', 'ОСОБС')):
        nom += 1
        t = f'Рішенням суду від {A} відмовлено, постановою {abr} від {B} його скасовано у справі {N}, постанова {abr} від {B} [тут].'
        yield nom, 'невідома назва суду', t, ('A',), ('ne_zbih',), '2'
        yield nom, 'невідома назва суду', t, ('B',), ('ne_vazhlyvo',), '2'
    # вид акта: номер і дата збігаються, а в реєстрі — інший вид
    for o, n, vyd in s:
        for insh in '1235':
            nom += 1
            yield nom, 'вид акта', f'{n} від {A} у справі {N} [тут].', ('A',), ('chyste' if insh == vyd else 'ne_zbih',), insh
    # події без назви документа
    for pod in (('подано', 'надійшло до суду', 'отримано позивачем') if ch == 'rozrobka' else ('зареєстровано', 'набрало законної сили', 'надіслано сторонам', 'засідання призначено на')):
        nom += 1
        t = f'У справі {N} {pod} {B}, ухвала від {A} [тут].'
        yield nom, 'подія', t, ('A',), ('chyste',), '5'
        yield nom, 'подія', t, ('B',), ('ne_zbih',), '5'
        nom += 1
        t = f'У справі {N} {pod} {B} [тут].'
        yield nom, 'подія', t, ('B',), ('ne_zbih',), '5'


W, R = p.W[1:-1], p.R[1:-1]


def docx(path, ryadky, chast='document'):
    rel, tila = [], []
    for t, k in ryadky:
        shm, it = [], iter(k)
        for i, s in enumerate(re.split(r'\[([^\]]*)\]', t)):
            run = f'<w:r><w:t xml:space="preserve">{html.escape(s)}</w:t></w:r>'
            if i % 2:
                rel.append(IDS[next(it)])
                run = f'<w:hyperlink r:id="r{len(rel)}">{run}</w:hyperlink>'
            shm.append(run)
        tila.append('<w:p>' + ''.join(shm) + '</w:p>')
    with zipfile.ZipFile(path, 'w') as z:
        for c in {'document', chast}:
            z.writestr(f'word/{c}.xml', f'<w:document xmlns:w="{W}" xmlns:r="{R}"><w:body>{"".join(tila) if c == chast else ""}</w:body></w:document>')
        z.writestr(f'word/_rels/{chast}.xml.rels', '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                   + ''.join(f'<Relationship Id="r{i}" Target="{URL}{a}" TargetMode="External" Type="x"/>' for i, a in enumerate(rel, 1)) + '</Relationships>')


def tekst(path, ryadky):
    out = []
    for t, k in ryadky:
        it = iter(k)
        zam = (lambda m: f'<a href="{URL}{IDS[next(it)]}">{m[1]}</a>') if path.suffix == '.html' else (lambda m: f'[{m[1]}]({URL}{IDS[next(it)]})')
        s = re.sub(r'\[([^\]]*)\]', zam, t)
        out.append(f'<p>{s}</p>' if path.suffix == '.html' else s)
    path.write_text('\n'.join(out), encoding='utf8')


def otsinka(och, stan, prym):
    if stan not in ('збіг', 'увага', 'РОЗБІЖНІСТЬ'):
        return 'невизначено'
    if och == 'ne_vazhlyvo':
        return 'OK'
    if och == 'chyste':
        return 'OK' if (stan, prym) == ('збіг', '') else 'перегляд примітки' if stan == 'збіг' else 'зайвий сигнал'
    if stan == 'збіг' and not prym:
        return 'хибний чистий збіг'
    return 'хибний збіг з приміткою' if stan == 'збіг' and och == 'ne_zbih' else 'OK'


def zapusk(ch):
    vv = list(vypadky(ch))
    for fmt in ('docx', 'виноска', 'md', 'html'):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / ('a.docx' if fmt == 'виноска' else 'a.' + fmt)
            rr = [(v[2], v[3]) for v in vv]
            docx(f, rr, 'footnotes' if fmt == 'виноска' else 'document') if f.suffix == '.docx' else tekst(f, rr)
            pp = p.posylannia(str(f))[0]
        treba = [IDS[k] for v in vv for k in v[3]]
        if [x['doc_id'] for x in pp] != treba:
            raise RuntimeError(f'{fmt}: очікувалося {len(treba)} посилань, отримано {len(pp)}')
        it = iter(pp)
        for i, g, t, kk, oo, vyd in vv:
            for j, (k, och) in enumerate(zip(kk, oo, strict=True), 1):
                num, d, _ = META[k]
                r = dict(cause_num=num, adjudication_date=d, court_code='2601')
                if g == 'вид акта':                          # решта випадків — без виду акта в метаданих, як у першій матриці
                    r['judgment_code'] = vyd
                o = p.zvirka(next(it), r, 'РІШЕННЯ', {})
                yield [fmt, i, g, t, ''.join(kk), j, och, k, vyd if g == 'вид акта' else '', o['stan'], o['prymitka'], otsinka(och, o['stan'], o['prymitka'])]


if __name__ == '__main__':
    ch = sys.argv[sys.argv.index('--chastyna') + 1] if '--chastyna' in sys.argv else 'usi'
    res = [r for c in (('rozrobka', 'vidkladena') if ch == 'usi' else (ch,)) for r in zapusk(c)]
    with open(sys.argv[1], 'x', encoding='utf-8-sig', newline='') as f:
        w = csv.writer(f, delimiter=';')
        w.writerow('format id grupa tekst adresy pozytsiia ochikuvannia faktychna vyd_u_reiestri stan prymitka vysnovok'.split())
        w.writerows(res)
    print(ch, hashlib.sha256(Path(p.__file__).read_bytes()).hexdigest()[:12], len(res), dict(collections.Counter(r[-1] for r in res)))
    sys.exit(int(any(r[-1] != 'OK' for r in res)))
