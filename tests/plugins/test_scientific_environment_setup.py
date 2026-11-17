"""Scientific workspaces must not inherit a caller's writable Docker mounts."""
from plugins.boltzmann.services import environment


def test_new_workspace_drops_automatic_host_mount_and_credential_forwarding(science_home):
    seed={'terminal':{'backend':'docker','docker_image':'fixture/image:one','docker_mount_cwd_to_workspace':True,
        'docker_volumes':['/unapproved:/private'],'docker_extra_args':['--privileged'],'docker_forward_env':['PRIVATE_KEY'],
        'env_passthrough':['PRIVATE_KEY'],'docker_env':{'PRIVATE_KEY':'fixture'},'credential_files':['/unapproved/key'],
        'docker_shared_container_key':'shared','container_persistent':True,'docker_cpus':2}}
    home=science_home/'profiles/a';terminal=environment(seed,home)
    assert terminal['docker_mount_cwd_to_workspace'] is False,'The native backend must never auto-mount the caller directory for a new science profile.'
    assert terminal['docker_volumes']==[f'{home}/workspace:/workspace:rw']
    assert not any(terminal[key] for key in ('docker_extra_args','docker_forward_env','env_passthrough','docker_env','credential_files','docker_shared_container_key','container_persistent'))
    assert terminal['docker_image']==seed['terminal']['docker_image'] and terminal['docker_cpus']==2
    assert seed['terminal']['docker_mount_cwd_to_workspace'] is True
