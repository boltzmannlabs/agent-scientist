"""Display identity of the explicitly bound native profile."""
from plugins.boltzmann.host import get_home,profile_name_for_home
def profile_label():
    return profile_name_for_home(get_home()) or "main"
