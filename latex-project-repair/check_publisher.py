"""Run a three-file manuscript round trip. A supplied penguins.csv also verifies source means."""
import argparse
from collections import defaultdict
import csv
from decimal import Decimal,ROUND_HALF_UP
import hashlib
import io
import json
from pathlib import Path
import shutil
from zipfile import ZipFile
from bindings import inspect
from revise import revise
from build import run
from check_pdf import inspect as verify_pdf

def check(ok,what):
    if not ok:raise AssertionError(what)
    print('PASS',what)
def test(out,data=None):
    case=json.loads(Path(__file__).with_name('layout-example.json').read_bytes())
    out.mkdir(parents=True,exist_ok=False);root=out/'source';src=out/'facts'
    for path,values in ((root,case['project']),(src,case['materials'])):
        path.mkdir()
        for name,v in values.items():(path/name).write_text(v)
    if data:
        raw=data.read_bytes();check(hashlib.sha256(raw).hexdigest()==case['provenance']['sha256'],'public dataset version hash')
        masses=defaultdict(list)
        for row in csv.DictReader(io.StringIO(raw.decode())):
            if row['body_mass_g']!='NA':masses[row['species']].append(Decimal(row['body_mass_g']))
        for species,n,mean in list(csv.reader(io.StringIO(case['materials']['summary.csv'])))[1:]:
            samples=masses[species]
            check(len(samples)==int(n) and (sum(samples)/len(samples)).quantize(Decimal('.1'),rounding=ROUND_HALF_UP)==Decimal(mean),species+' source count and mean')
    c=src/'contract.json';c.write_text(json.dumps(case['contract']))
    pre,f=inspect(root,c)
    check(sum(r['status']=='mismatch' for r in pre)==3 and len(pre)==8,'three errors identified across eight bindings')
    output=out/'release';result=revise(root,c,output,'main.tex',fix=True)
    check(result['status']=='success' and (output/result['pdf']).is_file() and (output/result['build_record']).is_file(),'reported delivery paths open')
    with ZipFile(output/result['source_zip']) as z:z.extractall(out/'reopened')
    fixed=(out/'reopened/results.tex').read_text()
    original=case['project']['results.tex']
    check(fixed==original.replace('S/(n-1)','S/n').replace('5000.0','5076.0'),'only intended math row and numeric cell changed')
    check((out/'reopened/intro.tex').read_text()==case['project']['intro.tex'].replace('eq:sum','eq:mean'),'included-file reference resolves to intended label')
    check(run(out/'reopened',out/'clean','main.tex')['status']=='success','source ZIP recompiles independently')
    targets=[dict(text='Gentoo 5076.0 123',same_line=True),dict(text='Equation 2')]
    check(verify_pdf(out/'clean/project/main.pdf',targets)['passed'],'rendered row precision and equation number')
    body=root/'results.tex'
    body.write_text(original.replace('Chinstrap &','Gentoo &'))
    report,_=inspect(root,c)
    check(any('Nonunique row' in r.get('reason','') for r in report),'duplicate row withheld')
    body.write_text(original.replace(r"S/(n-1)",r"S/(n-1) \tag{M}"))
    report,_=inspect(root,c)
    check(any(r["kind"]=="formula" and r["status"]=="review" for r in report),"explicit math tag preserved for review")
    body.write_text(original);(root/'unused.tex').write_text(original)
    spec=case['contract']['checks'][-1].copy();spec['target_file']='unused.tex';c.write_text(json.dumps(dict(checks=[spec])))
    partial=revise(root,c,out/'inactive','main.tex',fix=True)
    check(partial['status']=='partial' and (out/'inactive/revised/intro.tex').read_text()==(root/'intro.tex').read_text(),'inactive target cannot authorize editing the live reference')
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('out',type=Path);p.add_argument('--penguins',type=Path)
    a=p.parse_args();test(a.out,a.penguins)
