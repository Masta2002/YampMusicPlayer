#######################################################################
#
# YAMP - Yet Another Music Player - Box Display
# Version 3.3.1 2023-01-01
# Coded by  by AlfredENeumann (c)2016-2024
# Last change: 2025-09-27 by Mr.Servo @OpenATV
# Support: www.vuplus-support.org, board.newnigma2.to
#
# This program is free software; you can redistribute it and/or
# modify it under the terms of the GNU General Public License
# as published by the Free Software Foundation; either version 2
# of the License, or (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# Thanks to the authors of Merlin Music Player and OpenPli Media
# Player for ideas and code snippets
#
#######################################################################

from os import stat
from enigma import eTimer
from Components.config import config
from Components.Pixmap import Pixmap
from Components.Sources.StaticText import StaticText
from Components.Label import Label
from Screens.Screen import Screen
from Tools.LoadPixmap import LoadPixmap
from .YampSkin import readSkin
from .myLogger import LOG


class YampLCDRunningScreenV33(Screen):  # for LCD 'Running Text'
	def __init__(self, session, parent):
		Screen.__init__(self, session, parent=parent)
		self.skin = readSkin("YampLcdRunning.xml")
		self["lcdRunningText"] = StaticText("")
		self.onShow.append(self.__onShow)
		self.onHide.append(self.__onHide)
		self.lcdGetTextTimer = eTimer()
		self.lcdGetTextTimer.callback.append(self.selectionChanged)

	def __onShow(self):
		self.selectionChanged()

	def __onHide(self):
		self.lcdGetTextTimer.stop()

	def selectionChanged(self):
		lcdRunningText = self.parent.getLcdText()
		if lcdRunningText != self["lcdRunningText"].text:
			self["lcdRunningText"].text = lcdRunningText
		self.lcdGetTextTimer.start(1000)

	def setText(self, text, line):  # only for compatibility with standard LCD
		pass

	def showHideLcdCover(self, show):
		return


class YampLCDScreenV33(Screen):  # for Standard LCD 1 or 3 lines
	def __init__(self, session, parent):
		Screen.__init__(self, session, parent=parent)
		self.skin = readSkin("YampLCD.xml")
		self["text1"] = Label("")
		self["text2"] = Label("")
		self["text3"] = Label("")
		self["coverArt"] = Pixmap()
		self.coverFile = None
		self.onLayoutFinish.append(self.setCover)

	def setText(self, text, line):
		lcdMode = config.plugins.yampmusicplayer.yampLcdMode.value
		if lcdMode == 'cover':
			self["text1"].setText("")
			self["text2"].setText("")
			self["text3"].setText("")
			return
		if line == 1:
			self["text1"].setText(text)
		if lcdMode == 'threelines' or lcdMode == 'cover3':
			if line == 2:
				self["text2"].setText(text)
			elif line == 3:
				self["text3"].setText(text)
		else:
			self["text2"].setText('')
			self["text3"].setText('')

	def setCover(self):
		if 'cover' not in config.plugins.yampmusicplayer.yampLcdMode.value:
			self["coverArt"].hide()
			return
		try:
			info = stat('/tmp/coverlcd.png')
			coverFile = (info.st_mtime_ns, info.st_size)
			if coverFile != self.coverFile:  # called cyclically, only load new pictures
				self["coverArt"].instance.setPixmap(LoadPixmap('/tmp/coverlcd.png', cached=False))
				self.coverFile = coverFile
			self["coverArt"].show()
		except Exception as e:
			LOG('YampBoxDisplay: setCover: EXCEPT: ' + str(e), 'err')

	def showHideLcdCover(self, show):
		if 'cover' in config.plugins.yampmusicplayer.yampLcdMode.value:
			if show:
				self["coverArt"].instance.show()
			else:
				self["coverArt"].instance.hide()


class YampLcdText:  # screen with a text for the box display, has to be in front of Screen
	LcdText = ""

	def updateLCDText(self, text, line):
		lcdMode = config.plugins.yampmusicplayer.yampLcdMode.value
		if lcdMode == "running":
			self.LcdText = text
		elif lcdMode != "off":
			self.summaries.setText(text, line)

	def getLcdText(self):  # for LCD Running Text
		return self.LcdText

	def createSummary(self):
		lcdMode = config.plugins.yampmusicplayer.yampLcdMode.value
		return None if lcdMode == "off" else YampLCDRunningScreenV33 if lcdMode == "running" else YampLCDScreenV33
