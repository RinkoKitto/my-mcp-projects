from pathlib import Path
import importlib.metadata as md
import shutil, zipfile, sys
out=Path('release-1.1.0')
app=out/'DesktopConnect'
out.mkdir(exist_ok=True)
shutil.copytree("dist/DesktopConnect",app,dirs_exist_ok=True)
for f in ('README.md','TESTS.md','REFERENCES.md'):
    shutil.copyfile(f,app/f)
lic=app/'Licenses'
lic.mkdir(exist_ok=True)
for dist in md.distributions():
    for f in dist.files or []:
        if f.name.upper().startswith(('LICENSE','COPYING','NOTICE')) and '.dist-info' in str(f):
            target=lic/dist.name/f.name
            target.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(dist.locate_file(f),target)
shutil.copyfile(Path(sys.base_prefix)/'LICENSE.txt', lic/'Python.txt')
files='actions.py card_test.py test_110.py server.py desktop.py app.pyw settings.py vision.py make_icon.py dc.ico test_dc.py test_release.py verify.py DesktopConnect.spec requirements.txt Setup-DC.cmd Start-DC.cmd REFERENCES.md README.md TESTS.md release.py'.split()
for name,sources,base in [('Windows',[p for p in app.rglob('*') if p.is_file()],out),('Source',map(Path,files),Path('.'))]:
    path=out/f'DesktopConnect-1.1.0-{name}.zip'
    with zipfile.ZipFile(path,'w',zipfile.ZIP_DEFLATED,compresslevel=4) as z:
        for f in sources:
            z.write(f,f.relative_to(base))
    with zipfile.ZipFile(path) as z:
        assert not z.testzip()
        print(name,len(z.namelist()),path.stat().st_size)

