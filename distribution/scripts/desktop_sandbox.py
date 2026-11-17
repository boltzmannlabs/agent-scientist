"""Probe the prepared Electron sandbox without changing host security settings."""
import subprocess,sys


def launch_flags(executable,application,environment):
    if sys.platform!='linux':return []
    for flags in (['--disable-setuid-sandbox'],[]):
        result=subprocess.run([str(executable),*flags,str(application),'--hermes-sandbox-probe'],
            env=environment,cwd=application,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=20)
        if result.returncode==0:return flags
    raise SystemExit('Agent Scientist desktop cannot start a Chromium sandbox on this host. '
        'Neither the user-namespace sandbox nor the setuid helper is ready. '
        'Ask your administrator to provision the Electron sandbox using the approved installer. '
        'See docs/DESKTOP.md. CLI and browser operation remain available; no host security settings were changed.')
