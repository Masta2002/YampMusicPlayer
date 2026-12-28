from os.path import join

from Components.ActionMap import HelpableActionMap
from Components.Label import Label
from Components.Sources.StaticText import StaticText
from Screens.HelpMenu import HelpableScreen
from Screens.Screen import Screen

from . import PLUGINPATH, _, __version__


class YampAbout(Screen, HelpableScreen):
	"""Version, license, authors and sources. For skinners: title, names and values are labels, key_red is a source."""

	skin = f"""
	<screen name="YampAbout" position="center,center" size="800,506" resolution="1280,720" flags="wfNoBorder" backgroundColor="#00191618">
		<eLabel position="20,76" size="760,368" backgroundColor="#00282222" cornerRadius="8" zPosition="0" />
		<ePixmap pixmap="{join(PLUGINPATH, "yamp.png")}" position="24,19" size="100,40" alphatest="blend" scale="1" zPosition="2" />
		<widget name="title" position="140,16" size="636,46" font="Regular;30" foregroundColor="#00e6e6e6" backgroundColor="#00191618" valign="center" noWrap="1" transparent="1" zPosition="2" />
		<widget name="names" position="40,90" size="190,340" font="Regular;21" foregroundColor="#00a09a96" backgroundColor="#00282222" noWrap="1" transparent="1" zPosition="2" />
		<widget name="values" position="234,90" size="530,340" font="Regular;21" foregroundColor="#00e6e6e6" backgroundColor="#00282222" noWrap="1" transparent="1" zPosition="2" />
		<eLabel position="24,462" size="5,26" backgroundColor="#00d02020" zPosition="1" />
		<widget source="key_red" render="Label" position="35,462" size="246,26" font="Regular;18" foregroundColor="#00e6e6e6" backgroundColor="#00191618" valign="center" noWrap="1" transparent="1" zPosition="2" />
	</screen>"""

	def __init__(self, session):
		Screen.__init__(self, session)
		HelpableScreen.__init__(self)
		title = _("About YAMP Music Player")
		self.setTitle(title)
		lines = (
			(_("Version"), __version__),
			(_("License"), "GPLv3"),
			(_("Authors"), "JohnHenry (2013)"),
			("", "AlfredENeumann (2016-2024)"),
			("", "jbleyel, Mr.Servo, Masta2002"),
			(_("Skins"), "ekremtt, AlfredENeumann"),
			(_("Translators"), "AlfredENeumann (de), Dario Croci (it)"),
			(_("Thanks to"), "Merlin Music Player, OpenPLi Media Player"),
			(_("Cover"), "deezer.com, apple.com"),
			(_("Lyrics"), "lrclib.net"),
			(_("Artist art"), "fanart.tv, musicbrainz.org"),
			(_("Source code"), "github.com/oe-alliance-plugins/YampMusicPlayer")
		)
		self["title"] = Label(title)
		self["names"] = Label("\n".join(x[0] for x in lines))
		self["values"] = Label("\n".join(x[1] for x in lines))
		self["key_red"] = StaticText(_("Close"))
		self["actions"] = HelpableActionMap(self, ["OkCancelActions", "ColorActions"], {
			"ok": (self.close, _("Close")),
			"cancel": (self.close, _("Close")),
			"red": (self.close, _("Close"))
		}, prio=-1, description=title)
