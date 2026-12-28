#######################################################################
#
#    YAMP - Yet Another Music Player - Skins
#    Version 3.3.2 2024-02-28
#    Coded by AlfredENeumann (c)2016-2023
#    Last change: 2025-09-27 by Mr.Servo @OpenATV
#    Support: www.vuplus-support.org, board.newnigma2.to
#
#    This program is free software; you can redistribute it and/or
#    modify it under the terms of the GNU General Public License
#    as published by the Free Software Foundation; either version 2
#    of the License, or (at your option) any later version.
#
#    This program is distributed in the hope that it will be useful,
#    but WITHOUT ANY WARRANTY; without even the implied warranty of
#    MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
#    GNU General Public License for more details.
#
#######################################################################

from os.path import exists, join
from re import search

from skin import parseFont

from Components.config import config

from .YampGlobals import yampDir

# Skins YAMP had before. Their pictures are in the skin "fhd" now, own skins may still use the old paths.
OLDPATHS = (
	("/skins/defaultTV/", "/skins/fhd/"),
	("/skins/default/", "/skins/fhd/"),
	("/skins/fhd/smallshadowline.png", "/skins/fhd/smallshadowline_1920.png"),
	("/skins/fhd/prov/prov_google.png", "/skins/fhd/prov/prov_deezer.png"),
	("/skins/fhd/prov/prov_chartlyrics.png", "/skins/fhd/prov/prov_lrclib.png"),
	("/skins/fhd/prov/prov_genius.png", "/skins/fhd/prov/prov_no.png"),
	("/skins/fhd/prov/prov_azlyrics.png", "/skins/fhd/prov/prov_no.png"),
)


def isHdSkin(skin):  # screen of an own skin in the 1280x720 grid, all others use 1920x1080
	return bool(search(r"""<screen\b[^>]*\bresolution=["']\s*1280\b""", skin))


def getSkinFile(name):
	# Files that the selected skin does not have come from the standard skin.
	path = join(yampDir, "skins", config.plugins.yampmusicplayer.yampSkin.value, name)
	return path if exists(path) else join(yampDir, "skins", "fhd", name)


def readSkin(name):
	with open(getSkinFile(name), encoding="utf-8", errors="replace") as f:
		skin = f.read()
	for oldPath, newPath in OLDPATHS:
		skin = skin.replace(oldPath, newPath)
	screen = search(r"<screen\b[^>]*>", skin)
	if screen and not name.startswith(("YampLCD", "YampLcd")) and "resolution=" not in screen.group():
		# Own skins without the attribute. With it Enigma2 scales the screen for HD, FHD and WQHD.
		resolution = "1280,720" if config.plugins.yampmusicplayer.yampSkin.value == "custom" and "1920" not in screen.group() else "1920,1080"
		skin = skin.replace("<screen", f'<screen resolution="{resolution}"', 1)
	if name == "YampConfig.xml":  # without a height the lines of the list are not scaled
		configList = search(r'<widget name="config"[^>]*>', skin)
		if configList and "itemHeight" not in configList.group():
			skin = skin.replace('<widget name="config"', f'<widget name="config" itemHeight="{28 if isHdSkin(skin) else 42}"', 1)
	return skin


class YampListSkin:
	"""Own attributes of the lists, scaled like Enigma2 does it with all others"""

	def __init__(self, scale, defaults, hdDefaults):
		self.scale = scale
		self.values = dict(defaults if scale[0][1] > 1280 else hdDefaults)

	def takeAttributes(self, skinAttributes, aliases=()):
		aliases = dict(aliases)
		others = []
		for attribute, value in skinAttributes or []:
			name = aliases.get(attribute, attribute)
			if name in self.values:
				self.values[name] = value
			else:
				others.append((attribute, value))
		return others

	def getX(self, name):
		return self.scaleValue(self.values[name], 0)

	def getY(self, name):
		return self.scaleValue(self.values[name], 1)

	def getPair(self, name):
		x, y = self.values[name].split(",")
		return self.scaleValue(x, 0), self.scaleValue(y, 1)

	def getFont(self, name):
		return parseFont(self.values[name], self.scale)

	def scaleValue(self, value, axis):
		return int(int(value) * self.scale[axis][0] / self.scale[axis][1])


class YampClock:  # clock and date of the skin, shown depending on the settings
	def findClockElement(self):
		for element in self.renderer:
			if "Converter.ClockToText." in str(vars(element)):
				texts = [value for attribute, value in element.skinAttributes or [] if attribute == "text"]
				if "clockHide" in texts:
					self.elementClock = element
				elif "dateHide" in texts:
					self.elementDate = element

	def showHideClock(self, mode="Standard"):  # "SS": screensaver, "Video", "Standard": without clock
		settings = config.plugins.yampmusicplayer
		value = {"SS": settings.showClockSS.value, "Video": settings.showClockVideo.value}.get(mode, "no")
		for element, name in ((self.elementClock, "clock"), (self.elementDate, "date")):
			if element is not None and element.instance is not None:
				isVisible = name in value
				element.instance.show() if isVisible else element.instance.hide()
				background = self[f"{name}Background"]
				background.show() if isVisible and value.endswith("bg") else background.hide()
