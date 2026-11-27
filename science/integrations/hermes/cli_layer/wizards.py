"""SCI setup uses the host clarify panel; raw stdin never competes with its UI."""
from pathlib import Path

from .skill_add import Cancelled

class Wizard:
    def __init__(self,cli):self.cli=cli
    def show(self,text):
        from rich.markup import escape
        safe="".join(c for c in str(text) if c in "\n\t" or (ord(c)>=32 and not 127<=ord(c)<160))
        self.cli._console_print(escape(safe))
    def ask(self,question,choices=(),*,allow_blank=False,allow_other=True):
        result=self.cli._clarify_callback([{'qid':'sci_setup','question':question,'choices':list(choices),
            'multi_select':False,'allow_other':allow_other,'numbered_choices':True}])
        if result.get('outcome')=='timed_out':
            self.show('Waiting for input timed out. No pending choice was approved.')
            raise Cancelled()
        answers=result.get('answers',{})
        value=answers.get('sci_setup')
        if result.get('outcome')=='submitted' and allow_blank and not choices and 'sci_setup' in answers and value is None:return ''
        if result.get('outcome')!='submitted' or not isinstance(value,str):raise Cancelled()
        value=value.strip()
        if not value and not allow_blank:raise Cancelled()
        return value
    def secret(self,name,prompt):
        import queue,time
        cli=self.cli
        if not getattr(cli,'_app',None):
            from hermes_cli.secret_prompt import masked_secret_prompt
            value=masked_secret_prompt(prompt+': ')
            if not value:raise Cancelled()
            return value
        cli._capture_modal_input_snapshot()
        answers=queue.Queue()
        cli._secret_state={'var_name':name,'prompt':prompt,'metadata':{},'response_queue':answers}
        cli._secret_deadline=time.monotonic()+120
        cli._app.invalidate()
        try:
            value=answers.get(timeout=120)
            if not isinstance(value,str) or not value.strip():raise Cancelled()
            return value.strip()
        except queue.Empty:raise Cancelled()
        finally:
            cli._secret_state=None;cli._secret_deadline=0
            cli._restore_modal_input_snapshot();cli._app.invalidate()

    def choose(self,question,choices):
        normalized={choice.strip():choice for choice in choices}
        if len(normalized)!=len(choices):raise ValueError('Menu choices must be distinct after trimming whitespace.')
        while True:
            value=self.ask(question,choices,allow_other=False)
            if value=='Cancel':raise Cancelled()
            if value in normalized:return normalized[value]
            self.show('Select a listed choice, or cancel.')
    def many(self,title,options,selected=()):
        from .selection import select_science_items
        from tools.skills_hub_models import _parse_frontmatter
        descriptions={}
        for name,value in options.items():
            if isinstance(value,Path):
                metadata=_parse_frontmatter((value/'SKILL.md').read_text(encoding='utf-8-sig'))
                description=metadata.get('description','Scientific skill')
            elif isinstance(value,dict):description=value.get('description','Configured integration')
            else:description=value
            descriptions[name]=' '.join(str(description).split())
        return sorted(select_science_items(self,title,descriptions,selected=set(selected)&set(options)))
