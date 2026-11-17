"""Edges must call real supported native interfaces, including deferred authoring paths."""
import ast,importlib,pkgutil
from pathlib import Path


def test_owned_adapters_resolve_native_import_contracts(science_home):
    import science_layer
    failures=[]
    for row in pkgutil.iter_modules(science_layer.__path__):
        if row.name.startswith('__'):continue
        path=Path(science_layer.__file__).parent/(row.name+'.py')
        for node in ast.walk(ast.parse(path.read_text())):
            if not isinstance(node,ast.ImportFrom) or node.level or not node.module:continue
            if node.module.split('.')[0] not in {'hermes_cli','hermes_constants','hermes_platform','agent','tools','science_layer','plugins','pm'}:continue
            try:
                module=importlib.import_module(node.module)
                for name in node.names:
                    if name.name!='*' and not hasattr(module,name.name):
                        try:importlib.import_module(node.module+'.'+name.name)
                        except ImportError:failures.append(f'{row.name}:{node.lineno}: {node.module}.{name.name}')
            except ImportError as error:failures.append(f'{row.name}:{node.lineno}: {error}')
    assert not failures,'Unsupported native bindings: '+repr(failures)


def test_scientific_modules_resolve_deferred_native_bindings(science_home):
    import plugins.boltzmann
    root=Path(plugins.boltzmann.__file__).parent
    paths=[*root.glob('*.py'),*(root/'specialists').rglob('*.py')]
    failures=[]
    for path in paths:
        for node in ast.walk(ast.parse(path.read_text())):
            if not isinstance(node,ast.ImportFrom) or node.level or not node.module:continue
            if node.module.split('.')[0] not in {'hermes_cli','hermes_constants','hermes_platform','agent','tools','cron','gateway','science_layer'}:continue
            try:
                module=importlib.import_module(node.module)
                for name in node.names:
                    if name.name!='*' and not hasattr(module,name.name):
                        try:importlib.import_module(node.module+'.'+name.name)
                        except ImportError:failures.append(f'{path.name}:{node.lineno}: {node.module}.{name.name}')
            except ImportError as error:failures.append(f'{path.name}:{node.lineno}: {error}')
    assert not failures,'Deferred scientific bindings need migration: '+repr(failures)
