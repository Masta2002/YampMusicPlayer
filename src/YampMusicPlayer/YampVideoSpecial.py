#######################################################################
#
# YAMP - Yet Another Music Player - Video Special
# Version 3.3.1.2 2024-02-14
# Coded by AlfredENeumann (c)2016-2024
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

from os.path import isfile

from enigma import eTimer

from Components.ActionMap import ActionMap
from Components.config import config
from Components.Label import Label
from Components.Pixmap import Pixmap
from Components.Sources.Boolean import Boolean
from Screens.Screen import Screen

from . import _
from .YampBoxDisplay import YampLcdText
from .YampGlobals import STATE_STOP
from .YampPixmaps import YampCoverArtPixmap
from .YampSkin import readSkin, YampClock


class YampVideoScreen(YampLcdText, Screen, YampClock):  # what both screens over the video have in common
	def __init__(self, session, parent, skinFile):
		Screen.__init__(self, session, parent=parent)
		self.skin = readSkin(skinFile)
		self.parent = parent
		self.textLongActive = False
		self.jumpFwLongActive = False
		self.jumpBwLongActive = False
		self.elementClock = self.elementDate = None
		self.songInfo = None
		self.updateTimer = eTimer()
		self.updateTimer.callback.append(self.updateInfoCyclic)
		self["clockBackground"] = Pixmap()
		self["dateBackground"] = Pixmap()
		self["lyricsLine"] = Label("")
		self["lyricsLineBackground"] = Pixmap()
		self["lyricsLineBig"] = Label("")
		self["lyricsLineBackgroundBig"] = Pixmap()
		self["karaoke"] = Boolean(False)
		self["karaokeBig"] = Boolean(False)
		self["actions"] = ActionMap(["YampActions", "YampOtherActions"],
		{
			"exit": self.keyClose,
			"red": self.keyClose,
			"green": self.keyCloseOk,
			"ok": self.keyCloseOk,
			"up": self.keyCloseUp,
			"down": self.keyCloseDown,
			"moveTop": self.keyCloseMoveTop,
			"moveEnd": self.keyCloseMoveEnd,
			"menu": self.keyCloseMenu,
			"info": self.keyCloseInfo,
			"prevTitle": self.keyPrevious,
			"nextTitle": self.keyNext,
			"Audio": self.keyAudio,
			"Text": self.keyText,
			"TextLong": self.keyTextLong,
			"play": self.keyPlay,
			"pause": self.keyPause,
			"stop": self.keyStop,
			"keyPercentJumpFw": self.keyPercentJumpFwActions,
			"keyPercentJumpBw": self.keyPercentJumpBwActions,
			"keyPercentJumpFwLong": self.keyPercentJumpFwLActions,
			"keyPercentJumpBwLong": self.keyPercentJumpBwLActions,
			"key1": self.key1,
			"key3": self.key3,
			"key4": self.key4,
			"key6": self.key6,
			"key7": self.key7,
			"key9": self.key9,
		}, -2)
		self.onLayoutFinish.append(self.layoutFinished)
		self.onClose.append(self.cleanup)

	def layoutFinished(self):
		self.findClockElement()
		self.showHideClock("Video")
		self.displayKaraoke()
		self.updateSongInfo()
		self.updateTimer.start(300, False)

	def displayKaraoke(self):
		isActive = self.parent.playerState < STATE_STOP
		lyrics = self.parent.oldLyricsText.strip()
		bgMode = config.plugins.yampmusicplayer.karaokeBg.value
		for name, isOn, bgModes in (("", self.parent.lyricsLineShow, ("small", "both")), ("Big", self.parent.lyricsLineShowBig, ("big", "both"))):
			self.setVisible(f"lyricsLine{name}", isActive and isOn)
			self.setVisible(f"lyricsLineBackground{name}", isActive and isOn and bool(lyrics) and bgMode in bgModes)
			if self[f"lyricsLine{name}"].getText() != lyrics:
				self[f"lyricsLine{name}"].setText(lyrics)
			self[f"karaoke{name}"].setBoolean(isOn)

	def setVisible(self, name, isVisible):
		self[name].show() if isVisible else self[name].hide()

	def updateInfoCyclic(self):
		if self.parent.currentIsVideo:
			self.displayKaraoke()
			self.updateSongInfo()
		else:
			self.updateTimer.stop()
			self.close("updateSongInfo")

	def updateSongInfo(self):
		songInfo = tuple(x.replace("n/a", self.parent.infoBarNaReplace) for x in (self.parent.currTitle, self.parent.currArtist, self.parent.currAlbum))
		if songInfo != self.songInfo:
			self.songInfo = songInfo
			self.showSongInfo()
			lcdMode = config.plugins.yampmusicplayer.yampLcdMode.value
			if lcdMode == "running":
				self.LcdText = " - ".join(songInfo)
			elif lcdMode != "off":
				for line, text in enumerate(songInfo, 1):
					self.summaries.setText(text, line)
		if "cover" in config.plugins.yampmusicplayer.yampLcdMode.value:
			self.summaries.setCover()  # the cover comes later

	def showSongInfo(self):
		pass

	def key1(self):
		self.parent.seekOwn(1)

	def key3(self):
		self.parent.seekOwn(3)

	def key4(self):
		self.parent.seekOwn(4)

	def key6(self):
		self.parent.seekOwn(6)

	def key7(self):
		self.parent.seekOwn(7)

	def key9(self):
		self.parent.seekOwn(9)

	def keyPrevious(self):
		self.parent.seekOwn(11)

	def keyNext(self):
		self.parent.seekOwn(12)

	def keyAudio(self):
		self.close("keyAudio")

	def keyText(self):
		if self.textLongActive:
			self.textLongActive = False
		else:
			self.parent.lyricsLineShow = not self.parent.lyricsLineShow
			self.parent.lyricsLineShowBig = False
			self.displayKaraoke()

	def keyTextLong(self):
		self.textLongActive = True
		self.parent.lyricsLineShowBig = not self.parent.lyricsLineShowBig
		self.parent.lyricsLineShow = False
		self.displayKaraoke()

	def keyPercentJumpFwActions(self):
		if self.jumpFwLongActive:
			self.jumpFwLongActive = False
		else:
			self.parent.seekOwn(21)

	def keyPercentJumpBwActions(self):
		if self.jumpBwLongActive:
			self.jumpBwLongActive = False
		else:
			self.parent.seekOwn(22)

	def keyPercentJumpFwLActions(self):
		self.jumpFwLongActive = True
		self.parent.seekOwn(23)

	def keyPercentJumpBwLActions(self):
		self.jumpBwLongActive = True
		self.parent.seekOwn(24)

	def keyClose(self):
		self.close("keyClose")

	def keyCloseOk(self):
		self.close("keyOk")

	def keyCloseUp(self):
		self.close("keyUp")

	def keyCloseDown(self):
		self.close("keyDown")

	def keyCloseMoveTop(self):
		self.close("keyMoveTop")

	def keyCloseMoveEnd(self):
		self.close("keyMoveEnd")

	def keyCloseMenu(self):
		self.close("keyMenu")

	def keyCloseInfo(self):
		self.close("keyInfo")

	def keyPlay(self):
		self.parent.play()

	def keyPause(self):
		self.parent.pause()

	def keyStop(self):
		self.parent.stopEntry()
		self.close("keyStop")

	def cleanup(self):
		self.updateTimer.stop()
		del self.updateTimer

	def lockShow(self):
		pass

	def unlockShow(self):
		pass


class YampVideoTitleV33(YampVideoScreen):
	def __init__(self, session, parent, autoStartTime=0):
		YampVideoScreen.__init__(self, session, parent, "YampVideoTitle.xml")
		self.autoStartTime = autoStartTime
		self.startupTimer = eTimer()
		self.startupTimer.callback.append(self.startupTimerTimeout)
		self["songtitle"] = Label("")
		self["artist"] = Label("")
		self["album"] = Label("")
		self["year"] = Label("")
		self["genre"] = Label("")
		self["line1"] = Label(".")
		self["line2"] = Label(".")
		self["coverArt"] = YampCoverArtPixmap()
		self["nextsong"] = Label(_("Next Song"))
		self["nextsongtitle"] = Label("")
		self["bitrate"] = Label("")
		self["songInfoBg"] = Boolean(True)

	def layoutFinished(self):
		self["songInfoBg"].setBoolean(config.plugins.yampmusicplayer.showInfoBarBg.value)
		YampVideoScreen.layoutFinished(self)

	def startupTimerTimeout(self):
		self.close("startupTimerTimeout")

	def updateSongInfo(self):
		YampVideoScreen.updateSongInfo(self)
		coverArtFile, pixNumCover = self.parent.getCoverArtFile()
		if pixNumCover > 0 and coverArtFile != self["coverArt"].getFileName() and isfile(coverArtFile):
			self["coverArt"].showCoverArt(coverArtFile)

	def showSongInfo(self):  # new title
		replaceText = self.parent.infoBarNaReplace
		title, artist, album = self.songInfo
		self["songtitle"].setText(title)
		self["artist"].setText(artist)
		self["album"].setText(album)
		self["year"].setText(self.parent.currYear.replace("n/a", replaceText))
		self["genre"].setText(self.parent.currGenre.replace("n/a", replaceText))
		self["nextsongtitle"].setText(self.parent.nextSongDisplay.replace("n/a", replaceText))
		self["bitrate"].setText(self.parent.currBitRate.replace("n/a", replaceText))
		if self.autoStartTime > 0:
			self.startupTimer.start(self.autoStartTime * 1000, True)

	def cleanup(self):
		YampVideoScreen.cleanup(self)
		self.startupTimer.stop()
		del self.startupTimer


class YampVideoLyricsV33(YampVideoScreen):
	def __init__(self, session, parent):
		YampVideoScreen.__init__(self, session, parent, "YampVideoLyrics.xml")
