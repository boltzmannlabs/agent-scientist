"""Display identity of the explicitly bound native profile."""
from plugins.boltzmann.host import get_home,profile_name_for_home
def profile_label():
    name=profile_name_for_home(get_home())
    return "main" if name in (None,"default") else name
