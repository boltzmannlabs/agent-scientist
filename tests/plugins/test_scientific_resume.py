"""Human resume projection retains complete text while hiding stored tool activity."""
from hermes_cli.cli_agent_setup_mixin import _collect_resume_entries


def test_complete_human_resume_keeps_all_text_without_replaying_tools():
    history=[]
    for i in range(30):
        history.extend([{'role':'user','content':f'question {i} '+'q'*500},
            {'role':'assistant','content':f'answer {i}\n'+'a'*600,'tool_calls':[{'id':'x','type':'function','function':{'name':'terminal','arguments':'{}'}}]},
            {'role':'tool','content':'private diagnostic output','tool_call_id':'x'}])
    history.append({'role':'assistant','content':None,'tool_calls':[{'id':'x','type':'function','function':{'name':'terminal','arguments':'{}'}}]})
    settings={'resume_max_user_chars':0,'resume_max_assistant_chars':0,'resume_max_assistant_lines':0,
        'resume_show_tool_calls':False,'resume_skip_tool_only':True,'resume_show_events':False}
    entries,last,full=_collect_resume_entries(history,settings,lambda x:x)
    assert len(entries)==60
    assert entries[0][1]==history[0]['content'] and entries[-1][1]==history[-3]['content']
    assert all(role in {'user','assistant'} for role,_ in entries)
    assert 'terminal' not in str(entries) and 'private diagnostic output' not in str(entries)
    compact,_,_=_collect_resume_entries(history,{},lambda x:x)
    assert len(compact[0][1])<len(entries[0][1])
