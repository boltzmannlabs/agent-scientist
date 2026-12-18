"""Scene packs for the research explainer.

Each module in this folder adds shot kinds to the storyboard. It declares

    KINDS = ('line', 'dot', ...)                  the shot kinds it owns

and implements two functions:

    layers(shot, beat, kit, env)                   build the stage layers for one shot of its kind
    check(shot, tag, add, storyboard, claims)      plan-gate rules; `add(problem)` rejects the shot
                                                  (it may take a sixth argument, `folder`, the
                                                  storyboard's own folder, for relative paths)

`kit` is the timing module (its helpers `_cue`, `_time_on`, `_target`, `_cue_or_stagger`, `LEAD`,
`BAR_WITHIN`, `words_of`); `env` holds `storyboard`, `structures`, `layers`, `cues`, `explicit`,
`targeted`, `claims` and `folder`. A layer is `env['layers'][key] = {'type': ...}` and the shot is
told to show it with `shot['layers'].append({'key': key, 'type': ..., 'slot': 'full'})`. The page
side of each kind is a renderer in stage/scenes/ that registers `window.SciStage.scenes[type]`.

On the page, a pack that loads a picture or a model hands each promise to the stage with
`SciStage.util.loading(promise)`: no frame is drawn before it has arrived. The stage watches its
WebGL contexts, and when graphics memory runs short it builds every layer again, so a renderer must
be able to `build` the same key a second time into a fresh node. One WebGL context costs memory the
structures need: a renderer that is used by several layers shares one context and copies its
picture into each layer's canvas.
"""


def scene_modules():
    """Every installed scene pack: {shot kind: module}. A pack with a broken import is skipped."""
    import importlib
    import pkgutil
    found = {}
    for info in pkgutil.iter_modules(__path__):
        module = importlib.import_module(f'{__name__}.{info.name}')
        for kind in getattr(module, 'KINDS', ()):
            found[kind] = module
    return found
