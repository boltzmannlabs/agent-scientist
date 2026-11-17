"""Explicit Docker-download consent and cancellation within native profile creation."""
from threading import Event
from plugins.boltzmann.profile_environment import download,PreparationCancelled
from .skill_add import Cancelled


def recover(ui,error):
    ui.show(str(error)+' Your profile selections are retained.')
    action=ui.choose('The configured environment is not installed. How should creation continue?',
        ['Retry local image check','Approve configured image download','Cancel'])
    if action=='Retry local image check':return
    cancel=Event();previous=getattr(ui.cli,'_sci_setup_cancel',None)
    ui.cli._sci_setup_cancel=cancel
    try:
        download(error.image,cancel=cancel,progress=ui.show)
    except PreparationCancelled:raise Cancelled() from None
    except (ValueError,OSError,RuntimeError) as failure:
        ui.show(str(failure)+' Your draft remains available in this wizard.')
        ui.choose('Environment setup failed. Continue reviewing this draft or cancel?', ['Continue review','Cancel'])
    finally:
        ui.cli._sci_setup_cancel=previous
        ui.show('Image download attempt ended. Downloaded/cached layers may remain. No scientific tool ran and no profile was published by the download.')


def bind_cancellation(cli,kb):
    from prompt_toolkit.filters import Condition
    active=Condition(lambda:getattr(cli,'_sci_setup_cancel',None) is not None)
    @kb.add('c-c',filter=active,eager=True)
    @kb.add('c-q',filter=active,eager=True)
    def cancel(event):
        cli._sci_setup_cancel.set()
        event.app.invalidate()
