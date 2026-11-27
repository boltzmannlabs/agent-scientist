"""The reviewed derivative preserves source data and carries verifiable wheel records."""
import base64
import csv
import importlib.util
import io
import json
import zipfile
import hashlib

from plugins.boltzmann.host import prototype_root


def test_portable_vendor_wheel_preserves_original_and_rebuilds_integrity(science_home):
    root=prototype_root()/'distribution'
    spec=importlib.util.spec_from_file_location('reviewed_vendor_wheel',root/'distribution/scripts/vendor_wheel.py')
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    vendor=root/'science/vendor/agriformulations';manifest=json.loads((vendor/'manifest.json').read_text())
    source=vendor/manifest['wheel'];before=hashlib.sha256(source.read_bytes()).hexdigest()
    wheel,digest=module.formulation_wheel(vendor,science_home/'cache')
    with zipfile.ZipFile(source) as old,zipfile.ZipFile(wheel) as built:
        assert old.read('agri_tool/service.py')==built.read('agri_tool/service.py')
        assert b'os.kill(' not in built.read('agri_tool/storage.py')
        record=next(n for n in built.namelist() if n.endswith('.dist-info/RECORD'))
        for name,checksum,size in csv.reader(io.StringIO(built.read(record).decode())):
            if not checksum:assert name==record;continue
            payload=built.read(name)
            assert len(payload)==int(size)
            assert checksum=='sha256='+base64.urlsafe_b64encode(hashlib.sha256(payload).digest()).rstrip(b'=').decode()
        metadata=built.read(record.rsplit('/',1)[0]+'/METADATA').decode()
        assert 'Version: '+manifest['distribution_version']+'\n' in metadata and 'Requires-Dist: psutil' in metadata
    assert hashlib.sha256(source.read_bytes()).hexdigest()==before==manifest['sha256']
    assert module.formulation_wheel(vendor,science_home/'cache')==(wheel,digest)
    assert hashlib.sha256(wheel.read_bytes()).hexdigest()==digest
