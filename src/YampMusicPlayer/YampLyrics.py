
#######################################################################
#
# YAMP - Yet Another Music Player - Lyrics
# Version 3.3.2 2024-03-08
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
#######################################################################

from os import remove
from os.path import join, exists, isfile
from re import sub
from enigma import eListboxPythonMultiContent, eListbox, eTimer, fontRenderClass, RT_VALIGN_CENTER, RT_HALIGN_LEFT
from Components.ActionMap import ActionMap, HelpableActionMap
from Components.config import config
from Components.GUIComponent import GUIComponent
from Components.Input import Input
from Components.Label import Label
from Components.MultiContent import MultiContentEntryText
from Components.Pixmap import MultiPixmap
from Screens.ChoiceBox import ChoiceBox
from Screens.HelpMenu import HelpableScreen
from Screens.InputBox import InputBox
from Screens.MessageBox import MessageBox
from Screens.Screen import Screen
from Tools.BoundFunction import boundFunction
from skin import parseFont
from .YampBoxDisplay import YampLCDRunningScreenV33, YampLCDScreenV33
from .YampPixmaps import YampCoverArtPixmap
from .YampCommonFunctions import isSameName, loadUrl, readID3Infos
from .YampGlobals import yampDir, COVERS_NO, LYRICSS_NO, STATE_PLAY, LYRICSS_LRCLIB, LYRICSS_LYRDIR, LYRICSS_FILE
from .YampLyricsFunctions import getLyricsFileNames, getLyricsID3, searchLyricsfromFiles, textToList, addTimeOffset, delLyricsLine, lyricsClean
from .myLogger import LOG
from . import _

GETLYRICSTIMEOUT = 10


class YampLyricsScreenV33(Screen, HelpableScreen):
	def __init__(self, session, parent, videoPreviewOnPar):
		Screen.__init__(self, session)
		xmlfile = join(yampDir, "skins", config.plugins.yampmusicplayer.yampSkin.value, "YampLyrics.xml")
		if not exists(xmlfile):
			LOG('YampLyricsScreenV33: __init__: File not found: "%s"' % xmlfile, 'err')
			return
		with open(xmlfile, 'r') as f:
			self.skin = f.read()
		self.parent = parent
		self.videoPreviewOn = videoPreviewOnPar
		self["title"] = Label(_("YAMP Music Player Lyrics"))
		self.lyricslist = YampLyricsList()
		self.lyrics = ''
		self.lyricsEditMode = False
		self.editIndex = 0
		self.copiedLine = ''
		self.pigElement = None
		self.par1 = None
		self["lyrics"] = self.lyricslist
		self["songtitle"] = Label("")
		self["artist"] = Label("")
		self["album"] = Label("")
		self["Tracknr"] = Label(_("Track-No"))
		self["tracknr"] = Label("")
		self["Length"] = Label(_("length"))
		self["length"] = Label("")
		self["Date"] = Label(_("Date"))
		self["date"] = Label("")
		self["bitrate"] = Label("")
		self["providedby"] = Label(_("songtext provided by:"))
		self["provider"] = MultiPixmap()
		self["coverArt"] = YampCoverArtPixmap()
		self["cprovidedby"] = Label(_("Cover provided by:"))
		self["cprovider"] = MultiPixmap()
		self["key_red"] = Label(_("Exit"))
		self["key_green"] = Label("")
		self["key_yellow"] = Label("")
		self["key_blue"] = Label("")
		self["Menuactions"] = HelpableActionMap(self, "YampActions",
		{
			"menu": (self.showMenu, _("Lyrics / Karaoke timestamp edit options")),
			"play": (self.keyPlay, _("play title")),
			"pause": (self.keyPause, _("Pause/resume title")),
			"stop": (self.keyStop, _("Stop title")),
			"prevTitle": (self.previousEntry, _("Play previous title")),
			"nextTitle": (self.nextEntry, _("Play next title")),
			"exit": (self.keyExit, _("Close lyrics screen")),
			"altMoveTop": (self.skipToListbegin, _("Move to first line")),
			"altMoveEnd": (self.skipToListend, _("Move to last line")),
			"key1": (self.key1, _("jump back in title short")),
			"key3": (self.key3, _("jump forward in title short")),
			"key4": (self.key4, _("jump back in title middle")),
			"key6": (self.key6, _("jump forward in title middle")),
			"key7": (self.key7, _("jump back in title long")),
			"key9": (self.key9, _("jump forward in title long")),
			"keyPercentJumpFw": (self.keyPercentJumpFwActions, _("Jump Forward 10%")),
			"keyPercentJumpBw": (self.keyPercentJumpBwActions, _("Jump Backward 10%")),
			"keyPercentJumpFwLong": (self.keyPercentJumpFwLActions, _("Jump Forward 20%")),
			"keyPercentJumpBwLong": (self.keyPercentJumpBwLActions, _("Jump Backward 20%")),
		}, -2)
		self["actions"] = ActionMap(["YampActions", "YampOtherActions"],
		{
			"red": self.keyExit,
			"ok": self.ok,
			"up": self.moveup,
			"down": self.movedown,
			"green": self.keyGreen,
			"yellow": self.keyYellow,
			"blue": self.keyBlue,
		}, -1)
		self["LyrHelpActions"] = ActionMap(["YampHelpActions"],
		{
			"help": self.showHelp,
		}, -2)
		self.onLayoutFinish.append(self.layoutFinished)
		self.onClose.append(self.cleanup)
		self.triggerTimer = eTimer()
		self.triggerTimer.callback.append(self.triggerStartActions)
		self.updateTimer = eTimer()
		self.updateTimer.callback.append(self.updateInfoCyclic)
		self.lyricsAutoSaveTimer = eTimer()
		self.lyricsAutoSaveTimer.callback.append(self.autoSaveLyrics)
		self.LcdText = ''
		self.autoMoveOn = True
		self.allowTimeEdit = False
		self.songPos = 0
		self.songtitle = self.artist = self.album = ''
		self.scrollMinLines = config.plugins.yampmusicplayer.lyricsMinLinesScroll.value
		self.scrollLine = config.plugins.yampmusicplayer.lyricsScrollLine.value - 1
		self.timeStampOffset = config.plugins.yampmusicplayer.lyricsOffsetTime.value  # milliseconds offset
		self.timeStampChanged = False
		self.lyrisFileChanged = False
		self.lyricsFileName = self.lyricsFileNameLrc = self.lyricsFileNameLong = self.lyricsFileNameLrcLong = self.lyricsFileActive = ''
		self.pixNumCover = COVERS_NO
		self.coverArtFile = ''
		self.pixNumLyrics = LYRICSS_NO
		self.lyricsFoundPrio = LYRICSS_NO
		self.replaceText = self.parent.infoBarNaReplace
		self.waitForSaveAnswer = False
		self.jumpFwLongActive = False
		self.jumpBwLongActive = False

	def layoutFinished(self):
		try:
			self.findPigElement()
			self.showHideVideoPreview()
			self.setSongInfo()
		except Exception as e:
			LOG('YampLyricsScreen: layoutFinished: setSongInfo: EXCEPT: ' + str(e), 'err')
		self.setTextGreenKey()
		self.setTextYellowKey()
		self.setTextBlueKey()
		self.triggerTimer.start(50, True)
		self.updateTimer.start(200, False)  # for autoMove
		try:
			self.getLyrics()
		except Exception as e:
			LOG('YampLyricsScreen: layoutFinished: getLyrics: EXCEPT: ' + str(e), 'err')
		try:
			self.lyricslist.selectionEnabled(1)
		except Exception as e:
			LOG('YampLyricsScreen: layoutFinished: selectionEnabled: EXCEPT: ' + str(e), 'err')
		try:
			self.lyricslist.moveToIndex(0)
		except Exception as e:
			LOG('YampLyricsScreen: layoutFinished: moveToIndex: EXCEPT: ' + str(e), 'err')

	def lyricsChanged(self):
		try:
			self["provider"].setPixmapNum(self.pixNumLyrics % LYRICSS_NO)
		except Exception as e:
			LOG('YampLyricsScreen: lyricsChanged: setPixmapNum: EXCEPT: ' + str(e), 'err')
		try:
			self.buildNewLyrics()
		except Exception as e:
			LOG('YampLyricsScreen: lyricsChanged: buildNewLyrics: EXCEPT: ' + str(e), 'err')
		self.setTextGreenKey()

# -----------------------------
# Show Lyrics methods
#
# 1. Look for lyrics in ID3 tag (for mp3s, flac), 2. Look for lyrics in lyrics directory, 3. Search lyrics at lrclib.net
# 1..3 are only the methods; the actual search sequence is defined in the config

	def getLyrics(self):
		self.pixNumLyrics = LYRICSS_NO
		self.lyricsFoundPrio = LYRICSS_NO
		self.lyrics = _("Sorry, (still) no lyrics found")
		self.lyricsChanged()  # trigger buildNewLyrics (make list)
		songFilename = ""
		try:
			if self.parent.playerState == STATE_PLAY:
				songFilename = self.parent.playlist.getServiceRefList()[self.parent.playlist.getCurrentIndex()].getPath()
			else:
				songFilename = self.parent.playlist.getServiceRefList()[self.parent.playlist.getSelectionIndex()].getPath()
			self.lyricsFileName, self.lyricsFileNameLong, self.lyricsFileNameLrc, self.lyricsFileNameLrcLong = getLyricsFileNames(songFilename)
		except Exception as e:
			LOG('YampLyricsScreen: getLyrics: songFileName: EXCEPT' + str(e), 'err')
		self.searchId3(songFilename)
		if self.pixNumLyrics != LYRICSS_NO:
			self.lyricsChanged()
		if self.searchFile(songFilename):
			self.lyricsChanged()
		self.searchLrclib()

	# Lyrics search lrclib.net
	def searchLrclib(self):
		settings = config.plugins.yampmusicplayer
		prioList = [x.value for x in (settings.prioLyrics1, settings.prioLyrics2, settings.prioLyrics3, settings.prioLyrics4)]
		if "lyricsLRC" not in prioList:
			return
		prio = prioList.index("lyricsLRC") + 1
		if self.lyricsFoundPrio < prio or "n/a" in (self.artist, self.songtitle) or not self.artist or not self.songtitle:
			return  # already found with higher priority or nothing to search for
		titles = [self.songtitle]
		shortTitle = sub(r"\s*[(\[].*?[)\]]|\s+-\s.*$", "", self.songtitle).strip()  # "Title (Live) - Remastered" -> "Title"
		if shortTitle and shortTitle != self.songtitle:
			titles.append(shortTitle)
		self.askLrclib(prio, (self.artist, self.songtitle), titles)

	def askLrclib(self, prio, song, titles):
		callback = boundFunction(self.lrclibFound, prio, song, titles[1:])
		loadUrl(self, "https://lrclib.net/api/search", params={"artist_name": song[0], "track_name": titles[0]}, timeout=GETLYRICSTIMEOUT, callback=callback, fail=boundFunction(self.lrclibFailed, song))

	def lrclibFound(self, prio, song, titles, response):
		if song != (self.artist, self.songtitle) or self.lyricsFoundPrio < prio:
			return  # another title in the meantime or already found with higher priority
		try:
			entries = [x for x in response.json() if (x.get("syncedLyrics") or x.get("plainLyrics")) and isSameName(x.get("artistName") or "", song[0])]
		except ValueError as e:
			self.lrclibFailed(song, str(e))
			return
		if entries:
			seconds = self.getSeconds(self.length)
			# the time stamps only fit if the length is the same
			entries.sort(key=lambda x: (abs((x.get("duration") or 0) - seconds) > 3, not x.get("syncedLyrics")))
			entry = entries[0]
			isSameLength = not seconds or abs((entry.get("duration") or 0) - seconds) <= 3
			self.lyrics = isSameLength and entry.get("syncedLyrics") or entry.get("plainLyrics") or entry.get("syncedLyrics")
			self.pixNumLyrics = LYRICSS_LRCLIB
			self.lyricsFoundPrio = prio
			self.lyricsChanged()
		elif titles:
			self.askLrclib(prio, song, titles)
		elif self.pixNumLyrics == LYRICSS_NO:  # already found with lower priority?
			self.lyrics = _("No lyrics found at %s") % "lrclib.net"
			self.lyricsChanged()

	def lrclibFailed(self, song, errMsg):
		if song == (self.artist, self.songtitle) and self.pixNumLyrics == LYRICSS_NO:
			self.lyrics = _("Access to %s failed.") % "lrclib.net" + "\n\n" + errMsg
			self.lyricsChanged()

	def getSeconds(self, length):  # "3:45" or "1:02:03"
		seconds = 0
		for part in length.split(":"):
			if not part.isdigit():
				return 0
			seconds = seconds * 60 + int(part)
		return seconds

	# Lyrics search ID3
	def searchId3(self, songFilename):
		lyrics, pixNumLyrics, self.lyricsFoundPrio = getLyricsID3(songFilename, self.lyricsFoundPrio)
		if lyrics != '':
			self.lyrics = lyrics
			self.pixNumLyrics = pixNumLyrics

	# Lyrics search file
	def searchFile(self, songFilename):
		lyrics, self.lyricsFileActive, self.lyricsFoundPrio = searchLyricsfromFiles(songFilename, self.lyricsFoundPrio)
		if lyrics == '':
			return False
		self.lyrics = lyrics
		if config.plugins.yampmusicplayer.useSingleLyricsPath.value:
			self.pixNumLyrics = LYRICSS_LYRDIR
		else:
			self.pixNumLyrics = LYRICSS_FILE
		return True

# --------------------- edit karaoke timestamp
	def setTimestamp(self):
		if not self.allowTimeEdit:
			return
		selIndex = self["lyrics"].getSelectionIndex()
		index = selIndex + self.startIndex
		milliseconds = (self.songPos / 90) - self.timeStampOffset
		if milliseconds < 0:
			milliseconds = 10
		minutes = milliseconds / 60000
		seconds = (milliseconds % 60000) / 1000.0
		self.tiStamp[index] = '[%02d:%05.2f]' % (minutes, seconds)
		self.timeStampChanged = True
		self.buildLyricsMenuList(self.txtLines[self.startIndex:], self.tiStamp[self.startIndex:])
		self.movedown()

	def autoMove(self):
		if not self.autoMoveOn:
			return
		try:
			for index in range(len(self.tiStampMsec90) - 1, -1, -1):
				if self.songPos >= self.tiStampMsec90[index] and self.tiStampMsec90[index] != 0:
					# new textline has to be displayed
					try:
						if index < self.startIndex:  # list has been manually scrolled down -> scroll back
							self.startIndex = index
							if self.allowTimeEdit:
								self.buildLyricsMenuList(self.txtLines[self.startIndex:], self.tiStamp[self.startIndex:])
							else:
								self.buildLyricsMenuList(self.txtLines[self.startIndex:])
					except Exception as e:
						LOG('YampLyricsScreen: autoMove: index < self.startIndex: EXCEPT: ' + str(e), 'err')

					self.lyricslist.moveToIndex(index - self.startIndex)
					if self.txtLines[index].strip() == '':
						self.movedown()

				# check scrolling
					if self.lenLyricslist > self.scrollMinLines:  # only scroll when more lines than page
						while self["lyrics"].getSelectionIndex() > self.scrollLine:
							self.startIndex += 1
							if self.allowTimeEdit:
								self.buildLyricsMenuList(self.txtLines[self.startIndex:], self.tiStamp[self.startIndex:])
							else:
								self.buildLyricsMenuList(self.txtLines[self.startIndex:])
					break
		except Exception as e:
			LOG('YampLyricsScreen: autoMove: index: EXCEPT: ' + str(e), 'err')

	def moveup(self):
		self["lyrics"].up()
		sel = self["lyrics"].getSelection().text.strip()
		selIndex = self["lyrics"].getSelectionIndex()
		if sel == '' and not self.lyricsEditMode and selIndex < self.scrollLine and self.startIndex == 0:
			self.moveup()  # extra move empty line
		# check scrolling
		try:
			if selIndex > 0:
				selIndex = self["lyrics"].getSelectionIndex()
				if selIndex <= self.scrollLine and self.startIndex > 0:
					self.startIndex -= 1
					if self.startIndex < 0:
						self.startIndex = 0
					if self.allowTimeEdit:
						self.buildLyricsMenuList(self.txtLines[self.startIndex:], self.tiStamp[self.startIndex:])
					else:
						self.buildLyricsMenuList(self.txtLines[self.startIndex:])
					self.lyricslist.moveToIndex(self.scrollLine)
					sel = self["lyrics"].getSelection().text.strip()
					if sel == '' and not self.lyricsEditMode:
						self.moveup()
		except Exception as e:
			LOG('YampLyricsScreen: moveup: check scrolling: EXCEPT: ' + str(e), 'err')

	def movedown(self):
		self["lyrics"].down()
		sel = self["lyrics"].getSelection().text.strip()
		selIndex = self["lyrics"].getSelectionIndex()
		if sel == '' and not self.lyricsEditMode and ((selIndex <= self.scrollLine and self.startIndex == 0) or self.lenLyricslist <= self.scrollMinLines):
			self.movedown()  # extra move empty line
		# check scrolling
		try:
			if self.lenLyricslist > self.scrollMinLines:  # only scroll when more lines than page
				selIndex = self["lyrics"].getSelectionIndex()
				if selIndex > self.scrollLine:  # and selIndex + self.startIndex <= len(self.txtLines)
					self.startIndex += 1
					if self.allowTimeEdit:
						self.buildLyricsMenuList(self.txtLines[self.startIndex:], self.tiStamp[self.startIndex:])
					else:
						self.buildLyricsMenuList(self.txtLines[self.startIndex:])
					self.lyricslist.moveToIndex(self.scrollLine)
					sel = self["lyrics"].getSelection().text.strip()
					if sel == '' and not self.lyricsEditMode:
						self.movedown()
		except Exception as e:
			LOG('YampLyricsScreen: movedown: check scrolling: EXCEPT: ' + str(e), 'err')

	def autoSaveLyrics(self):
		LOG('YampLyricsScreen: autoSaveLyrics start: autoSaveLyrics: %d' % (config.plugins.yampmusicplayer.autoSaveLyrics.value), 'all')
		if not config.plugins.yampmusicplayer.autoSaveLyrics.value:
			return
		if self.pixNumLyrics != LYRICSS_LRCLIB:
			return
		if (exists(self.lyricsFileNameLong) or exists(self.lyricsFileNameLrcLong)) and (isfile(self.lyricsFileNameLong) or isfile(self.lyricsFileNameLrcLong)):
			return
		self.saveLyrics()

	def saveLyrics(self):
		try:
			index = 0
			text = ''
			for line in self.txtLines:
				text = text + self.tiStamp[index] + line + '\n'
				index += 1
			with open(self.lyricsFileNameLong, "w", encoding="utf-8") as file:
				file.write(text)
			self.timeStampChanged = self.lyrisFileChanged = False
			self.session.open(MessageBox, _("Lyrics saved to %s") % (self.lyricsFileNameLong), type=MessageBox.TYPE_INFO, timeout=5)
		except Exception as e:
			LOG('YampLyricsScreen: saveLyrics: EXCEPT: ' + str(e), 'err')
			self.session.open(MessageBox, _("Saving lyrics %s failed") % (self.lyricsFileNameLong), type=MessageBox.TYPE_WARNING, timeout=10)

	def overwriteConfirmed(self, answer):
		if answer:
			self.saveLyrics()

	def deleteConfirmed(self, answer):
		try:
			if answer:
				remove(self.lyricsFileActive)
				try:
					self.getLyrics()
				except Exception as e:
					LOG('YampLyricsScreen: deleteConfirmed: getlyrics: EXCEPT: ' + str(e), 'err')
		except Exception as e:
			LOG('YampLyricsScreen: deleteConfirmed: EXCEPT: ' + str(e), 'err')

	def setSongInfo(self):
		try:
			if self.parent.playerState == STATE_PLAY:  # actual playing title
				self.songtitle = self.parent.currTitle
				self.artist = self.parent.currArtist
				self.album = self.parent.currAlbum
				self.tracknr = self.parent.currTracknr
				self.bitrate = self.parent.currBitRate
				self.length = self.parent.currLength
				date = self.parent.currDate
			else:  # selected title in playlist
				songFilename = self.parent.playlist.getServiceRefList()[self.parent.playlist.getSelectionIndex()].getPath()
				self.songtitle, self.album, genre, self.artist, albumartist, date, self.length, self.tracknr, self.bitrate = readID3Infos(songFilename)
			self["songtitle"].setText(self.songtitle.replace('n/a', self.replaceText))
			self["artist"].setText(self.artist.replace('n/a', self.replaceText))
			self["album"].setText(self.album.replace('n/a', self.replaceText))
			if self.tracknr > 999:  # including CD-number
				self["tracknr"].setText(str(self.tracknr / 1000) + '-' + str(self.tracknr % 1000))
			elif self.tracknr > 0:
				self["tracknr"].setText(str(self.tracknr))
			else:
				self["tracknr"].setText('')

			self["length"].setText(self.length.replace('n/a', self.replaceText))
			try:
				self["date"].setText(date)
			except Exception as e:
				LOG('YampLyricsScreen: setSongInfo: date: EXCEPT: ' + str(e), 'err')
			self["bitrate"].setText(self.bitrate.replace('n/a', self.replaceText))
		except Exception as e:
			LOG('YampLyricsScreen: setSongInfo: EXCEPT: ' + str(e), 'err')
			import traceback
			traceback.print_exc()

	def setCover(self):
		lcdMode = config.plugins.yampmusicplayer.yampLcdMode.value
		if lcdMode != 'off' and lcdMode != 'running':
			self.summaries.setCover()
			if self.parent.playerState != STATE_PLAY:
				try:
					path = self.parent.playlist.getServiceRefList()[self.parent.playlist.getSelectionIndex()].getPath()
					if path is None:
						path = ''
					else:
						title, album, genre, artist, albumartist, date, length, tracknr, strBitrate = readID3Infos(path)
						self.parent.updateCover(artist, album, title, path)
				except Exception as e:
					LOG('YampLyricsScreen: setCover: from playlistselection: EXCEPT: ' + str(e), 'err')
		try:
			newCoverArtFile, newPixNumCover = self.parent.getCoverArtFile()
			actCoverArtFile = self["coverArt"].getFileName()
			if newCoverArtFile.strip().lower() != actCoverArtFile.strip().lower():
				self["coverArt"].showCoverArt(newCoverArtFile)
				self["cprovider"].setPixmapNum(newPixNumCover)
				LOG('YampLyricsScreen: setCover: setNewCover: coverArtFile: *%s*' % (newCoverArtFile), 'all')
		except Exception as e:
			LOG('YampLyricsScreen: setCover: EXCEPT: ' + str(e), 'err')

	def updateInfoCyclic(self):
		if self.parent.playerState != STATE_PLAY:
			return
		self.showHideVideoPreview()
		try:
			len, self.songPos = self.parent.getSeekData()
		except Exception as e:
			LOG('YampLyricsScreen: updateInfoCyclic EXCEPT: ' + str(e), 'err')
		self.autoMove()
		if self.parent.coverChangedLyrics:
			self.parent.coverChangedLyrics = False
			self.setCover()
		if self.songtitle != self.parent.currTitle:  # new Song
			LOG('YampLyricsScreen: updateInfoCyclic: new song: songtitle: %s  parentsongtitle: %s' % (self.songtitle, self.parent.currTitle), 'all')
			if self.parent.currentIsVideo and not config.plugins.yampmusicplayer.showLyricsOnVideo.value:
				self.close()
				return
			self.allowTimeEdit = False
			self.setTextBlueKey()
			if self.timeStampChanged or self.lyrisFileChanged:
				self.waitForSaveAnswer = True
				self.timeStampChanged = self.lyrisFileChanged = False
				self.setTextGreenKey()
				self.session.openWithCallback(self.saveConfirmed, MessageBox, _("Lyrics have been changed\nDo yo want to save the lyrics file?"), default=True)
				return
			if self.waitForSaveAnswer:
				return
			self.setSongInfo()
			self.setLcdText()
			self.getLyrics()
			self.autoMoveOn = True
			self.setTextYellowKey()
			self.setTextBlueKey()

	def saveConfirmed(self, answer):
		if answer:
			self.saveLyrics()
		self.waitForSaveAnswer = False

	def buildNewLyrics(self):
		LOG('YampLyricsScreen: buildNewLyrics: Start', 'all')
		self.lyrics = lyricsClean(self.lyrics)
		try:
			self.tiStamp, self.tiStampMsec90, self.txtLines, tStampMin = textToList(self.lyrics)
		except Exception as e:
			LOG('YampLyricsScreen: buildNewLyrics: textToList: EXCEPT: ' + str(e), 'err')
		try:
			self.buildLyricsMenuList(self.txtLines)
		except Exception as e:
			LOG('YampLyricsScreen: buildNewLyrics: buildLyricsMenuList: EXCEPT: ' + str(e), 'err')
		try:
			self.startIndex = 0
			self.lenLyricslist = len(self.lyricslist)
			self.lyricslist.moveToIndex(0)
		except Exception as e:
			LOG('YampLyricsScreen: buildNewLyrics: setparameters: EXCEPT: ' + str(e), 'err')
		try:
			if self.lyricsAutoSaveTimer.isActive():
				self.lyricsAutoSaveTimer.stop()
			self.lyricsAutoSaveTimer.start((GETLYRICSTIMEOUT + 10) * 1000, True)
		except Exception as e:
			LOG('YampLyricsScreen: buildNewLyrics: autosavelyrics: EXCEPT: ' + str(e), 'err')

	def buildLyricsMenuList(self, text, timeStamp=None):
		self.lyricslist.list = []
		if len(text) > 1:
			self.lyricslist.list = []
		if timeStamp is None:
			try:
				self.lyricslist.setWithTimeStamp(False)
				for line in text:
					self.lyricslist.append(LyricslistEntryComponent(text=line))
			except Exception:
				pass
		else:
			try:
				self.lyricslist.setWithTimeStamp(True)
				index = 0
				for line in text:
					self.lyricslist.append(LyricslistEntryComponent(text=line, tiStamp=timeStamp[index]))
					index += 1
			except Exception as e:
				LOG('YampLyricsScreen: buildLyricsMenuList: for line in text:  EXCEPT: ' + str(e), 'err')
		self.lyricslist.updateList()
		if len(self.lyricslist) > 1:
			self.autoMove()

# --------------- user key reactions -----------
	def keyGreen(self):
		try:
			if (self.pixNumLyrics == LYRICSS_FILE or self.pixNumLyrics == LYRICSS_LYRDIR) and not self.allowTimeEdit and not self.timeStampChanged and not self.lyrisFileChanged:
				if exists(self.lyricsFileNameLong) and isfile(self.lyricsFileNameLong):
					self.lyricsFileActive = self.lyricsFileNameLong
				elif exists(self.lyricsFileName) and isfile(self.lyricsFileName):
					self.lyricsFileActive = self.lyricsFileName
				self.session.openWithCallback(self.deleteConfirmed, MessageBox, _("Do yo want to delete the lyrics file\n%s ?") % (self.lyricsFileActive), default=True)
			else:
				if exists(self.lyricsFileNameLong) and isfile(self.lyricsFileNameLong):
					self.session.openWithCallback(self.overwriteConfirmed, MessageBox, _("Lyrics-file\n\n%s\n\nexisting already.\n\nDo you really want to overwrite ?") % (self.lyricsFileNameLong), default=False)
				else:
					self.saveLyrics()
		except Exception as e:
			LOG('YampLyricsScreen: keyGreen: EXCEPT: ' + str(e), 'err')

	def keyYellow(self):
		try:
			self.autoMoveOn = not self.autoMoveOn
			self.setTextYellowKey()
		except Exception as e:
			LOG('YampLyricsScreen: key_yellow: EXCEPT: ' + str(e), 'err')

	def keyBlue(self):
		try:
			self.allowTimeEdit = not self.allowTimeEdit
			self.setTextBlueKey()
			if self.allowTimeEdit:
				self.buildLyricsMenuList(self.txtLines[self.startIndex:], self.tiStamp[self.startIndex:])
				self.autoMoveOn = False
			else:
				self.buildLyricsMenuList(self.txtLines[self.startIndex:])
			self.setTextYellowKey()
			self.setTextGreenKey()
		except Exception as e:
			LOG('YampLyricsScreen: keyBlue: EXCEPT: ' + str(e), 'err')

	def keyPause(self):
		try:
			self.parent.pause()
		except Exception as e:
			LOG('YampLyricsScreen: pause: EXCEPT: ' + str(e), 'err')

	def keyPlay(self):
		try:
			self.parent.play()
			self.showHideVideoPreview()
		except Exception as e:
			LOG('YampLyricsScreen: play: EXCEPT: ' + str(e), 'err')

	def previousEntry(self):
		try:
			self.parent.previousEntry()
		except Exception as e:
			LOG('YampLyricsScreen: previousEntry: EXCEPT: ' + str(e), 'err')

	def nextEntry(self):
		try:
			self.parent.nextEntry()
		except Exception as e:
			LOG('YampLyricsScreen: nextEntry: EXCEPT: ' + str(e), 'err')

	def ok(self):
		try:
			self.setTimestamp()
		except Exception as e:
			LOG('YampLyricsScreen: ok: EXCEPT: ' + str(e), 'err')

	def keyStop(self):
		self.parent.stopEntry()
		self.showHideVideoPreview()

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

	def skipToListbegin(self):
		self.lyricslist.moveToIndex(0)

	def skipToListend(self):
		self.lyricslist.moveToIndex(len(self.lyricslist) - 1)

	def keyExit(self):
		if self.timeStampChanged or self.lyrisFileChanged:
			self.session.openWithCallback(self.exitConfirmed, MessageBox, _("Lyrics  have been changed\nDo yo want to save before exit?"), default=True)
		else:
			self.close()

	def exitConfirmed(self, answer):
		if answer:
			self.saveLyrics()
		self.close()

	def showHelp(self):
		if hasattr(HelpableScreen, 'showHelp'):
			HelpableScreen.showHelp(self)  # old method
		else:
			Screen.showHelp(self)  # new method

# --------------- lyrics edit functions
	def showMenu(self):  # Build Menu Entries
		menu = []
		try:
			if self.lyricsEditMode:
				menu.append(((_('deactivate edit mode (scroll over empty lines)')), 'editmode'))
			else:
				menu.append(((_('activate edit mode (empty lines also accessible)')), 'editmode'))
			menu.append(((_('edit selected line ')), 'editline'))
			menu.append(((_('add line after current ')), 'addline'))
			menu.append(((_('copy line ')), 'copyline'))
			menu.append(((_('insert copied line after current ')), 'insertline'))
			menu.append(((_('delete selected line')), 'delline'))
			if max(self.tiStampMsec90) == 0:
				menu.append(((_('No time data in lyrics, no time offset option')), 'noOffset'))
			else:
				offsetVal = float(config.plugins.yampmusicplayer.karaokeFileOffsetVal.value) / 1000.0
				menu.append(((_('Set time stamp offset value for all times in file')), 'offsetval'))
				textPlus = _('Offset for timestamp (text later)     :   ')
				textMinus = _('Offset for timestamp  (text earlier) :  -')
				strOffset = '%02.3f' % (offsetVal)
				pass
				menu.append(((textPlus + strOffset + ' s'), 'offsetpos'))
				menu.append(((textMinus + strOffset + ' s'), 'offsetneg'))
		except Exception as e:
			LOG('YampLyricsScreen: showMenu: EXCEPT: ' + str(e), 'err')
		if len(menu) >= 1:
			if self.parent.lyricsKarMsgboxShow:
				message = _("Lyrics Edit / Karaoke Timestamp Offset\n\nHint: You may try and test as much as you want, changes will be active 'on the fly' immediately, including offset in Karaoke Timestamp.\n\nYou will be asked before the file with any changes will be saved.\n\nThe different edit options also are described in the Help screen, Page 15. Reminder: Help Screen: INFO/EPG LONG\n\nDo you want to deactivate this message for the current session?")
				self.par1 = menu
				self.session.openWithCallback(self.karMsgboxShowCB, MessageBox, message, default=True, timeout=20)
			else:
				self.session.openWithCallback(self.menuCallback, ChoiceBox, title=_('Lyrics Editor / Karaoke Timestamp Offset'), list=menu)

	def karMsgboxShowCB(self, answer):
		self.parent.lyricsKarMsgboxShow = not answer
		self.session.openWithCallback(self.menuCallback, ChoiceBox, title=_('Lyrics Editor / Karaoke Timestamp Offset'), list=self.par1)

	def menuCallback(self, choice):
		if choice is None or choice[1] == "noOffset":
			return
		elif choice[1] == 'offsetval':
			try:
				self.session.openWithCallback(self.inputOffsetCb, InputBox, title=_('Please enter timestamp offset value in milliseconds'), text=' ' * 10, maxSize=10, type=Input.NUMBER)
			except Exception as e:
				LOG('YampLyricsScreen: menuCallback: OffsetValO EXCEPT: ' + str(e), 'err')
			return
		elif choice[1] == 'offsetpos' or choice[1] == 'offsetneg':
			offsetVal = config.plugins.yampmusicplayer.karaokeFileOffsetVal.value
			if not offsetVal:
				return
			if choice[1] == 'offsetneg':
				offsetVal = offsetVal * (-1)
			try:
				addTimeOffset(offsetVal, self.tiStampMsec90, self.tiStamp)
				self.buildLyricsMenuList(self.txtLines, self.tiStamp)
				self.lyrisFileChanged = True
				self.setTextGreenKey()
			except Exception as e:
				LOG('YampLyricsScreen: menuCallback: addTimeOffset EXCEPT: ' + str(e), 'err')
			return
		try:
			self.editIndex = self["lyrics"].getSelectionIndex() + self.startIndex
		except Exception as e:
			LOG('YampLyricsScreen: menuCallback: editIndex EXCEPT: ' + str(e), 'err')
		textLine = self['lyrics'].getSelection().text.strip()
		if choice[1] == 'editmode':
			self.lyricsEditMode = not self.lyricsEditMode
			return
		elif choice[1] == 'editline':
			try:
				self.session.openWithCallback(self.editLineCb, InputBox, title=_('Edit lyrics line '), text=textLine, type=Input.TEXT)
			except Exception as e:
				LOG('YampLyricsScreen: menuCallback: InputBox editline EXCEPT: ' + str(e), 'err')
		elif choice[1] == 'addline':
			try:
				self.session.openWithCallback(self.addLineCb, InputBox, title=_('Add lyrics line '), text='', type=Input.TEXT)
			except Exception as e:
				LOG('YampLyricsScreen: menuCallback: InputBox editline EXCEPT: ' + str(e), 'err')
		elif choice[1] == 'copyline':
			self.copiedLine = textLine
		elif choice[1] == 'insertline':
			try:
				newIdx = self.editIndex + 1
				self.tiStampMsec90.insert(newIdx, 0)
				self.tiStamp.insert(newIdx, '[00:00.00]')
				self.txtLines.insert(newIdx, str(self.copiedLine))
				self.lyrisFileChanged = True
				self.setTextGreenKey()
			except Exception as e:
				LOG('YampLyricsScreen: menuCallback: insertline EXCEPT: ' + str(e), 'err')
		elif choice[1] == 'delline':
			try:
				delLyricsLine(self.editIndex, self.tiStampMsec90, self.tiStamp, self.txtLines)
				self.lyrisFileChanged = True
				self.setTextGreenKey()
			except Exception as e:
				LOG('YampLyricsScreen: menuCallback: delLyricsLine EXCEPT: ' + str(e), 'err')
		self.buildLyricsMenuList(self.txtLines[self.startIndex:])

	def inputOffsetCb(self, Result):
		try:
			if Result is not None:
				if Result.strip() != '':
					config.plugins.yampmusicplayer.karaokeFileOffsetVal.value = int(Result)
		except Exception as e:
			LOG('YampLyricsScreen: inputOffsetCb: EXCEPT: ' + str(e), 'err')

	def editLineCb(self, Result):
		try:
			if Result is not None:
				self.txtLines[self.editIndex] = Result.strip()
				self.lyrisFileChanged = True
				self.setTextGreenKey()
		except Exception as e:
			LOG('YampLyricsScreen: editLineCb: EXCEPT: ' + str(e), 'err')
		self.buildLyricsMenuList(self.txtLines[self.startIndex:])

	def addLineCb(self, Result):
		try:
			newIdx = self.editIndex + 1
			self.tiStampMsec90.insert(newIdx, 0)
			self.tiStamp.insert(newIdx, '[00:00.00]')
			self.txtLines.insert(newIdx, Result.strip())
			self.lyrisFileChanged = True
			self.setTextGreenKey()
		except Exception as e:
			LOG('YampLyricsScreen: addLineCb: EXCEPT: ' + str(e), 'err')
		self.buildLyricsMenuList(self.txtLines[self.startIndex:])


# --------------- help functions

	def setTextGreenKey(self):
		if (self.pixNumLyrics == LYRICSS_FILE or self.pixNumLyrics == LYRICSS_LYRDIR) and not self.allowTimeEdit and not self.timeStampChanged and not self.lyrisFileChanged:
			self["key_green"].setText(_("Delete"))
		else:
			self["key_green"].setText(_("Save"))

	def setTextYellowKey(self):
		if self.autoMoveOn:
			self["key_yellow"].setText(_("Auto move Off"))
		else:
			self["key_yellow"].setText(_("Auto move On"))

	def setTextBlueKey(self):
		if self.allowTimeEdit:
			self["key_blue"].setText(_("Disallow time edit"))
		else:
			self["key_blue"].setText(_("Allow time edit"))

	def triggerStartActions(self):
		self.setCover()
		self.setLcdText()

	def setLcdText(self):
		if config.plugins.yampmusicplayer.yampLcdMode.value == 'off':
			return
		if config.plugins.yampmusicplayer.yampLcdMode.value == 'running':
			self.updateLCDText(self.songtitle + ' - ' + self.artist + ' - ' + self.album, 1)
		else:
			self.updateLCDText(self.songtitle, 1)
			self.updateLCDText(self.artist, 2)
			self.updateLCDText(self.album, 3)

	def findPigElement(self):
		self.pigElement = None
		if 'fhd' not in config.plugins.yampmusicplayer.yampSkin.value:
			return
		try:
			for element in self.renderer:
				if 'eVideoWidget' in str(vars(element)):
					self.pigElement = element
		except Exception as e:
			LOG('YampLyricsScreen: findPigElement: EXCEPT: ' + str(e), 'err')

	def showHideVideoPreview(self):
		if self.pigElement is not None:
			if self.videoPreviewOn is True:
				self.pigElement.instance.show()
			else:
				self.pigElement.instance.hide()
		else:
			skin = config.plugins.yampmusicplayer.yampSkin.value
			if 'fhd' not in config.plugins.yampmusicplayer.yampSkin.value:
				return
			LOG('YampLyricsScreen:showHideVideoPreview: pigElementNone', 'err')

	def cleanup(self):
		self.triggerTimer.stop()
		self.updateTimer.stop()
		self.lyricsAutoSaveTimer.stop()
		del self.triggerTimer
		del self.updateTimer
		del self.lyricsAutoSaveTimer

	def updateLCDText(self, text, line):
		if config.plugins.yampmusicplayer.yampLcdMode.value == 'running':
			self.LcdText = text
		else:
			self.summaries.setText(text, line)

	def getLcdText(self):  # for LCD Running Text
		return (self.LcdText)

	def createSummary(self):
		confLcd = config.plugins.yampmusicplayer.yampLcdMode.value
		if confLcd == 'off':
			return
		elif confLcd == 'running':
			return YampLCDRunningScreenV33
		else:
			return YampLCDScreenV33

	def lockShow(self):
		pass

	def unlockShow(self):
		pass

#######################################################################
#
# class LyricsList
#
#######################################################################


class YampLyricsList(GUIComponent):
	def __init__(self, enableWrapAround=False):  # !!!!
		GUIComponent.__init__(self)
		try:  # !!!evtl. noch andere Vorgaben fuer FHD
			self.itemFont = parseFont("Regular;18", ((1, 1), (1, 1)))
			self.myItemHeight = 23
		except Exception as e:
			LOG('YampLyricsList: init: setDefaults:  EXCEPT: ' + str(e), 'err')
		self.list = []
		self.withTimeStamp = False
		self.title = ""
		self.onSelectionChanged = []
		self.enableWrapAround = enableWrapAround
		self.l = eListboxPythonMultiContent()
		try:
			self.l.setBuildFunc(self.buildEntry)
		except Exception as e:
			LOG('YampLyricsList:__init__:set self.l.setBuildFunc: EXCEPT: ' + str(e), 'err')

	GUI_WIDGET = eListbox

	def buildEntry(self, item):
		self.w = self.l.getItemSize().width()
		self.h = self.myItemHeight
		res = [None]
		liney = int(self.fonth * 0.01) + 1
		lineh = int(self.fonth * 1.05)
		if self.withTimeStamp:
			if len(item.text.strip()) == 0:
				item.tiStamp = ''
			widthTiStamp = int(lineh * 4.5)
			res.append(MultiContentEntryText(pos=(0, liney), size=(widthTiStamp, lineh), font=0, flags=RT_HALIGN_LEFT | RT_VALIGN_CENTER, text="%s" % item.tiStamp))
			res.append(MultiContentEntryText(pos=(widthTiStamp, liney), size=(self.w - widthTiStamp, lineh), font=0, flags=RT_HALIGN_LEFT | RT_VALIGN_CENTER, text="%s" % item.text))
		else:
			res.append(MultiContentEntryText(pos=(0, liney), size=(self.w, lineh), font=0, flags=RT_HALIGN_LEFT | RT_VALIGN_CENTER, text="%s" % item.text))
		return res

	def applySkin(self, desktop, parent):
		attribs = []
		if self.skinAttributes is not None:
			for (attrib, value) in self.skinAttributes:
				if attrib == "itemFont":
					self.itemFont = parseFont(value, ((1, 1), (1, 1)))
				else:
					attribs.append((attrib, value))
		self.fonth = int(fontRenderClass.getInstance().getLineHeight(self.itemFont))
		self.myItemHeight = int(self.fonth * 1.15)
		self.l.setItemHeight(self.myItemHeight)
		try:
			self.l.setFont(0, self.itemFont)
		except Exception as e:
			LOG('YampLyricsList: applySkin: setFont0 EXCEPT: ' + str(e), 'err')
		try:
			self.skinAttributes = attribs
		except Exception as e:
			LOG('YampLyricsList: applySkin: SetskinAttributes EXCEPT: ' + str(e), 'err')
		return GUIComponent.applySkin(self, desktop, parent)

	def postWidgetCreate(self, instance):
		try:
			pass
		except Exception as e:
			LOG('YampLyricsList: postWidgetCreate: Start: EXCEPT: ' + str(e), 'err')
		instance.setContent(self.l)
		instance.selectionChanged.get().append(self.selectionChanged)
		if self.enableWrapAround:
			self.instance.setWrapAround(True)
		try:
			pass
		except Exception as e:
			LOG('YampLyricsList: postWidgetCreate: End: EXCEPT: ' + str(e), 'err')

	def preWidgetRemove(self, instance):
		instance.setContent(None)
		instance.selectionChanged.get().remove(self.selectionChanged)

	def selectionChanged(self):
		for f in self.onSelectionChanged:
			f()

	def updateList(self):
		self.l.setList(self.list)

	def moveToIndex(self, index):
		self.instance.moveSelectionTo(index)

	def append(self, item):
		self.list.append((item,))

	def selectionEnabled(self, enabled):
		if self.instance is not None:
			self.instance.setSelectionEnable(enabled)

	def pageUp(self):
		if self.instance is not None:
			self.instance.moveSelection(self.instance.pageUp)

	def pageDown(self):
		if self.instance is not None:
			self.instance.moveSelection(self.instance.pageDown)

	def up(self):
		if self.instance is not None:
			self.instance.moveSelection(self.instance.moveUp)

	def down(self):
		if self.instance is not None:
			self.instance.moveSelection(self.instance.moveDown)

	def getSelection(self):
		return self.l.getCurrentSelection() and self.l.getCurrentSelection()[0]

	def getSelectionIndex(self):
		return self.l.getCurrentSelectionIndex()

	def getLyricsList(self):
		return self.list

	def setWithTimeStamp(self, withTimeStamp):
		self.withTimeStamp = withTimeStamp

	def setTitle(self, title):
		self.title = title

	def __len__(self):
		return len(self.list)


class LyricslistEntryComponent:
	def __init__(self, text="", tiStamp=""):
		self.text = text
		self.tiStamp = tiStamp
