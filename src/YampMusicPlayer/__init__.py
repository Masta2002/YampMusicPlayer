from gettext import bindtextdomain, dgettext, gettext, translation
from os.path import join

from Components.Language import language
from Tools.Directories import resolveFilename, SCOPE_PLUGINS

PluginLanguageDomain = "YampMusicPlayer"
PLUGINPATH = resolveFilename(SCOPE_PLUGINS, f"Extensions/{PluginLanguageDomain}/")

__version__ = "3.3.5"


def localeInit():
	bindtextdomain(PluginLanguageDomain, join(PLUGINPATH, "locale"))


def pluginCatalog():
	# The plugin's own catalogue for the current language ({} without one); gettext caches the file.
	return getattr(translation(PluginLanguageDomain, join(PLUGINPATH, "locale"), fallback=True), "_catalog", {})


def _(txt):
	t = dgettext(PluginLanguageDomain, txt)
	if t == txt and txt not in pluginCatalog():
		# Only strings the plugin does not translate fall back to enigma2's catalogue.
		t = gettext(txt)
	return t


localeInit()
language.addCallback(localeInit)
